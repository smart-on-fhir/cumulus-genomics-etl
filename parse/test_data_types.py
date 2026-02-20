from unittest import TestCase

from data_types import (
    Batch,
    add_sv_to_batch,
    ParsedVariant,
    add_pv_to_batch,
    add_ann_to_batch,
    AnnotationList,
    SampleVariantList,
)


class AddFunctions(TestCase):
    def test_add_sv_to_batch(self):
        subject: Batch = (
            (["chr1"], [1], ["ref"], [["alt"]], ["locus_0"]),
            (["locus_0"], [0], [0], ["sample"]),
            (["locus_0"], ["key"], ["val_str"], [None], [[]], [[]]),
        )
        to_add: SampleVariantList = (["locus"], [1], [0], ["sample"])
        add_sv_to_batch(subject, to_add)

        expected: Batch = (
            (["chr1"], [1], ["ref"], [["alt"]], ["locus_0"]),
            (["locus_0", "locus"], [0, 1], [0, 0], ["sample", "sample"]),
            (["locus_0"], ["key"], ["val_str"], [None], [[]], [[]]),
        )
        self.assertEqual(expected, subject)

    def test_add_pv_to_batch(self):
        subject: Batch = (
            (["chr1"], [1], ["ref"], [["alt"]], ["locus_0"]),
            (["locus_0"], [0], [0], ["sample"]),
            (["locus_0"], ["key"], ["val_str"], [None], [[]], [[]]),
        )
        to_add: ParsedVariant = ("chr2", 2, "ref", ["alt"], "locus_1")
        add_pv_to_batch(subject, to_add)

        expected: Batch = (
            (
                ["chr1", "chr2"],
                [1, 2],
                ["ref", "ref"],
                [["alt"], ["alt"]],
                ["locus_0", "locus_1"],
            ),
            (["locus_0"], [0], [0], ["sample"]),
            (["locus_0"], ["key"], ["val_str"], [None], [[]], [[]]),
        )
        self.assertEqual(expected, subject)

    def test_add_ann_to_batch(self):
        subject: Batch = (
            (["chr1"], [1], ["ref"], [["alt"]], ["locus_0"]),
            (["locus_0"], [0], [0], ["sample"]),
            (["locus_0"], ["key"], ["val_str"], [None], [[]], [[]]),
        )
        to_add: AnnotationList = (["locus_0"], ["key_1"], [None], [0.1], [[]], [[]])
        add_ann_to_batch(subject, to_add)

        expected: Batch = (
            (["chr1"], [1], ["ref"], [["alt"]], ["locus_0"]),
            (["locus_0"], [0], [0], ["sample"]),
            (
                ["locus_0", "locus_0"],
                ["key", "key_1"],
                ["val_str", None],
                [None, 0.1],
                [[], []],
                [[], []],
            ),
        )
        self.assertEqual(expected, subject)
