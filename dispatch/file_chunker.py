import logging
import math
import re

from cyvcf2 import VCF

logger = logging.getLogger()
logger.setLevel("INFO")


def create_chunk_ranges(
    vcf_size_bytes: float, vcf: VCF, chunk_size_bytes: float = 1_000_000_000
) -> list[str]:
    bytes_per_base_pair = vcf_size_bytes / TOTAL_BASE_PAIRS
    coordinates = []
    for chrom in vcf.seqnames:
        match = chromosome_regex.match(chrom)
        if match:
            index_name = match[1]
        else:
            # There are some weird seqnames that aren't chromosomes. Ex: `chrUn_KN707625v1_decoy`
            # They are small, and should just be processed as a single unit
            coordinates.append(chrom)
            continue
        chromosome_length_bp = GRCh38_CHROM_LENGTHS.get(index_name, 248956422)
        chromosome_bytes = bytes_per_base_pair * chromosome_length_bp
        chunks = math.ceil(chromosome_bytes / chunk_size_bytes)
        chunk_length_bp = math.ceil(chromosome_length_bp / chunks)
        for i in range(0, chunks):
            start = 1 + i * chunk_length_bp  # vcfs are 1 indexed
            end = (i + 1) * chunk_length_bp  # both start and end are inclusive
            coordinates.append(f"{chrom}:{start}-{end}")
    return coordinates


chromosome_regex = re.compile(r"^(?:chr0*)?(\d+|X|Y)$")

TOTAL_BASE_PAIRS: float = 3088286401

GRCh38_CHROM_LENGTHS = {
    "1": 248956422,
    "2": 242193529,
    "3": 198295559,
    "4": 190214555,
    "5": 181538259,
    "6": 170805979,
    "7": 159345973,
    "8": 145138636,
    "9": 138394717,
    "10": 133797422,
    "11": 135086622,
    "12": 133275309,
    "13": 114364328,
    "14": 107043718,
    "15": 101991189,
    "16": 90338345,
    "17": 83257441,
    "18": 80373285,
    "19": 58617616,
    "20": 64444167,
    "21": 46709983,
    "22": 50818468,
    "X": 156040895,
    "Y": 57227415,
    "MT": 16569,
}
