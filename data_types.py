from datetime import datetime
import logging

logger = logging.getLogger()
logger.setLevel("INFO")


class AthenaTableRow:
    def dict(self):
        return self.__dict__

    # defining this so that test failures have meaningful diffs
    def __repr__(self):
        return str(self.dict())

    def table_name(self) -> str:
        pass


class Sample(AthenaTableRow):
    def __init__(self, identifier: str, received_time: datetime, build: str):
        self.identifier = identifier
        self.received_time = received_time
        self.build = build
    def __eq__(self, other):
        return (self.identifier == other.identifier
                and self.build == other.build)
    def table_name(self) -> str:
        return "sample"


class ParsedVariant(AthenaTableRow):
    def __init__(self, chrom: str, start: int, ref: str, alleles: list[str], locus: str):
        self.chrom = chrom
        self.start = start
        self.ref = ref
        self.alleles = alleles
        self.locus = locus
    def __eq__(self, other):
        return (
            self.chrom == other.chrom and
            self.start == other.start and
            self.ref == other.ref and
            self.alleles == other.alleles and
            self.locus == other.locus)
    def table_name(self) -> str:
        return "variant"

class SampleVariant(AthenaTableRow):
    def __init__(self, locus: str, allele_1: int, allele_2: int, sample_id: str):
        self.locus = locus
        self.allele_1 = allele_1
        self.allele_2 = allele_2
        self.sample_id = sample_id
    def __eq__(self, other):
        return (
            self.locus == other.locus and
            self.allele_1 == other.allele_1 and
            self.allele_2 == other.allele_2 and
            self.sample_id == other.sample_id)
    def table_name(self) -> str:
        return "sample_variant"

class Annotation(AthenaTableRow):
    def __init__(self, locus: str, key: str, value, val_type: str, number: str):
        self.locus = locus
        self.key = key
        self.number = number
        self.val_str: str | None = None
        self.val_num: float | None = None
        self.val_arr_str: list[str] | None = []
        self.val_arr_num: list[float] | None = []
        unknown_type = val_type is None or number is None
        numeric = val_type == 'Integer' or val_type == 'Float' or val_type == 'Flag'
        if unknown_type:
            self.val_str = value
        elif number == '1' or number == '0': #single value
            self.val_str = None if numeric else value
            self.val_num = self._safe_cast_float(value) if numeric else None
        else: # array
            # if the row has a single allele, there may be a single value that still belongs to
            # an annotation with an array type. In this case, we want the value to be a single element
            # array so that it places nicely with other values
            value = value if (hasattr(value, '__iter__') and not type(value) == str) else [value]
            self.val_arr_str = [] if numeric else value
            self.val_arr_num = [x for v in value if (x := self._safe_cast_float(v)) is not None] if number else []
    def __eq__(self, other):
        return (
            self.locus == other.locus and
            self.key == other.key and
            self.val_str == other.val_str and
            self.val_num == other.val_num and
            self.val_arr_str == other.val_arr_str and
            self.val_arr_num == other.val_arr_num
        )
    def table_name(self) -> str:
        return "annotation"

    def _safe_cast_float(self, val) -> float | None:
        # The VCF standard doesn't stop people from labeling an annotation as an int, and then
        # supplying a string instead. We drop these values
        try:
            return float(val)
        except:
            logging.warning(f'Failed to parse {val} to float.')
            return None

class AnnotationInfo(AthenaTableRow):
    def __init__(self, key: str, number: str, val_type: str, description: str):
        self.key = key
        self.number = number
        self.number_long = self._explain_number(number, key)
        self.val_type = val_type
        self.description = description

    def __eq__(self, other):
        return (
            self.key == other.key and
            self.number == other.number and
            self.number_long == other.number_long and
            self.val_type == other.val_type and
            self.description == other.description
        )
    def table_name(self) -> str:
        return "annotation_info"

    def _explain_number(self, number: str, key: str) -> str:
        if number == '0':
            return 'Flag'
        if number == '1':
            return 'Single value'
        if number == 'A':
            return 'Value per alternate allele'
        if number == 'R':
            return 'Value per allele, including reference'
        if number == 'G':
            return 'Value per genotype (0/0, 0/1, 1/1 ...)'
        if number == '.':
            return 'Variable number of values'
        logger.warning(f'Unable to parse number for INFO ID {key}')
        return 'Unknown'