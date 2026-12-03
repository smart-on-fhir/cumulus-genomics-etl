import logging

import cyvcf2
from biocommons.seqrepo import SeqRepo
from ga4gh import core
from ga4gh.vrs import models

logger = logging.getLogger()
logger.setLevel("INFO")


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
