import logging

import cyvcf2

logger = logging.getLogger()
logger.setLevel("INFO")


def create_vcf_object(
    index_file_key: str, vcf_file_bucket: str, vcf_file_key: str, s3
) -> cyvcf2.VCF:
    logger.info("Downloading tbi...")
    local_tbi = "/tmp/file.vcf.gz.tbi"
    s3.download_file(vcf_file_bucket, index_file_key, local_tbi)
    logger.info("Generating presigned URL")
    vcf_url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": vcf_file_bucket, "Key": vcf_file_key},
        ExpiresIn=3600,
    )
    vcf_url = vcf_url.replace("https://", "http://")
    logger.info("Constructing VCF")
    vcf = cyvcf2.VCF(vcf_url)
    vcf.set_index(local_tbi)
    return vcf
