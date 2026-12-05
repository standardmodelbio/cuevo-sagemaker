"""Check a CuEvo SageMaker input folder before you upload it.

    python check_request.py ./input

Reads request.json and the files it names, and reports every problem it finds. A request
that fails inside SageMaker is billed for the instance start-up and reports only a short
category, so it is cheaper to catch these mistakes here. The checks cover the common
causes of a rejected request. Passing them does not guarantee that the job will be accepted.
Standard library only. Quoted Newick labels are not supported.
"""

import json
import re
import sys
from pathlib import Path

DNA = set("ACGTRYSWKMBDHVN-.?*")
SCORES = {"phyloP", "site_rate", "GERP_RS", "posterior_rate", "relative_site_rate",
          "phastCons", "conserved_elements"}


def fasta_shape(path):
    names, widths, width, symbols = [], [], 0, set()
    with path.open() as handle:
        for line in handle:
            if line.startswith(">"):
                if names:
                    widths.append(width)
                names.append(line[1:].split()[0] if line[1:].split() else "")
                width = 0
            else:
                width += len(line.strip())
                symbols.update(line.strip().upper())
    if names:
        widths.append(width)
    return names, widths, symbols


def intervals(rows, label, low, high, problems):
    previous = low
    for name, start, stop in rows:
        if not (low <= start < stop <= high):
            problems.append(f"{label} {name!r} [{start}, {stop}) is empty or outside [{low}, {high})")
        if start < previous:
            problems.append(f"{label} {name!r} overlaps or precedes the one before it")
        previous = max(previous, stop)


def check(folder):
    problems = []
    try:
        request = json.loads((folder / "request.json").read_text())
    except (OSError, ValueError) as error:
        return [f"request.json cannot be read as JSON: {error}"]
    operation = request.get("operation")
    if operation not in {"site-statistics", "tree-coevolution"}:
        problems.append(f"unknown operation {operation!r}")
    if operation == "site-statistics":
        unknown = set(request.get("scores", [])) - SCORES
        if unknown:
            problems.append(f"unknown scores {sorted(unknown)}")
    if operation == "tree-coevolution":
        if request.get("statistic", "fisher-z") not in {"fisher-z", "pearson"}:
            problems.append("statistic must be fisher-z or pearson")
        if not 1 <= request.get("top_k", 1000) <= 100_000:
            problems.append("top_k must be between 1 and 100,000")
        if request.get("minimum_shared_branches", 20) < 4:
            problems.append("minimum_shared_branches must be at least 4")
    contigs = request.get("contigs") or []
    if len({c.get("name") for c in contigs}) != len(contigs):
        problems.append("contig names must be unique")
    for contig in contigs:
        tag = f"contig {contig.get('name')!r}:"
        files = {}
        for key in ("alignment", "tree"):
            name = contig.get(key, "")
            if not name or "/" in name or "\\" in name:
                problems.append(f"{tag} {key} must be a plain filename, got {name!r}")
            elif not (folder / name).is_file():
                problems.append(f"{tag} {key} file {name!r} is not in {folder}")
            else:
                files[key] = folder / name
        columns = contig.get("columns")
        if "alignment" in files:
            names, widths, symbols = fasta_shape(files["alignment"])
            if symbols - DNA:
                problems.append(
                    f"{tag} the alignment is not DNA (found {''.join(sorted(symbols - DNA))}); "
                    "write thymine as T, and note that RNA and protein are not accepted"
                )
            if len(names) != contig.get("rows"):
                problems.append(f"{tag} rows is {contig.get('rows')} but the FASTA has {len(names)} sequences")
            if len(set(names)) != len(names):
                problems.append(f"{tag} FASTA species IDs are not unique")
            if len(set(widths)) > 1:
                problems.append(f"{tag} FASTA rows have different lengths: {sorted(set(widths))}")
            elif widths and widths[0] != columns:
                problems.append(f"{tag} columns is {columns} but the FASTA rows are {widths[0]} long")
            if "tree" in files:
                text = files["tree"].read_text()
                leaves = set(re.findall(r"[(,]\s*([^():,;\s]+)", text))
                if set(names) != leaves:
                    problems.append(
                        f"{tag} FASTA and tree species differ; only in FASTA {sorted(set(names) - leaves)}, "
                        f"only in tree {sorted(leaves - set(names))}"
                    )
                if len(re.findall(r":\s*[0-9.eE+-]+", text)) < len(leaves):
                    problems.append(f"{tag} the tree is missing branch lengths")
        if not isinstance(columns, int):
            continue
        origin = (contig.get("reference") or {}).get("start", 0)
        if operation == "site-statistics" and contig.get("regions"):
            shift = origin if contig.get("region_coordinates") == "reference" else 0
            rows = [(r.get("name"), r.get("start", -1), r.get("stop", -1)) for r in contig["regions"]]
            if len({r[0] for r in rows}) != len(rows):
                problems.append(f"{tag} region names must be unique")
            intervals(rows, f"{tag} region", shift, shift + columns, problems)
        if operation == "tree-coevolution":
            spec = contig.get("elements") or {}
            if "width" in spec:
                count = -(-columns // spec["width"]) if spec["width"] > 0 else 0
            elif "file" in spec and (folder / spec["file"]).is_file():
                rows = []
                for line in (folder / spec["file"]).read_text().splitlines():
                    cells = line.split("\t")
                    if len(cells) >= 3 and cells[1].isdigit() and cells[2].isdigit():
                        rows.append((cells[3] if len(cells) > 3 else "", int(cells[1]), int(cells[2])))
                intervals(rows, f"{tag} element", origin, origin + columns, problems)
                count = len(rows)
            else:
                problems.append(f"{tag} elements needs a width or a file in {folder}")
                continue
            if not 2 <= count <= 4096:
                problems.append(f"{tag} {count} elements; the regional release accepts 2 to 4,096")
    return problems


if __name__ == "__main__":
    found = check(Path(sys.argv[1]))
    print("\n".join(found) if found else "No problems found.")
    sys.exit(1 if found else 0)
