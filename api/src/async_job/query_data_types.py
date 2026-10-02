from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

QueryTables = Literal["sample", "variant", "annotation"]

Pathogenicity = Literal[
    "Benign",
    "Likely_benign",
    "VUS",
    "Likely_pathogenic",
    "Pathogenic",
    "NA",
]


class NumericPredicate(BaseModel):
    val: float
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


class NumericAnnotation(BaseModel):
    type: Literal["numeric"] = "numeric"
    key: str
    predicate: NumericPredicate


Annotation = Annotated[
    StringAnnotation | NumericAnnotation,
    Field(discriminator="type"),
]


class VariantQuery(BaseModel):
    vrs_ids: list[str] = Field(default_factory=list)
    regions: list[Region] = Field(default_factory=list)
    genes: list[str] = Field(default_factory=list)
    frequency: NumericPredicate | None = Field(default=None)
    pathogenicity: list[Pathogenicity] = Field(default_factory=list)
    annotations: list[Annotation] = Field(default_factory=list)
    patient_refs: list[str] = Field(default_factory=list)
    sample_ids: list[str] = Field(default_factory=list)
    genotypes: list[str] = Field(default=[])
    cohort_id: str = Field(default="")
    offset: int = Field(default=0)
    limit: int = Field(default=20)
