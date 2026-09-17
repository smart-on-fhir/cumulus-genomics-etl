import cyvcf2

from parse_variants import parse_variant
from shared import constants, data_types, iceberg_persist
from vrs_src import vrs


def get_nth_variant(vcf: cyvcf2.VCF, index: int) -> cyvcf2.Variant | None:
    for i, variant in enumerate(vcf):
        if i == index:
            return variant
    return None


def create_persist_fn(
    variants: data_types.ParsedVariantList,
    sample_variants: data_types.SampleVariantList,
    annotations: data_types.AnnotationList,
) -> iceberg_persist.PersistFn:
    def persist_fn(
        add_from: data_types.SchemaBackedDataObject, range_str: str, vcf_name: str
    ):
        table_to_extend: data_types.SchemaBackedDataObject
        table = add_from.table_name()

        if table == "variant":
            table_to_extend = variants
        elif table == "sample_variant":
            table_to_extend = sample_variants
        elif table == "annotation":
            table_to_extend = annotations
        else:
            return
        for i in range(len(add_from)):
            table_to_extend.add_row(
                tuple(column[i] for column in add_from.to_tuple(vcf_name, range_str))
            )

    return persist_fn


def test_gene_annotation():
    variants = data_types.ParsedVariantList()
    sample_variants = data_types.SampleVariantList()
    annotations = data_types.AnnotationList()
    vcf_name = "test_multi_sample.vcf"
    range_str = ""

    persist_fn = create_persist_fn(
        variants,
        sample_variants,
        annotations,
    )
    vcf = cyvcf2.VCF("test_data/snapper_headers.vcf.gz")

    parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
    vrs_id_fn = lambda variant, _, __: vrs.get_vrs_id(variant, "IHL_VRS")
    parse_variant.parse_variants(
        file_name="test_multi_sample.vcf",
        persist_fn=persist_fn,
        vcf=vcf,
        range_str="",
        vrs_id_fn=vrs_id_fn,
        gene_column="IHL_GENE",
        build="GRCh38",
    )

    expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
    expected_variants.chrom = ["chr1"]
    expected_variants.start = [68905]
    expected_variants.ref = ["T"]
    expected_variants.alleles = [["A"]]
    expected_variants.vrs_id = ["ga4gh:VA.ogqAbjFCXe_klNzo3uDxC84g66kuWWSy"]
    expected_variants.gene = ["OR4F5"]

    assert expected_variants.to_tuple(vcf_name, range_str) == variants.to_tuple(
        vcf_name, range_str
    )


def test_multi_sample():
    variants = data_types.ParsedVariantList()
    sample_variants = data_types.SampleVariantList()
    annotations = data_types.AnnotationList()
    persist_fn = create_persist_fn(
        variants,
        sample_variants,
        annotations,
    )
    vcf_name = "test_multi_sample.vcf"
    range_str = ""
    vcf = cyvcf2.VCF("test_data/test_multi_sample.vcf.gz")
    parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
    parse_variant.parse_variants(
        file_name="test_multi_sample.vcf",
        persist_fn=persist_fn,
        vcf=vcf,
        range_str="",
        vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
        gene_column="IHL_GENE",
        build="GRCh38",
    )
    expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
    expected_variants.chrom = ["chr1", "chr2"]
    expected_variants.start = [1000, 2000]
    expected_variants.ref = ["A", "G"]
    expected_variants.alleles = [["T", "C"], ["A"]]
    expected_variants.vrs_id = ["A", "B"]
    expected_variants.gene = [constants.UNKNOWN, constants.UNKNOWN]
    assert expected_variants.to_tuple(vcf_name, range_str) == variants.to_tuple(
        vcf_name, range_str
    )

    expected_sample_vars: data_types.SampleVariantList = data_types.SampleVariantList()
    expected_sample_vars.vrs_ids = [
        "A",
        "A",
        "B",
    ]
    expected_sample_vars.genotype = ["0/1", "1/2", "0/1"]
    expected_sample_vars.sample_ids = [
        ["SAMPLE1"],
        ["SAMPLE2"],
        ["SAMPLE2"],
    ]

    assert expected_sample_vars.to_tuple(
        vcf_name, range_str
    ) == sample_variants.to_tuple(vcf_name, range_str)
    expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
    expected_annotations.vrs_ids = ["A", "A", "B", "B"]
    expected_annotations.keys = ["AF_gnomAD", "IHL_VRS", "AF_gnomAD", "IHL_VRS"]
    expected_annotations.val_arr_strs = [[], ["A"], [], ["B"]]
    expected_annotations.val_arr_nums = [
        [0.07999999821186066, 0.029999999329447746],
        [],
        [0.18000000715255737],
        [],
    ]
    assert expected_annotations.to_tuple(vcf_name, range_str) == annotations.to_tuple(
        vcf_name, range_str
    )


