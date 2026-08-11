import os
import unittest

import cyvcf2

from dispatch import file_chunker


class Chunker(unittest.TestCase):
    def test_create_file_name(self):
        vcf = cyvcf2.VCF("test_data/test_integration.vcf")
        vcf_size_bytes: float = 25_000_000_000
        actual_ranges = file_chunker.create_chunk_ranges(
            vcf_size_bytes, vcf, 1_000_000_000
        )
        # I'm verifying the following here:
        # 1. Each chr in the VCF is present in the ranges
        # 2. The ranges don't overlap
        # 3. The ranges make sense for a 25G VCF being split into 1G chunks
        expected_ranges = [
            "chr1:1-82985474",
            "chr1:82985475-165970948",
            "chr1:165970949-248956422",
            "chr2:1-121096765",
            "chr2:121096766-242193530",
        ]
        self.assertEqual(expected_ranges, actual_ranges)

    def test_indexed_ranges(self):
        vcf = cyvcf2.VCF("test_data/test_ranges.vcf.gz")
        vcf.set_index("test_data/test_ranges.vcf.gz.tbi")
        size_bytes = os.path.getsize("test_data/test_ranges.vcf.gz")
        actual_ranges = file_chunker.create_chunk_ranges(size_bytes, vcf, 1_000_000_000)
        # one range per chromosome
        # chrUn_KN707625v1_decoy chromosome is included
        # tbi works as expected
        expected_ranges = [
            "chr1:1-248956422",
            "chr2:1-242193529",
            "chr3:1-198295559",
            "chr4:1-190214555",
            "chr5:1-181538259",
            "chr6:1-170805979",
            "chr7:1-159345973",
            "chr8:1-145138636",
            "chr9:1-138394717",
            "chr10:1-133797422",
            "chr11:1-135086622",
            "chr12:1-133275309",
            "chr13:1-114364328",
            "chr14:1-107043718",
            "chr15:1-101991189",
            "chr16:1-90338345",
            "chr17:1-83257441",
            "chr18:1-80373285",
            "chr19:1-58617616",
            "chr20:1-64444167",
            "chr21:1-46709983",
            "chr22:1-50818468",
            "chrX:1-156040895",
            "chrY:1-57227415",
            "chrM",
            "chrUn_KN707625v1_decoy",
        ]
        self.assertEqual(expected_ranges, actual_ranges)
