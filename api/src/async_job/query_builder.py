from pathlib import Path

from async_job import query_data_types
from jinja2 import Environment, FileSystemLoader, StrictUndefined

_TEMPLATE_ENVIRONMENT = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates"),
    trim_blocks=True,
    lstrip_blocks=True,
    undefined=StrictUndefined,
)


def build_query(
    query_object: query_data_types.VariantQuery,
    table: query_data_types.QueryTables,
    query_type: str = "objects",
    dialect: str = "trino",
) -> tuple[str, dict[str, str]]:
    context = query_object.model_dump()
    context["dialect"] = dialect
    context["table"] = table
    context["query_type"] = query_type

    params = query_object.model_dump(exclude_defaults=True)
    if query_type == "count":
        params.pop("offset", None)
        params.pop("limit", None)
    else:
        params["offset"] = query_object.offset
        params["limit"] = query_object.limit
    if query_object.regions:
        del params["regions"]
        for i, r in enumerate(query_object.regions):
            params = params | region_to_template_vars(i, r)
    if query_object.annotations:
        del params["annotations"]
        for i, a in enumerate(query_object.annotations):
            if a.type == "numeric":
                params = params | {
                    f"annotation_{i}": a.predicate.val,
                    f"annotation_{i}_key": a.key,
                }
            else:
                params = params | {
                    f"annotation_{i}": a.value,
                    f"annotation_{i}_key": a.key,
                }
    if query_object.frequency:
        params["frequency"] = query_object.frequency.val

    template = (
        "duckdb_query.sql.jinja" if dialect == "duckdb" else "athena_query.sql.jinja"
    )
    query = _TEMPLATE_ENVIRONMENT.get_template(template).render(**context)
    return query.strip(), params


def region_to_template_vars(i: int, r: query_data_types.Region) -> dict[str, str]:
    return {
        f"region_{i}_chromosome": r.chromosome,
        f"region_{i}_start": r.start,
        f"region_{i}_end": r.end,
    }
