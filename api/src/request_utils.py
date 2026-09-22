import json

CORS_HEADERS = {
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, GET",
}


def format_response_body(body: str | dict, code: int = 200) -> dict:
    body = json.dumps(body) if isinstance(body, dict) else body
    return {
        "statusCode": code,
        "body": body,
        "headers": CORS_HEADERS,
    }
