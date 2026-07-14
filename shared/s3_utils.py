import logging

import cyvcf2

logger = logging.getLogger()
logger.setLevel("INFO")


def create_vcf_object(
    index_file_key: str, vcf_file_bucket: str, vcf_file_key: str, s3
) -> cyvcf2.VCF:
    # This function is borne out of the space and time restrictions of AWS lambda
    # I have 10 mins to parse a meaningful chunk of the VCF, and 10G of space to do it
    # VCFs can easily be 500G uncompressed, and can take hours to fully parse. As a
    # result:
    # 1. We need to parse them in chunks
    # 2. We need to read the VCF from s3
    #
    # What I do is pull down the tbi, which is an index of the vcf.gz
    # That's no more than a few Mb, so pulling it down is safe, and it makes reading it
    # much faster. I then leverage that index to iterate over the VCF and split it into
    # logical chunks (see file_chunker.py)
    logger.info("Downloading tbi...")
    local_tbi = "/tmp/file.vcf.gz.tbi"
    s3.download_file(vcf_file_bucket, index_file_key, local_tbi)
    logger.info("Generating presigned URL")
    # This is how we get cyvcf2 to read the VCF from s3. They have native support
    # but it requires dependencies too large for me to package into AWS lambda
    vcf_url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": vcf_file_bucket, "Key": vcf_file_key},
        ExpiresIn=3600,
    )
    # I have run into cert problems I cannot seem to fix when I keep the signed URL as https
    vcf_url = vcf_url.replace("https://", "http://")
    logger.info("Constructing VCF")
    vcf = cyvcf2.VCF(vcf_url)
    vcf.set_index(local_tbi)
    return vcf
