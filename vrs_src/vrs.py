import logging
import urllib.parse
from collections import abc

import cyvcf2
from biocommons.seqrepo import SeqRepo
from ga4gh import core
from ga4gh.vrs import models

from shared import constants

VrsCalcFn = abc.Callable[[cyvcf2.Variant, str, str | SeqRepo], str]
VrsFetchFn = abc.Callable[[cyvcf2.Variant, str], str]

logger = logging.getLogger()
logger.setLevel("INFO")


def get_vrs_id(variant: cyvcf2.Variant, key: str) -> str:
    vrs_id = variant.INFO.get(key)
    if vrs_id is None:
        logger.warning(f"VRS ID not found for variant {variant.CHROM}:{variant.POS}")
        return "NOT FOUND"
    return urllib.parse.unquote(vrs_id)


def pick_vrs_id_function(vcf: cyvcf2.VCF, vrs_id_column: str) -> VrsCalcFn:
    # We support calculating VRS ID on the fly, but if the annotation is
    # already present in the VCF, it's far faster to just pull that
    if (
        not vrs_id_column
        or vrs_id_column == constants.UNKNOWN
        or vrs_id_column not in vcf
    ):
        logger.warning(f"VRS ID column {vrs_id_column} not found in VCF INFO headers")
        return calculate_vrs_id
    else:
        return lambda variant, _, __: get_vrs_id(variant, vrs_id_column)


def calculate_vrs_id(
    variant: cyvcf2.Variant, build: str, seqrepo: str | SeqRepo
) -> str:
    chrom: str = variant.CHROM.lower().replace("chr", "")
    start: int = variant.POS
    ref: str = variant.REF
    alt: str = variant.ALT[0]
    if len(variant.ALT) > 1:
        logger.warning(
            f"Variant {chrom}:{start}:{ref}>{alt} has multiple alternate alleles, THIS VRS ID WILL NOT REFLECT THAT"
        )
    return calculate_vrs_id_from_raw(chrom, start, ref, alt, build, seqrepo)


def calculate_vrs_id_from_raw(
    chrom: str, start: int, ref: str, alt: str, build: str, seqrepo: SeqRepo | str
) -> str:
    if isinstance(seqrepo, str):
        seqrepo = SeqRepo(seqrepo, writeable=False)
    aliases = [f"{build}:{chrom.replace('chr', '')}", f"{build}:{build}_{chrom}"]
    sequences = [pull_sequence_id(a, seqrepo) for a in aliases]
    sequence_id = next((s for s in sequences if s != "Unknown"), "Unknown")
    if sequence_id == "Unknown":
        return sequence_id

    refget_accession = (
        sequence_id.split(":", 1)[1]
        if sequence_id.startswith("ga4gh:")
        else sequence_id
    )
    sequence_reference = models.SequenceReference(
        refgetAccession=refget_accession,
        residueAlphabet=models.ResidueAlphabet("na"),
    )
    start_index = start - 1
    end_index = start_index + len(ref)
    location = models.SequenceLocation(
        sequenceReference=sequence_reference,
        start=start_index,
        end=end_index,
    )
    state = models.LiteralSequenceExpression(sequence=alt)
    allele = models.Allele(location=location, state=state)

    return core.ga4gh_identify(allele) or "Unknown"


def pull_sequence_id(alias: str, seqrepo: SeqRepo) -> str:
    try:
        translations = seqrepo.translate_identifier(alias)
    except KeyError:
        return "Unknown"
    for candidate in translations:
        if candidate.startswith("ga4gh:SQ."):
            return candidate
    return "Unknown"
