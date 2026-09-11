CREATE TABLE annotation (
    vrs_id VARCHAR,
    key VARCHAR,
    val_str VARCHAR,
    val_num REAL,
    val_arr_str VARCHAR[],
    val_arr_num REAL[],
    run_id VARCHAR,
    chunk_id VARCHAR
);

INSERT INTO annotation (
    vrs_id,
    key,
    val_str,
    val_num,
    val_arr_str,
    val_arr_num,
    run_id,
    chunk_id
) VALUES
    (
        'vrs.12345',
        'gene_symbol',
        'BRCA1',
        NULL,
        ARRAY['BRCA1', 'RNF53'],
        NULL,
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'vrs.67890',
        'allele_frequency',
        NULL,
        0.0042,
        NULL,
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
    sample_ids VARCHAR[],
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
        ['HG002_sample'],
        'run_2026_09_01',
        'chunk_001'
    ),
    (
        'vrs.67890',
        '1,1',
        ['HG003_sample'],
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