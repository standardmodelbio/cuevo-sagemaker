# CuEvo on Amazon SageMaker

Choose **Population genetics and GWAS** in the **CuEvo Comparative Genomics** Marketplace listing to access all eight operations through one subscribed Algorithm ARN in US East (N. Virginia). Older versions have different capabilities. Use one operation per network-isolated SageMaker training job. Inputs and outputs stay in your AWS account. No endpoint is required.

[Run an example](#run-the-sample) · [Open the eight-operation notebook](cuevo-operations.ipynb) · [Browse synthetic inputs](examples/)

## Choose an analysis

Each link opens a complete synthetic input channel. The final column describes the expected result for those files. The examples demonstrate the interface and have no biological interpretation.

| Operation | Input | Example result |
| --- | --- | --- |
| [`site-statistics`](examples/site-statistics/) | Aligned FASTA and Newick tree | Six numeric Zarr tracks across 256 positions and a conserved interval in TSV |
| [`tree-coevolution`](examples/tree-coevolution/) | Alignment, tree and element definitions | Five ranked pairs from eight tiles, with Fisher z scores and shared-branch counts |
| [`population-statistics`](examples/population-statistics/) | Regional VCF and sample roster | Allele counts and frequencies, Hudson FST, complete-call QC, KING kinship and dosage LD (r and r²) |
| [`population-diversity`](examples/population-diversity/) | Per-sample gVCFs, accessibility BED, reference and mutation rates | Nucleotide diversity, Watterson’s θ, Tajima’s D, folded frequency spectrum and observed/expected constraint |
| [`population-demography`](examples/population-demography/) | VCFs, genetic maps and target/outgroup IDs | 2,340 locus pairs, decay curves, founder age and intensity, jackknife and permutation results |
| [`population-relatedness`](examples/population-relatedness/) | BGZF VCF with genotype quality and depth | Genotype QC, KING, PC-Relate, IBD estimates, six retained relationships and two trios |
| [`population-fingerprint`](examples/population-fingerprint/) | Candidate VCF and observed base counts | Three shared markers, tied first ranks, one unscored candidate and exclusion reasons |
| [`gwas`](examples/gwas/) | PLINK BED/BIM/FAM and phenotype TSV | 27 association rows for nine variants and three traits, including three uninformative rows |

## Run the sample

1. Get access to the **CuEvo Comparative Genomics** offer and activate the subscription in the AWS account that will run the jobs. In AWS Marketplace, open the subscribed product, choose **Continue to configuration**, select **Population genetics and GWAS** and **US East (N. Virginia)**, and copy the SageMaker Algorithm ARN. For access or support, contact [model-support@standardmodel.bio](mailto:model-support@standardmodel.bio).
2. Use a private S3 bucket in that region and a SageMaker execution role in the subscribed account. The role must trust SageMaker, have `sagemaker:DescribeAlgorithm` on the subscribed ARN, and be able to read the input prefix and write to the output prefix. Your submitting identity needs permission to create and describe training jobs and to pass that role. The sample also uses your identity to upload inputs and download results. Check that your account has quota for the training instance selected below.
3. Set the following variables in the environment of a Python 3.11+ kernel with boto3, pyarrow and buyer-account credentials. Use the bucket name without `s3://`.

   ```sh
   export CUEVO_ALGORITHM_ARN='<ARN from your Marketplace subscription>'
   export CUEVO_EXECUTION_ROLE_ARN='<your SageMaker execution role ARN>'
   export CUEVO_S3_BUCKET='<your bucket name>'
   ```

4. Open the [operations notebook](cuevo-operations.ipynb). If you use separate buckets, set `CUEVO_OUTPUT_BUCKET` to your output bucket name. Choose an operation, review its inputs and instance, then submit once. The notebook downloads and previews the result. Each submission is billable. Your Marketplace agreement sets the software price. AWS bills training compute and storage separately.

## Prepare population and GWAS studies

Use the linked example's version 3 `request.json` as a template. Put the manifest and the named files directly under a new private S3 prefix. Use flat filenames. The manifest selects the operation. Keep VCF POS one-based. Request intervals are zero-based with an exclusive stop. Keep identifiers and allele orientation consistent across files.

- **Statistics** accepts prefiltered PASS diploid biallelic SNVs from one contig. The roster selects samples for every statistic. Hudson FST requires exactly two populations. QC flags do not filter other outputs. Read the JSON report and Parquet tables.
- **Diversity** uses reference blocks and SNVs from one sorted gVCF per person. Missing records supply no callable chromosomes. Use block DP and GQ minima. The BED selects accessible bases. For constraint, supply the matching FASTA region and trinucleotide rates. Inspect null reasons and information flags in the JSON results.
- **Demography** needs a genetic position for every retained marker in order. Map TSV positions are zero-based. Specify M or cM consistently. The allele-sharing Parquet table preserves pair order. Review fit convergence and undefined bins in the report before using estimates.
- **Relatedness** needs exact sample and record counts, PASS diploid autosomal SNVs, GT, GQ and AD or DP. Prune markers upstream. Set `pcs` to 0 for KING alone or a positive count for PC-Relate. Read `cohort.relatedness.json`, the compressed pairs table and family TSVs.
- **Fingerprints** use zero-based support positions and exact REF/ALT matches. Pool all nonreference observations for the final count. Use the same ordered roster in each VCF. Correlations describe compatibility and do not provide calibrated identity probabilities.
- **GWAS** uses additive hardcalls on autosomal biallelic SNVs. Confirm BIM A2 is reference before setting `bim_a2_is_ref` to true. Effects count A1. Alternatively use a PASS VCF with GT and omit that flag. Effects then count ALT. Match phenotype and numeric covariate rows by unique IID. Use continuous, binary or ordered categorical outcomes with family `continuous`, `binary` or `ordinal`. Specify level order for ordinal traits. Check `nulls.json` and the status in each Parquet row before using beta, standard error or −log₁₀(p). This version uses fixed effects.

Use one `ml.g5.xlarge` for site statistics, tree coevolution and relatedness. For the other examples use one `ml.m5.xlarge` if your agreement includes CPU training. A GPU instance can also run the CPU workflows. For GWAS, select `"device": "cuda"` on a GPU instance for CUDA scoring. The default is CPU. Check both your subscribed offer and service quota before submitting.

## Alignment analysis

CuEvo compares aligned DNA from several species and scores how quickly each position has changed over evolution. Give it an alignment and a species tree. Choose up to seven results, from a score at each base to a list of complete conserved elements. By default you get evidence for conservation or faster evolution (`phyloP`) and an estimated substitution rate (`site_rate`).

CuEvo can also compare whole elements, such as two conserved stretches of DNA. It ranks pairs by how similarly their evolutionary rates changed across branches of the species tree.

You can use CuEvo to:

- Find pairs of conserved elements that sped up or slowed down on the same mammalian lineages.
- Scan a chromosome for stretches that have changed unusually slowly across mammals.
- Score only the intervals around a set of candidate regulatory elements, using the full chromosome to estimate background base frequencies.
- Add evolutionary scores to a table of genomic positions by joining your coordinates to the output tracks.

The analysis runs as a network-isolated SageMaker **training job** in your AWS account. SageMaker reads your files from S3 and writes the finished tracks back to S3. You can download them as soon as the job completes. There is no endpoint to keep running.

## Performance on one GPU

### Individual statistics versus PHAST and GERP++

On an alignment of **241 species and 200,000 columns**, we timed each CuEvo method on one NVIDIA A100 (80 GB) and its reference tool on one CPU core. The numbers below are alignment columns per second.

| Statistic | Reference implementation | Reference CPU | CuEvo GPU | CuEvo speedup |
| --- | --- | ---: | ---: | ---: |
| Conservation or acceleration at one site | PHAST 1.9.9 `phyloP --method LRT` | 686 | 700,820 | **1,022×** |
| Probability that a site is conserved | PHAST `phastCons --estimate-rho` | 1,201 | 1,244,660 | **1,036×** |
| GERP rejected substitutions | GERP++ `gerpcol` | 2,698 | 851,200 | **316×** |

The benchmark used DNA simulated under the JC69 model, one tree and a shared host. CuEvo used single precision. The standalone phastCons benchmark disabled the invariant-site check for the simulated data. The SageMaker service keeps that check enabled and fits the conservation model across each submitted contig. The table measures individual statistics. The SageMaker timings below include input and output.

For phyloP, CuEvo also processed 3,353 columns per second on a single CPU thread (4.9× the PHAST throughput). For `site_rate`, CuEvo processed 949,707 columns per second on the A100. We did not time rate4site.

### End-to-end SageMaker runtime

We tested the scorer on human chromosome 21 using a 20-species alignment with **46,709,983 positions**. On one NVIDIA A10G (`ml.g5.xlarge`), scoring the whole chromosome and writing the two default tracks took **36.48 seconds** after FASTA import. From job creation to results in S3, the run took **5 minutes 13 seconds**, including the wait for capacity. [UCSC hg38 alignment used for the benchmark](https://hgdownload.soe.ucsc.edu/goldenPath/hg38/multiz20way/maf/)

| Same chromosome and tree | FASTA import | Score and write tracks | Creation to completion | SageMaker billable time |
| --- | ---: | ---: | ---: | ---: |
| Whole chromosome | 38.72 s | 36.48 s | 313 s | 169 s |
| Three intervals, 43,768 positions total | 38.84 s | 8.36 s | 257 s | 145 s |

Both tracks matched the whole-chromosome result exactly at every position in the three intervals. For the two default tracks, CuEvo keeps the requested sites on the GPU when they fit and processes larger requests in blocks. You can submit the whole chromosome in either case. These timings come from two default-track runs in the seller account.

With **all seven outputs** on the same chromosome and A10G, the whole job took **15 min 17 s** from submission to completion and returned **10,594 conserved elements**. The two original tracks matched the earlier release at all 46,709,983 positions. A separate job requested five intervals covering 43,770 positions and took **15 min 20 s**. The phastCons probabilities matched exactly at every selected position. All 3 overlapping elements had the same chromosome-wide boundaries, including one that crossed a processing-block boundary. Requesting a small range still takes time for these outputs because CuEvo fits and decodes the conservation model across the whole contig.

A separate subscribed buyer ran the four-species sample on the seven-output version. All six Zarr tracks matched the certification result exactly at all 256 positions. The buyer also recovered the same single conserved interval, from column 32 up to but excluding column 172.

## Prepare your own alignment

Put these files directly under one private S3 prefix, for example `s3://YOUR-BUCKET/cuevo/run-01/input/`. Upload them as individual, uncompressed files.

| File | Contents |
| --- | --- |
| Aligned DNA FASTA | One row per species, all the same aligned width. Wrapped lines, lowercase bases and IUPAC ambiguity symbols are supported. The first word of each header is the species ID. |
| Newick tree | Leaf names matching the unique FASTA species IDs, with finite, nonnegative branch lengths. Contigs can share a tree file. |
| `request.json` | Names the files and contigs, declares their dimensions, and selects the positions to score. Use flat filenames without directory components. |

### Choose your results

Supply a nonempty `scores` list at the top level of the version 2 manifest. The selection applies to every contig. An omitted list returns `phyloP` and `site_rate`, including on the earlier two-track release.

| Score name | What you receive |
| --- | --- |
| `phyloP` | Signed evidence that a site is evolving slower or faster than the neutral model. |
| `site_rate` | Maximum-likelihood substitution rate at the site, relative to the neutral tree. |
| `GERP_RS` | Rejected substitutions, the difference between expected and fitted substitutions on the part of the tree observed at the site. |
| `posterior_rate` | Posterior mean rate over eight discrete gamma categories (shape 1). |
| `relative_site_rate` | Posterior mean rate divided by the contig mean over finite-rate sites with at least two unambiguous observations. If no sites qualify, CuEvo returns ones and records a count of zero. |
| `phastCons` | Per-site probability of conservation under a two-state model fitted to the complete submitted contig. |
| `conserved_elements` | Full intervals of consecutive conserved states in the most likely chromosome-wide state path. |

For either conservation output, include invariant sites. The conservation model requires at least 5% invariant columns, fixes the conserved rate at 0.3, and fits transition parameters across the contig. A small window still requires full-contig work for conservation and normalized rates. An element overlapping two requested ranges is returned once with its complete boundaries.

Here is a version 2 request for two intervals in a chromosome alignment. Replace the dimensions with the actual sequence count and aligned width of your FASTA. Omit `regions` to score every column. Add entries to `contigs` to score multiple contigs in one job.

```json
{
  "version": 2,
  "operation": "site-statistics",
  "scores": ["phyloP", "site_rate", "GERP_RS", "posterior_rate", "relative_site_rate", "phastCons", "conserved_elements"],
  "contigs": [
    {
      "name": "chr21",
      "alignment": "chr21.fasta",
      "tree": "species.nwk",
      "rows": 20,
      "columns": 46709983,
      "reference": {"assembly": "hg38", "start": 0},
      "region_coordinates": "reference",
      "regions": [
        {"name": "window_a", "start": 12000000, "stop": 12005000},
        {"name": "window_b", "start": 25000000, "stop": 25032768}
      ]
    }
  ]
}
```

**Coordinates.** All intervals are zero-based and exclude `stop`. Give intervals unique names and put them in ascending, nonoverlapping order within each contig. By default, bounds and returned positions index alignment columns. Supply `reference` only if your alignment has exactly one column per consecutive reference base, starting at the specified offset. This makes the output positions genomic coordinates. Add `"region_coordinates": "reference"` to use genomic coordinates for the input bounds too. For an alignment that includes insertions relative to the reference, omit both fields and use alignment coordinates.

**Background model.** CuEvo estimates F81 base frequencies from the entire FASTA for each contig, even when you select intervals. To reproduce a subset of a chromosome run, submit the same full FASTA and tree and specify the intervals in the manifest. A FASTA trimmed to an interval fits a different background. Published phyloP tracks may use a different neutral model.

The earlier version 1 manifest accepts `version`, `operation`, `rows` and `columns`, and fixed filenames `alignment.fasta` and `tree.nwk`. Use version 2 for score selection, named contigs, ranges or reference coordinates.

## Rank pairs of elements by coevolution

Choose **Population genetics and GWAS** or the earlier **Regional element ERC** version of the subscribed Algorithm. Use the same S3 channel, FASTA, tree and job submission shown below. The [ERC sample notebook](cuevo-element-erc.ipynb) runs a complete example with synthetic data. It submits one billable training job.

For your own data, place a tab-separated BED3 or BED4 file alongside your regional alignment. Each row defines one element. A fourth column supplies its name. You can also supply the `conserved-elements.tsv` from a CuEvo site-statistics job. Include only complete intervals within the submitted region for that contig. The coordinates are zero-based and exclude the stop position.

```json
{
  "version": 2,
  "operation": "tree-coevolution",
  "statistic": "fisher-z",
  "top_k": 100,
  "minimum_shared_branches": 20,
  "contigs": [{
    "name": "chr21",
    "alignment": "chr21-window.fasta",
    "tree": "species.nwk",
    "rows": 20,
    "columns": 262144,
    "reference": {"assembly": "hg38", "start": 33000000},
    "elements": {"file": "conserved-elements.tsv"}
  }]
}
```

With this reference declaration, an element starting at 33,000,000 starts in the first FASTA column. Omit `reference` to give element positions in alignment columns starting at zero. To split the FASTA into consecutive tiles, replace `elements` with `{"width": 128}`. CuEvo includes a shorter final tile. Elements within a contig must be disjoint. Adjacent rows stay separate, even if they share a name. Each contig is a separate ranking.

CuEvo fits base frequencies to the submitted alignment, estimates substitutions along each branch, and adjusts each element’s rates for the branch trend shared across the submitted elements. The choice of elements can therefore affect a pair’s score. Each pair uses only branches observed for both elements. The regional release accepts 2 to 4,096 elements per contig and checks GPU memory before importing the FASTA. All candidate pairs are compared even when you ask for only a few results.

The default statistic, `fisher-z`, scales the signed correlation by the number of shared branches. Choose `pearson` for the signed correlation itself. The default minimum is 20 shared branches and the lowest allowed value is 4. `top_k` defaults to 1,000 and accepts 1 through 100,000. The output ranks both positive and negative scores by absolute value. These are rankings. The service does not calculate p-values for them.

The usual `output/output.tar.gz` contains three files per contig.

| File | How to use it |
| --- | --- |
| `retained-pairs-v1.parquet` | Each row contains `left`, `right`, `score` and `shared_branches`. The first row has the largest absolute score. The table can be empty if no pair qualifies. |
| `elements.tsv` | Join `left` and `right` to `element_id` to recover each element’s contig, start, exclusive stop and optional BED name. |
| `tree-coevolution-v1.json` | Records the fitted frequencies, coordinate system, settings and counts of candidate, scored and retained pairs. |

## Submit your alignment

You can submit from a script, the AWS CLI or any AWS SDK. For example, upload the directory containing your files with the AWS CLI:

```sh
aws s3 cp ./input/ "s3://$CUEVO_S3_BUCKET/cuevo/run-01/input/" --recursive
```

Then run this Python script with the environment variables above. Use a fresh input prefix for each dataset. Size the volume for the staged FASTA, conversion files and output tracks. The example settings below are for the small sample. For comparison, the all-seven chromosome 21 jobs above used 50 GiB of disk and a 10,800-second runtime limit. Allow time for full-contig fitting and decoding even when requesting a few ranges.

```python
import os
from uuid import uuid4

import boto3

algorithm = os.environ["CUEVO_ALGORITHM_ARN"]
bucket = os.environ["CUEVO_S3_BUCKET"]
sm = boto3.client("sagemaker", region_name=algorithm.split(":")[3])
job = f"cuevo-{uuid4().hex[:16]}"
output = f"s3://{bucket}/cuevo/results"

sm.create_training_job(
    TrainingJobName=job,
    RoleArn=os.environ["CUEVO_EXECUTION_ROLE_ARN"],
    AlgorithmSpecification={"AlgorithmName": algorithm, "TrainingInputMode": "File"},
    EnableNetworkIsolation=True,
    InputDataConfig=[{
        "ChannelName": "analysis",
        "ContentType": "application/octet-stream",
        "InputMode": "File",
        "CompressionType": "None",
        "DataSource": {"S3DataSource": {
            "S3DataType": "S3Prefix",
            "S3Uri": f"s3://{bucket}/cuevo/run-01/input/",
            "S3DataDistributionType": "FullyReplicated",
        }},
    }],
    OutputDataConfig={"S3OutputPath": output},
    ResourceConfig={"InstanceType": "ml.g5.xlarge", "InstanceCount": 1, "VolumeSizeInGB": 50},
    StoppingCondition={"MaxRuntimeInSeconds": 900},
    ProfilerConfig={"DisableProfiler": True},
)
print("Job:", job)
print("Result when completed:", f"{output}/{job}/output/output.tar.gz")
```

Check the job in the SageMaker console under **Training jobs**. If it fails, inspect the failure reason there or in `DescribeTrainingJob.FailureReason`. For an access error mentioning the Algorithm, check the execution role's permission to describe the exact subscribed ARN. For input errors, check declared dimensions, species IDs and interval bounds. SageMaker stages the files on disk before CuEvo validates them.

## Read the results

Once the job shows `Completed`, download the printed S3 URI and extract it:

```sh
aws s3 cp "s3://$CUEVO_S3_BUCKET/cuevo/results/<job-name>/output/output.tar.gz" result.tar.gz
mkdir -p result
tar -xzf result.tar.gz -C result
```

For one contig, `site-scores.zarr` contains the requested numeric arrays and their shared `positions` array. Element `i` of `positions` is the coordinate of element `i` in each numeric track. Use the positions when joining disjoint ranges. With the Python package `zarr` version 3 installed:

```python
import zarr

tracks = zarr.open_group("result/site-scores.zarr", mode="r")
for name in tracks.array_keys():
    print(name, tracks[name][:10])
```

When you request elements, read `conserved-elements.tsv` for the contig name, zero-based start and exclusive stop. A successful run with no calls returns only the header. An elements-only run returns this file and the manifest and omits the Zarr store.

Read `site-statistics-v1.json` alongside the tracks for the coordinate system, fitted base frequencies and run diagnostics. For multiple contigs, start with the top-level `manifest.json`. Each contig has its requested artifacts and run manifest under `contigs/<name>/`. SageMaker also writes `model.tar.gz` for optional single-column inference. The complete analysis tracks are in `output.tar.gz`.
