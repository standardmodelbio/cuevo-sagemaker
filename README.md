# CuEvo Site Statistics on Amazon SageMaker

CuEvo compares aligned DNA from several species and scores how quickly each position has changed over evolution. Give it an alignment and a species tree. You get two tracks, one showing evidence for conservation or faster evolution (`phyloP`) and one estimating the relative substitution rate (`site_rate`).

You can use CuEvo to:

- Scan a chromosome for stretches that have changed unusually slowly across mammals.
- Score only the intervals around a set of candidate regulatory elements, using the full chromosome to estimate background base frequencies.
- Add evolutionary scores to a table of genomic positions by joining your coordinates to the output tracks.

The analysis runs as a network-isolated SageMaker **training job** in your AWS account. SageMaker reads your files from S3 and writes the finished tracks back to S3. You can download them as soon as the job completes. There is no endpoint to keep running.

## Performance on one GPU

### CuEvo versus PHAST phyloP

On an alignment of **241 species and 200,000 columns**, CuEvo scored **1,022× as many columns per second** on one NVIDIA A100 as PHAST `phyloP` did on one CPU core. Both ran the per-site likelihood-ratio test for conservation or acceleration. A CPU-only CuEvo run on the same workload measured 4.9× the PHAST throughput.

| Implementation | Hardware | Alignment columns per second |
| --- | --- | ---: |
| PHAST 1.9.9 `phyloP --method LRT` | 1 CPU core | 686 |
| CuEvo `phylop_lrt` | 1 CPU thread | 3,353 |
| CuEvo `phylop_lrt` | 1 NVIDIA A100 (80 GB) | 700,820 |

We measured these rates on a shared host using DNA simulated under the JC69 model and a single tree. CuEvo used single precision. The **1,022×** figure applies to phyloP scoring on this workload. For the other Marketplace track, `site_rate`, CuEvo processed **949,707 columns per second** on the same GPU. We did not time rate4site, so its relative speed is unknown.

### End-to-end SageMaker runtime

We tested the scorer on human chromosome 21 using a 20-species alignment with **46,709,983 positions**. On one NVIDIA A10G (`ml.g5.xlarge`), scoring the whole chromosome and writing both tracks took **36.48 seconds** after FASTA import. From job creation to results in S3, the run took **5 minutes 13 seconds**, including the wait for capacity. [UCSC hg38 alignment used for the benchmark](https://hgdownload.soe.ucsc.edu/goldenPath/hg38/multiz20way/maf/)

| Same chromosome and tree | FASTA import | Score and write tracks | Creation to completion | SageMaker billable time |
| --- | ---: | ---: | ---: | ---: |
| Whole chromosome | 38.72 s | 36.48 s | 313 s | 169 s |
| Three intervals, 43,768 positions total | 38.84 s | 8.36 s | 257 s | 145 s |

Both tracks matched the whole-chromosome result exactly at every position in the three intervals. The scorer keeps a request in GPU memory when it fits and processes larger alignments in blocks. You can submit the whole chromosome in either case. These timings come from individual runs in the seller account. A separate test of the Marketplace subscription in a buyer account reproduced the certification scores at all 256 positions in a synthetic alignment.

## Run the sample

1. Get access to the **CuEvo Site Statistics** private offer and activate the subscription in the AWS account that will run the jobs. In AWS Marketplace, open the subscribed product, choose **Continue to configuration**, select **US East (N. Virginia)**, and copy the SageMaker Algorithm ARN. For access or support, contact [model-support@standardmodel.bio](mailto:model-support@standardmodel.bio).
2. Use a private S3 bucket in that region and a SageMaker execution role in the subscribed account. The role must trust SageMaker, have `sagemaker:DescribeAlgorithm` on the subscribed ARN, and be able to read the input prefix and write to the output prefix. Your submitting identity needs permission to create and describe training jobs and to pass that role. The sample also uses your identity to upload inputs and download results. Check that your account has quota for one `ml.g5.xlarge` training instance.
3. Set the following variables in the environment of a Python kernel with Boto3 and buyer-account credentials. Use the bucket name without `s3://`.

   ```sh
   export CUEVO_ALGORITHM_ARN='<ARN from your Marketplace subscription>'
   export CUEVO_EXECUTION_ROLE_ARN='<your SageMaker execution role ARN>'
   export CUEVO_S3_BUCKET='<your bucket name>'
   ```

4. Run the [sample notebook](cuevo-site-statistics.ipynb). It uploads a four-species alignment, submits one billable GPU job and shows where to retrieve the archive. Your Marketplace agreement sets the software price. AWS bills training compute and storage separately.

## Prepare your own data

Put these files directly under one private S3 prefix, for example `s3://YOUR-BUCKET/cuevo/run-01/input/`. Upload them as individual, uncompressed files.

| File | Contents |
| --- | --- |
| Aligned DNA FASTA | One row per species, all the same aligned width. Wrapped lines, lowercase bases and IUPAC ambiguity symbols are supported. The first word of each header is the species ID. |
| Newick tree | Leaf names matching the unique FASTA species IDs, with finite, nonnegative branch lengths. Contigs can share a tree file. |
| `request.json` | Names the files and contigs, declares their dimensions, and selects the positions to score. Use flat filenames without directory components. |

Here is a version 2 request for two intervals in a chromosome alignment. Replace the dimensions with the actual sequence count and aligned width of your FASTA. Omit `regions` to score every column. Add entries to `contigs` to score multiple contigs in one job.

```json
{
  "version": 2,
  "operation": "site-statistics",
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

The sample notebook uses the shorter version 1 manifest, with `version`, `operation`, `rows` and `columns`, and fixed filenames `alignment.fasta` and `tree.nwk`. Use version 2 for named contigs, ranges or reference coordinates.

## Submit your alignment

You can submit from a script, the AWS CLI or any AWS SDK. For example, upload the directory containing your files with the AWS CLI:

```sh
aws s3 cp ./input/ "s3://$CUEVO_S3_BUCKET/cuevo/run-01/input/" --recursive
```

Then run this Python script with the environment variables above. Use a fresh input prefix for each dataset. Size the volume for the staged FASTA, conversion files and output tracks. The 50 GiB volume and 15-minute runtime limit below are the settings used for the small buyer test.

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

For one contig, `site-scores.zarr` contains three parallel arrays. Element `i` of `positions` is the coordinate of element `i` in both score tracks. Use the positions when joining disjoint ranges. With the Python package `zarr` version 3 installed:

```python
import zarr

tracks = zarr.open_group("result/site-scores.zarr", mode="r")
for name in ("positions", "phyloP", "site_rate"):
    print(name, tracks[name][:10])
```

Read `site-statistics-v1.json` alongside the tracks for the coordinate system, fitted base frequencies and run diagnostics. For multiple contigs, start with the top-level `manifest.json`. Each contig has its own store and run manifest under `contigs/<name>/`. SageMaker also writes `model.tar.gz` for optional single-column inference. The complete analysis tracks are in `output.tar.gz`.
