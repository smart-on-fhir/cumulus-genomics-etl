from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

QueryTables = Literal["sample", "variant", "annotation"]


class NumericPredicate(BaseModel):
    value: float
    operator: Literal[">", "<", "=", "<=", ">="]


class Region(BaseModel):
    chromosome: str
    start: int
    end: int

    @model_validator(mode="after")
    def _start_before_end(self) -> "Region":
        if self.start > self.end:
            raise ValueError("start must be <= end")
        return self


class StringAnnotation(BaseModel):
    type: Literal["string"] = "string"
    key: str
    value: list[str]


class NumericAnnotation(NumericPredicate):
    type: Literal["numeric"] = "numeric"
    key: str


class KeyAnnotation(BaseModel):
    type: Literal["key"] = "key"
    key: str


Annotation = Annotated[
    StringAnnotation | NumericAnnotation | KeyAnnotation,
    Field(discriminator="type"),
]


class VariantQuery(BaseModel):
    vrs_ids: list[str] = Field(default_factory=list)
    regions: list[Region] = Field(default_factory=list)
    genes: list[str] = Field(default_factory=list)
    frequency: NumericPredicate | None = Field(default=None)
    pathogenicity: list[str] = Field(default_factory=list)
    annotations: list[Annotation] = Field(default_factory=list)
    patient_refs: list[str] = Field(default_factory=list)
    sample_ids: list[str] = Field(default_factory=list)
    genotypes: list[str] = Field(default=[])
    cohort_id: str = Field(default="")
    offset: int = Field(default=0)
    limit: int = Field(default=20)
