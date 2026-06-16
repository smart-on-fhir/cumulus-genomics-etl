# Cumulus Genomic Data Requests

## Introduction  
  
Cumulus makes genomic data available to researchers via data request. Currently, we store data from 8354 patients, covering 104,646,981 distinct variants sourced from 8 different VCFs. We also store the annotations for these VCFs. Because specific annotations are not part of the VCF standard, our annotation coverage varies - not every VCF we ingest has every annotation. Furthermore, not every annotation can be applied to every variant (example: gene for non exonic locations).  
A  breakdown of what annotations we have and their coverage is included at the end of this document.   

## Filtering Data  
  
When requesting data, we can filter by the following:  
  
- Genomic coordinates: _Give me all the variants at chr: 1, pos: 12345678_  
- Specific variants: _Give me all the samples with a variant chr: 1, pos: 12345678, ref: ACG, alt: GCA_  
- Annotation:  
  - Presence: _Give me all the variants that have been annotated with Variant_severity_  
  - Value: _Give me all the variants where Gene_with_variant=BRAF_  
  - Range: _Give me all the variants where Variant_frequency_in_gnomAD > 0.1_  
- Sample ID: _Give me all the genomic data for these samples IDs: _  
- MRN: _Give me all the genomic data for these MRNs: _
  
## Data Format  
  
We deliver VCFs that are generated at request time. They won't have headers for batch specific stuff like regions, but they will have INFO columns, the requested variants, and all the annotations we have for them.

## Annotation Breakdown

### AC  

**Description**: Allele count in genotypes    
**Value type**: Integer  
**Coverage**: 100%  
  
### AN  

**Description**: Total number of alleles in called genotypes    
**Value type**: Integer  
**Coverage**: 100%  
  
### CSQ  

**Description**: Consequence annotations from Ensembl VEP. Format: Allele|Consequence|IMPACT|SYMBOL|Gene|Feature_type|Feature|BIOTYPE|EXON|INTRON|HGVSc|HGVSp|cDNA_position|CDS_position|Protein_position|Amino_acids|Codons|Existing_variation|ALLELE_NUM|DISTANCE|STRAND|FLAGS|VARIANT_CLASS|SYMBOL_SOURCE|HGNC_ID|CANONICAL|MANE|MANE_SELECT|MANE_PLUS_CLINICAL|TSL|ENSP|SWISSPROT|TREMBL|UNIPARC|UNIPROT_ISOFORM|REFSEQ_MATCH|SOURCE|REFSEQ_OFFSET|GIVEN_REF|USED_REF|BAM_EDIT|DOMAINS|HGVS_OFFSET|AF|AFR_AF|AMR_AF|EAS_AF|EUR_AF|SAS_AF|gnomADe_AF|gnomADe_AFR_AF|gnomADe_AMR_AF|gnomADe_ASJ_AF|gnomADe_EAS_AF|gnomADe_FIN_AF|gnomADe_MID_AF|gnomADe_NFE_AF|gnomADe_REMAINING_AF|gnomADe_SAS_AF|gnomADg_AF|gnomADg_AFR_AF|gnomADg_AMI_AF|gnomADg_AMR_AF|gnomADg_ASJ_AF|gnomADg_EAS_AF|gnomADg_FIN_AF|gnomADg_MID_AF|gnomADg_NFE_AF|gnomADg_REMAINING_AF|gnomADg_SAS_AF|CLIN_SIG|SOMATIC|PHENO|MOTIF_NAME|MOTIF_POS|HIGH_INF_POS|MOTIF_SCORE_CHANGE|TRANSCRIPTION_FACTORS|Condel|am_class|am_genome|am_pathogenicity|am_protein_variant|am_transcript_id|am_uniprot_id|CADD_phred|CADD_raw|Polyphen2_HDIV_pred|Polyphen2_HDIV_score|Polyphen2_HVAR_pred|Polyphen2_HVAR_score|REVEL_score|SIFT4G_pred|SIFT4G_score|SIFT_pred|SIFT_score|VARITY_R_LOO_score|gnomAD_100x_cov|gnomAD_10x_cov|gnomAD_15x_cov|gnomAD_1x_cov|gnomAD_20x_cov|gnomAD_25x_cov|gnomAD_30x_cov|gnomAD_50x_cov|gnomAD_5x_cov|gnomAD_mean_cov|gnomAD_median_approx_cov|gnomAD_total_DP_cov|LoFtool|pLI_gene_value|SpliceAI_pred_DP_AG|SpliceAI_pred_DP_AL|SpliceAI_pred_DP_DG|SpliceAI_pred_DP_DL|SpliceAI_pred_DS_AG|SpliceAI_pred_DS_AL|SpliceAI_pred_DS_DG|SpliceAI_pred_DS_DL|SpliceAI_pred_SYMBOL    
**Value type**: String  
**Coverage**: 100%  
  
### Gene_with_variant  

**Description**: The official symbol for a gene affected by a variant.    
**Value type**: String  
**Coverage**: 55%  
  
### Variant_class  

**Description**: A standardized term from the Sequence Ontology (http://www.sequenceontology.org) to describe the type of a variant. Possible values: SNV, deletion, insertion.    
**Value type**: Enum  
**Possible values**: deletion, insertion, SNV  
**Coverage**: 100%  
  
  
### Variant_consequence_calculated  

**Description**: A standardized term from the Sequence Ontology (http://www.sequenceontology.org) to describe the calculated consequence of a variant.    
**Value type**: Enum  
**Possible values**: incomplete_terminal_codon_variant, intergenic_variant, stop_gained, TFBS_ablation, inframe_insertion, splice_polypyrimidine_tract_variant, regulatory_region_variant, upstream_gene_variant, 5_prime_UTR_variant, coding_sequence_variant, splice_region_variant, protein_altering_variant, inframe_deletion, non_coding_transcript_exon_variant, synonymous_variant, stop_lost, TF_binding_site_variant, intron_variant, missense_variant, splice_donor_5th_base_variant, start_lost, stop_retained_variant, frameshift_variant, splice_donor_variant, non_coding_transcript_variant, mature_miRNA_variant, downstream_gene_variant, splice_acceptor_variant, splice_donor_region_variant, 3_prime_UTR_variant  
**Coverage**: 100%  
  
### Variant_frequency_as_text  

**Description**: The variant allele frequency in gnomAD combined population as discrete text categories. Possible values: Novel, Rare (variant frequency less than 1%), Common (variant frequency greater than or equal to 1%).    
**Value type**: Enum  
**Possible values**: Common, Novel, Rare  
**Coverage**: 100%  
  
### Variant_frequency_in_gnomAD  

**Description**: The variant allele frequency in gnomAD combined population.    
**Value type**: Float  
**Range**: \[0, 1.0\]  
**Coverage**: 100%  
  
### Variant_severity  

**Description**: The severity for the calculated consequence of a variant on a gene. Possible values: HIGH (frameshift, splice disrupting, or truncating variants), MODERATE (non-frameshift insertions or deletions, variants altering protein sequencing without affecting its length), LOW (other coding sequence variants including synonymous variants).    
**Value type**: Enum  
**Possible values**: HIGH, MODERATE, LOW  
**Coverage**: 2%  