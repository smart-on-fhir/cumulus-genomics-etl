# Cumulus Genomics ETL

## Intro

This repo houses the logic to store and query genomic data in the Cumulus ecosystem. It consists of and ETL that ingests VCF files and stores them in S3, a REST API for querying the data, and an export system for delivering VCF excerpts to researchers.

Here's a friendly architecture diagram: 

![architecture.png](architecture.png)

## Data Requirements

We try to accept as many different VCF formats as we possibly can. Here are our requirements and recommendations:

- File formats: `vcf.gz` with a corrosponding `vcf.gz.tbi`
- Required annotations:
    - `IHL_VRS`: the VRS ID for the variant. [Official documentation](https://www.ga4gh.org/product/variation-representation/)
    - If you do not have VRS annotations present in your VCFs, we have a preprocessing script that can append them for you
    [documentation](./preprocessing/README.md)
- Recommended annotations:
    - `IHL_GENE`: the gene or genes for the variant. If you don't include this, you will not be able to query for specific genes.

## Deployment

This is designed to be deployed in AWS. See [documentation](./cloud_formation/README.md)

## Queries

We support running count queries against the ingested data. This is very much a work in progress, but here
is the query object:

```ts
type Query = {
	vrs_id: string[],
	regions: {chromosome: string, start: number, end: number}[]
    genes: string[],
    frequency: 'rare'|'low_frequency'|'common'[],
    pathogenicity: 'pathogenic'|'likely_pathogenic'|'unknown'|'likely_benign'|'benign'[],
    annotations: {key: string, value: string[], min: number, max: number}[],
    MRNs: string[],
    sample_ids: string[],
}

```

## Renaming Identifiers

Sample IDs and MRNs can both be renamed using the `IdAlias` lambda. In practice, none of the identifiers in the underlying
database are renamed. Rather, we alias from new identifier to old. You can trigger this lambda by submitting objects to
the `AliasQueue`. Here are examples for sample_id and mrn renames:

Sample ID:
```json
{
  "sample_id": "my_original_sample_id",
  "alias": "my_new_sample_id"
}
```

MRN:
```json
{
  "mrn": "my_original_mrn",
  "alias": "my_new_mrn"
}
```

## Export

We support the export of VCF excerpts. It's important to call them excerpts. The variants and calls we produce
are correct, but we omit information normally found in a VCF like reference genome and coverage. We have to do this
because we're constructing a VCF out of multiple VCF sources that do not necessarily have identical reference
genomes or coverages.

[Technical documentation](./export/README.md)

[User documentation](./export/User_README.md)
