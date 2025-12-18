WITH inputs AS (
  SELECT 
    %s AS sample_ids,
    %s AS vcf_names,
    %s AS builds,
),
sample_id_list AS (
  SELECT
    VALUE AS sample_id,
    INDEX AS position
  FROM inputs,
  LATERAL SPLIT_TO_TABLE(inputs.sample_ids, ',')
),
vcf_name_list AS (
  SELECT
    VALUE AS vcf_name,
    INDEX AS position
  FROM inputs,
  LATERAL SPLIT_TO_TABLE(inputs.vcf_names, ',')
),
builds_list AS (
  SELECT
    VALUE AS build,
    INDEX AS position
  FROM inputs,
  LATERAL SPLIT_TO_TABLE(inputs.builds, ',')
),
patient_and_sample AS (
  SELECT
    a.sample_id,
    b.vcf_name,
    c.build,
    i2b2_uuid.patient_ide AS mrn,
  FROM sample_id_list a
  JOIN vcf_name_list b ON a.position = b.position
  JOIN builds_list c ON a.position = c.position
  LEFT JOIN i2b2_uuid ON a.sample_id = i2b2_uuid.patient_uuid
),
filtered_codes AS (
    SELECT start_date, patient_uuid
    FROM I2B2_UUID ids
        LEFT JOIN protocol_observation_fact_sv obs ON obs.patient_num = ids.patient_num
    WHERE
        STARTSWITH(CONCEPT_CD, 'SPECIMENS:NA.DNA')
        AND START_DATE > '1900-01-01'
)
select
    patient_and_sample.sample_id as SAMPLE_ID,
    patient_and_sample.vcf_name as VCF_NAME,
    COALESCE(patient_and_sample.mrn, '-1') AS MRN,
    COALESCE(TO_VARCHAR(MAX(start_date), 'YYYY-MM-DD"T"HH24:MI:SS'), 'UNKNOWN') AS DATE_RECEIVED,
    patient_and_sample.build as BUILD
FROM
    patient_and_sample
    LEFT JOIN filtered_codes ON filtered_codes.patient_uuid = patient_and_sample.sample_id
GROUP BY MRN, patient_and_sample.sample_id, patient_and_sample.build, patient_and_sample.vcf_name;
