CREATE TABLE annotation (
    vrs_id VARCHAR,
    key VARCHAR,
    val_arr_str VARCHAR[],
    val_arr_num REAL[],
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO annotation (
    vrs_id,
    key,
    val_arr_str,
    val_arr_num,
    run_id,
    chunk_id
) VALUES
    (
        'vrs.12345',
        'gene_symbol',
        ARRAY['BRCA1', 'RNF53'],
        ARRAY[],
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'vrs.67890',
        'allele_frequency',
        ARRAY[],
        ARRAY[0.0042, 0.0039, 0.0045],
        'run_2026_09_01',
        'chunk_002'
    );

CREATE TABLE annotation_info (
    key VARCHAR,
    number VARCHAR,
    number_long VARCHAR,
    val_type VARCHAR,
    description VARCHAR,
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO annotation_info (
    key,
    number,
    number_long,
    val_type,
    description,
    run_id,
    chunk_id
) VALUES
    (
        'AF',
        'A',
        '1',
        'Float',
        'Allele Frequency among Alt Alleles',
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'CLNSIG',
        '.',
        'UNKNOWN',
        'String',
        'Clinical significance for this single nucleotide variant',
        'run_2026_09_01',
        'chunk_002'
    );

CREATE TABLE sample_variant (
    vrs_id VARCHAR,
    genotype VARCHAR,
    sample_ids INT[],
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO sample_variant (
    vrs_id,
    genotype,
    sample_ids,
    run_id,
    chunk_id
) VALUES
    (
        'vrs.12345',
        '0/1',
        [0],
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'vrs.67890',
        '1/1',
        [1],
        'run_2026_09_01',
        'chunk_002'
    ),
    (
        'vrs.67890',
        '0/1',
        [0],
        'run_2026_09_01',
        'chunk_002'
    );
    
CREATE TABLE variant (
    chrom VARCHAR,
    start INTEGER,
    ref VARCHAR,
    alleles VARCHAR[],
    vrs_id VARCHAR,
    gene VARCHAR,
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO variant (
    chrom,
    start,
    ref,
    alleles,
    vrs_id,
    gene,
    run_id,
    chunk_id
) VALUES 
    (
        'chr17',
        43044295,
        'G',
        ARRAY['G', 'A'],
        'vrs.12345',
        'BRCA1',
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'chr13',
        32315474,
        'T',
        ARRAY['T', 'C', 'G'],
        'vrs.67890',
        'BRCA2',
        'run_2026_09_01',
        'chunk_002'
    );

CREATE TABLE vcf (
    file_name VARCHAR,
    date_parsed DATE,
    build VARCHAR,
    sample_ids VARCHAR[],
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO vcf (
    file_name,
    date_parsed,
    build,
    sample_ids,
    run_id,
    chunk_id
) VALUES
    (
      'cohort_2026_01.vcf.gz',
      DATE '2026-09-01',
      'GRCh38',
      ARRAY['HG002_sample', 'HG003_sample'],
      'run_2026_09_01',
      'chunk_001'
    ),
    (
        'pilot_study.vcf',
        DATE '2026-08-15',
        'GRCh37',
        ARRAY['NA12878_sample'],
        'run_2026_09_01',
        'chunk_002'
    );

-- Create Table
CREATE TABLE sample (
    resourceType VARCHAR,
    status VARCHAR,
    receivedTime VARCHAR,
    note VARCHAR,
    subject STRUCT(
        id VARCHAR,
        display VARCHAR,
        type VARCHAR,
        reference VARCHAR
    ),
    identifier STRUCT(
        system VARCHAR,
        value VARCHAR
    )[],
    _batch_number INTEGER,
    _vcf_id VARCHAR
);

-- Insert Data
INSERT INTO sample VALUES
(
    'Specimen',
    'available',
    '2026-01-01',
    'DNA sequencing data from sample ID SYNTH_F001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38',
    {'id': NULL, 'display': NULL, 'type': NULL, 'reference': '08fc9d15-9725-4e4e-89a0-fd47f7626a99'},
    [
        {'system': 'http://lab-info-system.org/specimens', 'value': 'HG002_sample'},
        {'system': 'http://internal.invalid/vcf-sample-index', 'value': '0'}
    ],
    1,
    '/mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz'
),
(
    'Specimen',
    'available',
    '2026-01-01',
    'DNA sequencing data from sample ID SYNTH_M001 in VCF /mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz with build GRCh38',
    {'id': NULL, 'display': NULL, 'type': NULL, 'reference': 'a8b5ff8b-0076-4ef5-ae41-b741ee3b16a4'},
    [
        {'system': 'http://lab-info-system.org/specimens', 'value': 'HG003_sample'},
        {'system': 'http://internal.invalid/vcf-sample-index', 'value': '1'}
    ],
    1,
    '/mnt/crdc/SYNTH_COHORT_10_JOINT.annotated.vcf.gz'
);