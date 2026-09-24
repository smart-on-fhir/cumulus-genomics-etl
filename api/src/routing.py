import json
from collections.abc import Callable
from typing import Any

import basic_api
import request_utils
from async_job import async_job_api, query_data_types
from pydantic import ValidationError

QueryHandler = Callable[[query_data_types.VariantQuery], str]

QUERY_HANDLERS: dict[str, QueryHandler] = {
    "/query/sample": async_job_api.post_sample_query,
    "/query/variant": async_job_api.post_variant_query,
    "/query/annotation": async_job_api.post_annotation_query,
    "/query/sample/count": async_job_api.post_sample_count_query,
    "/query/variant/count": async_job_api.post_variant_count_query,
    "/query/annotation/count": async_job_api.post_annotation_count_query,
}


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    if event.get("resource", "").startswith("/query/"):
        return handle_query_request(event)
    return basic_api.lambda_handler(event, context)


def handle_query_request(event: dict[str, Any]) -> dict[str, Any]:
    if event.get("resource", "") == "/query/results/{execution_id}":
        return handle_result_request(event)
    handler = QUERY_HANDLERS.get(event.get("resource", ""))
    if handler is None:
        return request_utils.format_response_body(
            {"message": "Invalid request params"}, 400
        )
    try:
        body = event.get("body") or "{}"
        query = query_data_types.VariantQuery.model_validate_json(body)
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
