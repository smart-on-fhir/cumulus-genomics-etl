# Genomics schema ERD

Source: [`data_types.py`](../shared_src/python/shared/data_types.py)

```mermaid
erDiagram
    direction LR

    genomics_variant {
        string chrom "required"
        int start "required"
        string ref "required"
        string[] alleles "required"
        string vrs_id "required"
        string gene "required"
    }

    genomics_sample_variant {
        string vrs_id "required"
        string genotype "required"
        int[] sample_ids "required; VCF index"
        string vcf_id "required"
    }

    genomics_annotation {
        string vrs_id "required"
        string key "required"
        string[] val_arr_str "required"
        float[] val_arr_num "required"
    }

    genomics_annotation_info {
        string key "required"
        string number "required"
        string number_long "required"
        string val_type "required"
        string description "required"
    }

    genomics_vcf {
        string file_name "required"
        date date_parsed "optional"
        string build "optional"
        string[] sample_ids "required; VCF order"
    }

    genomics_sample {
        string resourceType "required"
        string status "optional"
        string receivedTime "optional"
        string note "optional"
        struct subject "optional; expanded below"
        struct[] identifier "optional; expanded below"
        int _batch_number "required"
        string _vcf_id "required"
    }

    sample_subject {
        string id "optional"
        string display "optional"
        string type "optional"
        string reference "optional"
    }

    sample_identifier {
        string system "required"
        string value "required"
    }

    genomics_sample_alias {
        string sample_id "required"
        string alias "required"
    }

    genomics_mrn_alias {
        string mrn "required"
        string alias "required"
    }

    genomics_variant ||..o{ genomics_sample_variant : "vrs_id"
    genomics_variant ||..o{ genomics_annotation : "vrs_id"
    genomics_annotation_info ||..o{ genomics_annotation : "key"
    genomics_vcf ||..o{ genomics_sample_variant : "file_name = vcf_id"
    genomics_vcf ||..o{ genomics_sample : "file_name = _vcf_id"
    genomics_sample }o..o{ genomics_sample_variant : "VCF and sample index membership"
    genomics_sample }o..o{ genomics_sample_alias : "identifier sample name = sample_id"
    genomics_sample ||--o| sample_subject : "embedded subject"
    genomics_sample ||--o{ sample_identifier : "embedded identifiers"
```

