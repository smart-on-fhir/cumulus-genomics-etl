# Cumulus Genomics REST API

A RESTful API for viewing raw genomic data, and writing queries against that data.

## Deployment

## API Useage

The base URL for the deployed API is:

```bash
export API_ROOT='https://<api-id>.execute-api.<region>.amazonaws.com/<stage>'
```

### GET /variant/{vrs_id}

Returns the variant metadata for a specific VRS identifier.

```bash
curl -X GET "$API_ROOT/variant/ga4gh-VR-123"
```

### GET /variant/{vrs_id}/{sample_id}

Returns the variant record for a particular VRS identifier restricted to a single sample.

```bash
curl -X GET "$API_ROOT/variant/ga4gh-VR-123/SAMPLE-001"
```

### GET /sample/{sample_id}

Returns the metadata for a specific sample record.

```bash
curl -X GET "$API_ROOT/sample/SAMPLE-001"
```

### GET /vcf/{vcf_id}

Returns the VCF metadata and sample identifiers associated with a given VCF file name.

```bash
curl -X GET "$API_ROOT/vcf/ccdg.vcf"
```

### GET /annotation/{annotation_key}

Returns the schema metadata for an annotation key, including type and description.

```bash
curl -X GET "$API_ROOT/annotation/clinvar_significance"
```

### GET /annotation/{annotation_key}/{vrs_id}

Returns the annotation values for a given annotation key and VRS identifier.

```bash
curl -X GET "$API_ROOT/annotation/clinvar_significance/ga4gh-VR-123"
```

## Query API

The query API provides a means to write more sophisticated, slower queries. Each of these endpoints
accepts a filter object, posts a query to the database, and returns a UUID for that query. You can then
poll the `/query/results` endpoint for the result. That endpoint will 202 if the query is still running.

### POST /query/sample

Queries sample-level records using filtering criteria such as sample IDs, MRNs, or genotype conditions.

```bash
curl -X POST "$API_ROOT/query/sample" \
  -H "Content-Type: application/json" \
  -d '{
    "sample_ids": [1],
    "mrns": ["MRN-1001"],
    "genotypes": ["0/1"]
  }'
```

### POST /query/variant

Queries variant records using filters like VRS IDs, genomic regions, genes, pathogenicity, frequency, and annotations.

```bash
curl -X POST "$API_ROOT/query/variant" \
  -H "Content-Type: application/json" \
  -d '{
    "vrs_ids": ["ga4gh-VR-123"],
    "genes": ["BRCA1"],
    "regions": [{"chromosome": "chr17", "start": 43000000, "end": 43100000}],
    "frequency": {"val": 0.01, "operator": "<="},
    "pathogenicity": ["Likely_pathogenic"]
  }'
```

### POST /query/annotation

Queries annotation values for sample or variant records using annotation filters and standard variant query criteria.

```bash
curl -X POST "$API_ROOT/query/annotation" \
  -H "Content-Type: application/json" \
  -d '{
    "annotations": [{
      "type": "string",
      "key": "gene_symbol",
      "value": ["BRCA1"]
    }],
    "sample_ids": [1]
  }'
```

### POST /query/sample/count

Returns the number of sample records matching the provided filters instead of returning row data.

```bash
curl -X POST "$API_ROOT/query/sample/count" \
  -H "Content-Type: application/json" \
  -d '{
    "mrns": ["MRN-1001"]
  }'
```

### POST /query/variant/count

Returns the count of variant records matching the supplied variant filters.

```bash
curl -X POST "$API_ROOT/query/variant/count" \
  -H "Content-Type: application/json" \
  -d '{
    "genes": ["BRCA1"],
    "regions": [{"chromosome": "chr17", "start": 43000000, "end": 43100000}]
  }'
```

### POST /query/annotation/count

Returns the number of annotation matches for the supplied annotation filters and query criteria.

```bash
curl -X POST "$API_ROOT/query/annotation/count" \
  -H "Content-Type: application/json" \
  -d '{
    "annotations": [{
      "type": "string",
      "key": "gene_symbol",
      "value": ["BRCA1"]
    }]
  }'
```

### GET /query/results/{execution_id}

Polls the status and result payload of an Athena-backed query using the execution ID returned by a POST /query/* request.

```bash
curl -X GET "$API_ROOT/query/results/3d4f7c80-3e0d-4f84-9c23-b7e5bca4e5a6"
```
