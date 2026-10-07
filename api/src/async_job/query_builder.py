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
    context["query_type"] = query_type
    context["match_to_both"] = match_to_variant(query_object) and match_to_sample(
        query_object
    )
    context["match_to_variant"] = match_to_variant(query_object)
    context["match_to_sample"] = match_to_sample(query_object)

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
                    f"annotation_{i}": a.value,
                    f"annotation_{i}_key": a.key,
                }
            elif a.type == "key":
                params[f"annotation_{i}_key"] = a.key
            else:
                params = params | {
                    f"annotation_{i}": a.value,
                    f"annotation_{i}_key": a.key,
                }
    if query_object.frequency:
        params["frequency"] = query_object.frequency.value

    template = (
        f"duckdb_query_{table}.sql.jinja"
        if dialect == "duckdb"
        else f"athena_query_{table}.sql.jinja"
    )
    query = _TEMPLATE_ENVIRONMENT.get_template(template).render(**context)
    return query.strip(), params


def match_to_variant(query: query_data_types.VariantQuery) -> bool:
    return any(
        [
            bool(query.genotypes)
            or bool(query.annotations)
            or bool(query.frequency)
            or bool(query.pathogenicity)
            or bool(query.annotations)
            or bool(query.vrs_ids)
            or bool(query.regions)
            or bool(query.genes)
        ]
    )


def match_to_sample(query: query_data_types.VariantQuery) -> bool:
    return bool(query.sample_ids) or bool(query.patient_refs)


def region_to_template_vars(i: int, r: query_data_types.Region) -> dict[str, str]:
    return {
        f"region_{i}_chromosome": r.chromosome,
        f"region_{i}_start": r.start,
        f"region_{i}_end": r.end,
    }
