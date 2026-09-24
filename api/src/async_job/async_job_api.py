import athena_query
from async_job import query_builder, query_data_types


def post_sample_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(query, table="sample")
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def post_variant_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(query, table="variant")
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def post_annotation_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(query, table="annotation")
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def post_sample_count_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(query, query_type="count", table="sample")
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def post_variant_count_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(query, query_type="count", table="variant")
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def post_annotation_count_query(query: query_data_types.VariantQuery) -> str:
    sql, params = query_builder.build_query(
        query, query_type="count", table="annotation"
    )
    return athena_query.post_athena_query(query.cohort_id, sql, params)


def get_query_result(execution_id: str) -> tuple[str, str]:
    return athena_query.retrieve_athena_results(execution_id)
