import dataclasses
import logging
from collections import abc
from typing import Any

import athena_query
import request_utils

logger = logging.getLogger()
logger.setLevel("INFO")


@dataclasses.dataclass
class Region:
    chromosome: str
    start: int
    end: int


@dataclasses.dataclass
class VariantFilter:
    vrs_id: list[str]
    regions: list[Region]
    genes: list[str]
    frequency: list[str]
    pathogenicity: list[str]
    annotations: dict[str, str]
    MRNs: list[str]
    sample_ids: list[str]


@dataclasses.dataclass
class RequestParams:
    vcf_id: str | None
    annotation_key: str | None
    vrs_id: str | None
    sample_id: str | None
    annotations: list[str]
    variant_filter: VariantFilter | None
    offset: int
    limit: int
    cohort_id: str


def query_sample_variant(request_params: RequestParams) -> str:
    query = """
        SELECT
            v.vrs_id,
            v.chrom,
            v.start,
            v.ref,
            v.alleles AS alt,
            sv.genotype,
            :sample_id AS sample_id
        FROM genomics__variant v
        JOIN genomics__sample_variant sv
            ON v.vrs_id = sv.vrs_id
        INNER JOIN genomics__sample
            ON contains(sv.sample_ids, CAST(genomics__sample.identifier[2].value AS integer))
        WHERE v.vrs_id = :vrs_id AND
            genomics__sample.identifier[1].value = :sample_id
        ORDER BY v.vrs_id
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id,
        query,
        {"vrs_id": request_params.vrs_id, "sample_id": request_params.sample_id},
    )


def query_sample(request_params: RequestParams) -> str:
    query = """
        SELECT
            status,
            receivedtime,
            note,
            subject,
            identifier
        FROM genomics__sample s
        WHERE s.identifier[1].value = :sample_id
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id, query, {"sample_id": request_params.sample_id}
    )


def query_variant(request_params: RequestParams) -> str:
    query = """
        SELECT
            v.vrs_id,
            v.chrom,
            v.start,
            v.ref,
            v.alleles AS alt
        FROM genomics__variant v
        WHERE v.vrs_id = :vrs_id
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id, query, {"vrs_id": request_params.vrs_id}
    )


def query_vcf(request_params: RequestParams) -> str:
    logger.info(f"Running query for vcf {request_params.vcf_id}")
    query = """
        SELECT
            vcf.file_name,
            vcf.build,
            vcf.date_parsed,
            vcf.build,
            vcf.sample_ids
        FROM genomics__vcf vcf
        WHERE vcf.file_name = :vcf_id
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id, query, {"vcf_id": request_params.vcf_id}
    )


def query_annotation_info(request_params: RequestParams) -> str:
    query = """
        SELECT
            a.key,
            a.number,
            a.number_long,
            a.val_type,
            a.description
        FROM genomics__annotation_info a
        WHERE a.key = :annotation_key
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id,
        query,
        {"annotation_key": request_params.annotation_key},
    )


def query_annotation(request_params: RequestParams) -> str:
    query = """
        SELECT
            a.vrs_id,
            a.key,
            a.val_arr_str,
            a.val_arr_num
        FROM genomics__annotation a
        WHERE a.vrs_id = :vrs_id AND a.key = :annotation_key
    """
    return athena_query.execute_athena_query(
        request_params.cohort_id,
        query,
        {
            "vrs_id": request_params.vrs_id,
            "annotation_key": request_params.annotation_key,
        },
    )


QueryFn = abc.Callable[[RequestParams], str]


def parse_params(event: dict[str, Any]) -> tuple[RequestParams, QueryFn | None]:
    multi_params = event.get("multiValueQueryStringParameters") or {}
    path_params = event.get("pathParameters") or {}
    offset = int(path_params.get("offset", "0"))
    limit = int(path_params.get("limit", "10"))
    vrs_id = path_params.get("vrs_id", None)
    annotation_key = path_params.get("annotation_key", None)
    vcf_id = path_params.get("vcf_id", None)
    sample_id = path_params.get("sample_id", None)
    annotations = multi_params.get("annotations") or []
    cohort_id = path_params["cohort_id"]
    variant_filter = VariantFilter([], [], [], [], [], {}, [], [])
    params = RequestParams(
        vcf_id,
        annotation_key,
        vrs_id,
        sample_id,
        annotations,
        variant_filter,
        offset,
        limit,
        cohort_id,
    )
    match event.get("resource"):
        case "/{cohort_id}/vcf/sample/{sample_id}":
            return params, query_sample
        case "/{cohort_id}/vcf/vcf/{vcf_id}":
            return params, query_vcf
        case "/{cohort_id}/vcf/variant/{vrs_id}/{sample_id}":
            return params, query_sample_variant
        case "/{cohort_id}/vcf/variant/{vrs_id}":
            return params, query_variant
        case "/{cohort_id}/vcf/annotation/{annotation_key}":
            return params, query_annotation_info
        case "/{cohort_id}/vcf/annotation/{annotation_key}/{vrs_id}":
            return params, query_annotation
        case _:
            return params, None


def run_request(event: dict[str, Any]) -> tuple[str, int]:
    request_params, query_fn = parse_params(event)
    if query_fn is None:
        return '{"message": "Invalid request params"}', 400
    return query_fn(request_params), 200


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    try:
        if event.get("httpMethod") == "OPTIONS":
            return request_utils.format_response_body("", 200)
        result, code = run_request(event)
        return request_utils.format_response_body(result, code)
    except Exception as e:
        logger.exception("Error handling request")
        return request_utils.format_response_body({"error": str(e)}, 500)
