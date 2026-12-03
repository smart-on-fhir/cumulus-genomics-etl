# Preprocessing - VRS ID Appendation

This is a simple script that reads a VCF, and for
each variant, appends a new INFO column with the
GA4GH VRS ID.

## Setup

1. Source the project venv: `source .venv/bin/activate`
2. Initialize seqrepo: `seqrepo init`
3. Download the latest database: `seqrepo pull -i 2024-12-20`

## Usage

Make sure you have a vcf.gz and the corresponding tbi.

```bash
uv run python -m preprocessing.add_vrs_to_vcf \
  --vcf ./tests/data/test_no_vrs.vcf.gz \
  --vcf-build GRCh38 \
  --info-header IHL_VRS \
  --seq-repo-path /usr/local/share/seqrepo/2024-12-20/ \
  --output ./test_vrs.vcf.gz
```

- `vcf` and `vcf-build` are required. Be precise with casing
for the build.
- `info-header` defaults to `IHL_VRS`. If you have some
vcfs with a VRS ID and some without, we recommend matching
the column name in the annotated VCFs
- `seq-repo-path` is only necessary if you have a custom seqrepo path.
- `output` will default to the same directory as the input VCF
but with `.annotated` added to the extension. We encourage you
to specify an output path to avoid mount related breakages.