def test_no_coverage_sample():
    variants = data_types.ParsedVariantList()
    sample_variants = data_types.SampleVariantList()
    annotations = data_types.AnnotationList()
    persist_fn = create_persist_fn(
        variants,
        sample_variants,
        annotations,
    )
    parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
    vcf_name = "test_no_coverage.vcf.gz"
    range_str = ""
    vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
    parse_variant.parse_variants(
        file_name=vcf_name,
        persist_fn=persist_fn,
        vcf=vcf,
        range_str=range_str,
        vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
        gene_column="IHL_GENE",
        build="GRCh38",
    )
    expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
    expected_variants.chrom = ["chr1", "chr2"]
    expected_variants.start = [1000, 2000]
    expected_variants.ref = ["A", "G"]
    expected_variants.alleles = [["T", "C"], ["A"]]
    expected_variants.vrs_id = ["A", "B"]
    expected_variants.gene = [constants.UNKNOWN, constants.UNKNOWN]
    assert expected_variants.to_tuple(vcf_name, range_str) == variants.to_tuple(
        vcf_name, range_str
    )

    expected_sample_vars: data_types.SampleVariantList = data_types.SampleVariantList()
    expected_sample_vars.vrs_ids = ["A", "B"]
    expected_sample_vars.genotype = ["-1/-1", "0/-1"]
    expected_sample_vars.sample_ids = [["SAMPLE1"], ["SAMPLE1"]]
    assert expected_sample_vars.to_tuple(
        vcf_name, range_str
    ) == sample_variants.to_tuple(vcf_name, range_str)

    expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
    expected_annotations.vrs_ids = ["A", "A", "B", "B"]
    expected_annotations.keys = ["AF_gnomAD", "IHL_VRS", "AF_gnomAD", "IHL_VRS"]
    expected_annotations.val_arr_strs = [[], ["A"], [], ["B"]]
    expected_annotations.val_arr_nums = [
        [0.07999999821186066, 0.029999999329447746],
        [],
        [0.18000000715255737],
        [],
    ]
    assert expected_annotations.to_tuple(vcf_name, range_str) == annotations.to_tuple(
        vcf_name, range_str
    )


def test_no_sample():
    variants = data_types.ParsedVariantList()
    sample_variants = data_types.SampleVariantList()
    annotations = data_types.AnnotationList()
    persist_fn = create_persist_fn(
        variants,
        sample_variants,
        annotations,
    )
    vcf_name = "test_no_sample.vcf.gz"
    range_str = ""
    vcf = cyvcf2.VCF(f"test_data/{vcf_name}")
    parse_variant.SEQ_REPO_DIR = "test_data/seqrepo_test_db"
    parse_variant.parse_variants(
        file_name=vcf_name,
        persist_fn=persist_fn,
        vcf=vcf,
        range_str=range_str,
        vrs_id_fn=lambda v, _, __: vrs.get_vrs_id(v, "IHL_VRS"),
        gene_column="IHL_GENE",
        build="GRCh38",
    )
    expected_variants: data_types.ParsedVariantList = data_types.ParsedVariantList()
    expected_variants.chrom = ["chr1", "chr1", "chr1"]
    expected_variants.start = [1000, 2000, 4000]
    expected_variants.ref = ["A", "G", "C"]
    expected_variants.alleles = [["T"], ["A"], ["T"]]
    expected_variants.vrs_id = ["A", "B", "D"]
    expected_variants.gene = [
        constants.UNKNOWN,
        constants.UNKNOWN,
        constants.UNKNOWN,
    ]
    assert expected_variants.to_tuple(vcf_name, range_str) == variants.to_tuple(
        vcf_name, range_str
    )

    expected_sample_vars: data_types.SampleVariantList = data_types.SampleVariantList()
    expected_sample_vars.vrs_ids = ["A", "B", "D"]
    expected_sample_vars.allele_1 = [0, 1, 0]
    expected_sample_vars.genotype = ["0/1", "1/1", "-1/-1"]
    expected_sample_vars.sample_ids = [
        ["test_no_sample.vcf.gz"],
        ["test_no_sample.vcf.gz"],
        ["test_no_sample.vcf.gz"],
    ]
    assert expected_sample_vars.to_tuple(
        vcf_name, range_str
    ) == sample_variants.to_tuple(vcf_name, range_str)

    expected_annotations: data_types.AnnotationList = data_types.AnnotationList()
    expected_annotations.vrs_ids = ["A", "A", "A", "B", "B", "B", "D", "D", "D"]
    expected_annotations.keys = [
        "GT",
        "DP",
        "IHL_VRS",
        "GT",
        "DP",
        "IHL_VRS",
        "GT",
        "DP",
        "IHL_VRS",
    ]
    expected_annotations.val_arr_strs = [
        [
            "0/1",
        ],
        [],
        [
            "A",
        ],
        [
            "1/1",
        ],
        [],
        [
            "B",
        ],
        [
            # This is gross, but we normalize the genotype no call syntax for the sake of
            # indexing variant calls, but I try hard not to assert an opinion on the actual annotation
            # As a result, because this no call is represented in a way outside our standard -1/-1
            # the persisted GT annotation differs from the persisted sample_variant.genotype
            "./.",
        ],
        [],
        [
            "D",
        ],
    ]
    expected_annotations.val_arr_nums = [[], [30.0], [], [], [25.0], [], [], [40.0], []]
    assert expected_annotations.to_tuple(vcf_name, range_str) == annotations.to_tuple(
        vcf_name, range_str
    )
