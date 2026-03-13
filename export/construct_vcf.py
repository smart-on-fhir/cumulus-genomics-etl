from collections import defaultdict

import pyarrow.parquet as pq


def create_vcf_headers():
    info_lines = []
    table = pq.read_table("data/headers/")
    for row in table.to_pylist():
        line = f'##INFO=<ID={row["key"]},Number={row["number"]},Type={row["val_type"]},Description="{row["description"].replace('"', "")}">'
        info_lines.append(line)

    # 2. Parse Sample IDs
    table = pq.read_table("data/samples/")
    sample_ids = [
        line["sample_id"].strip().replace('"', "")
        for line in table.to_pylist()
        if line["sample_id"].strip()
    ]

    # 3. Construct the full header string
    header = "##fileformat=VCFv4.2\n"
    header += '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">\n'
    header += "\n".join(info_lines) + "\n"
    header += "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t" + "\t".join(
        sample_ids
    )
    return header, sample_ids


def parse_variant_data():
    v_data = defaultdict(dict)
    table = pq.read_table("data/variants/")
    for row in table.to_pylist():
        # Convert 0, 1, 2 to VCF format strings
        gt = f"{row['allele_1']}/{row['allele_2']}"
        v_data[row["locus"]][row["sample_id"]] = gt
    return v_data


def parse_annotation_data():
    table = pq.read_table("data/annotations/")
    annotation_data = {}
    for row in table.to_pylist():
        # Assuming keys and valuez are JSON-encoded strings like '["key1", "key2"]'
        keys = row["keys"][1:-1].split(", ")
        vals = [val[1:-1].split(", ") for val in row["valuez"][1:-1].split(", ")]

        info_pairs = []
        for k, v in zip(keys, vals):
            # If value is a list (array of arrays), join with commas
            val_str = ",".join(map(str, v)) if isinstance(v, list) else str(v)
            info_pairs.append(f"{k}={val_str}")

        annotation_data[row["locus"]] = ";".join(info_pairs)
    return annotation_data


def write_vcf(header_str, variant_data, samples, annotation_data):
    vcf_path = "data/output.vcf"
    with open(vcf_path, "a") as f:
        f.write(header_str)
        for locus in sorted(variant_data.keys()):
            chrom, pos, ref, alt = locus.split("-")

            # Construct genotype list for all samples in header order
            genotypes = []
            for s_id in samples:
                # Use existing call or default to missing ./.
                genotypes.append(variant_data[locus].get(s_id, "./."))

            # Get annotation string or empty
            info_str = annotation_data.get(locus, ".")

            # Build the VCF record line
            # FORMAT is GT, then the sample columns
            vcf_line = (
                f"{chrom}\t{pos}\t.\t{ref}\t{alt}\t.\tPASS\t{info_str}\tGT\t"
                + "\t".join(genotypes)
                + "\n"
            )
            f.write(vcf_line)
    return vcf_path
