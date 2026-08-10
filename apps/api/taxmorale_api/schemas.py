"""Request/response models for the public API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .bundle import bundle

# Bands are a presentation aid so the UI does not hardcode thresholds. They are
# a convention, not a calibrated risk classification — the model's probabilities
# are uncalibrated, which the model card states plainly.
RISK_BANDS: list[tuple[float, str]] = [
    (0.50, "high"),
    (0.30, "elevated"),
    (0.15, "moderate"),
    (0.00, "low"),
]


def band_for(p_low: float) -> str:
    for threshold, label in RISK_BANDS:
        if p_low >= threshold:
            return label
    return "low"


class PredictRequest(BaseModel):
    """
    Encoded survey responses, keyed by variable name (e.g. {"q33": 4}).

    Values must already be encoded as the pipeline encodes them — see
    GET /api/v1/features for each feature's accepted values. Any feature left
    out falls back to the training-set median.
    """

    responses: dict[str, float | None] = Field(
        default_factory=dict,
        examples=[{"q33": 4, "q42a": 1, "q27": 2, "region": 4, "gender": 1}],
    )

    @field_validator("responses")
    @classmethod
    def known_features_only(cls, v: dict[str, float | None]):
        unknown = sorted(set(v) - set(bundle.feature_names))
        if unknown:
            raise ValueError(
                f"Unknown feature(s): {', '.join(unknown)}. "
                f"See GET /api/v1/features for the {len(bundle.feature_names)} "
                f"accepted names."
            )
        return v


class Contribution(BaseModel):
    feature: str
    label: str
    importance: float
    supplied: bool


class PredictResponse(BaseModel):
    low_morale_probability: float
    high_morale_probability: float
    predicted_class: int
    predicted_label: Literal["low morale", "high morale"]
    risk_band: Literal["low", "moderate", "elevated", "high"]
    features_supplied: int
    features_defaulted: int
    top_contributors: list[Contribution]
    model_version: str
    disclaimer: str


class Choice(BaseModel):
    """One selectable answer, already in the encoding /predict expects."""
    value: float
    label: str


class FeatureSpec(BaseModel):
    feature: str
    label: str
    question: str
    options: dict[int, str]
    # `options` are the raw codebook codes; `choices` are what to submit. They
    # differ wherever the pipeline re-encodes — raw 2 ("No") becomes 0, and the
    # confidence scale is reversed — so a form must build itself from `choices`.
    choices: list[Choice]
    median: float
    importance: float
    importance_rank: int


class SummaryGroup(BaseModel):
    value: float | None
    label: str
    morale_rate: float
    n: int
    ci_low: float
    ci_high: float
