import logging

import athena_query
import request_utils as rq

logger = logging.getLogger()
logger.setLevel("INFO")


def get_sample_ids(cohort_id: str) -> str:
    query = """
        SELECT identifier[1].value AS sample_id
        FROM genomics__sample
    """
    return athena_query.execute_athena_query(cohort_id, query)


def get_vcf_ids(cohort_id: str) -> str:
    query = """
        SELECT file_name AS vcf_id
        FROM genomics__vcf
    """
    return athena_query.execute_athena_query(cohort_id, query)


def get_annotation_ids(cohort_id: str) -> str:
    query = """
        SELECT key AS key
        FROM genomics__annotation_info
    """
    return athena_query.execute_athena_query(cohort_id, query)


def handle_identifier_query(cohort_id: str, route: str):
    match route:
        case "/{cohort_id}/identifier/annotation":
            return rq.format_response_body(get_annotation_ids(cohort_id), 200)
        case "/{cohort_id}/identifier/vcf":
            return rq.format_response_body(get_vcf_ids(cohort_id), 200)
        case "/{cohort_id}/identifier/sample":
            return rq.format_response_body(get_sample_ids(cohort_id), 200)
        case _:
            body = {"error": f"identifier route {route} not found"}
            return rq.format_response_body(body, 404)
