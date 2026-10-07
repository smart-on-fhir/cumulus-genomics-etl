import json
import os
from collections.abc import Callable
from typing import Any

import identifier_api
import request_utils
import vcf_api
from async_job import async_job_api, query_data_types
from pydantic import ValidationError

ALLOWED_COHORTS = os.environ.get("ALLOWED_COHORTS", "").split(",")
QueryHandler = Callable[[query_data_types.VariantQuery], str]

QUERY_HANDLERS: dict[str, QueryHandler] = {
    "/{cohort_id}/query/sample": async_job_api.post_sample_query,
    "/{cohort_id}/query/variant": async_job_api.post_variant_query,
    "/{cohort_id}/query/annotation": async_job_api.post_annotation_query,
    "/{cohort_id}/query/sample/count": async_job_api.post_sample_count_query,
    "/{cohort_id}/query/variant/count": async_job_api.post_variant_count_query,
    "/{cohort_id}/query/annotation/count": async_job_api.post_annotation_count_query,
}


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cohort_id = event.get("pathParameters", {}).get("cohort_id", "")
    if not cohort_id:
        return request_utils.format_response_body({"error": "No cohort :("}, 400)
    if cohort_id not in ALLOWED_COHORTS:
        return request_utils.format_response_body(
            {"error": "Cohort not permitted"}, 403
        )
    resource = event.get("resource", "")
    if resource.startswith("/{cohort_id}/query/"):
        return handle_query_request(event, cohort_id)
    if resource.startswith("/{cohort_id}/vcf/"):
        return vcf_api.lambda_handler(event, context)
    if resource.startswith("/{cohort_id}/identifier/"):
        return identifier_api.handle_identifier_query(cohort_id, resource)
    return request_utils.format_response_body(
        {"error": f"Weird route: {resource}"}, 404
    )


def handle_query_request(event: dict[str, Any], cohort_id: str) -> dict[str, Any]:
    if event.get("resource", "") == "/{cohort_id}/query/results/{execution_id}":
        return handle_result_request(event)
    handler = QUERY_HANDLERS.get(event.get("resource", ""))
    if handler is None:
        return request_utils.format_response_body(
            {"message": "Invalid request params"}, 400
        )
    try:
        body = event.get("body") or "{}"
        body = json.loads(body)
        query_params = event.get("queryStringParameters", {})
        query_params = query_params if query_params else {}
        body = query_params | body
        query = query_data_types.VariantQuery.model_validate(body)
        query.cohort_id = cohort_id
        return request_utils.format_response_body(handler(query), 200)
    except (json.JSONDecodeError, ValidationError) as error:
        return request_utils.format_response_body({"error": str(error)}, 400)
    except Exception as error:
        return request_utils.format_response_body({"error": str(error)}, 500)


def handle_result_request(
    event: dict[str, Any],
) -> dict[str, int | str | dict[str, str]]:
    body, status = async_job_api.get_query_result(
        event.get("pathParameters", {}).get("execution_id", "")
    )
    match status:
        case "NOT_FOUND":
            code = 404
        case "SUCCEEDED":
            code = 200
        case "FAILED" | "CANCELLED":
            code = 500
        case "QUEUED" | "RUNNING":
            code = 202
        case _:
            code = 500
    return request_utils.format_response_body(body, code)
