"""
Loads the versioned model bundle produced by pgd-project's export_artifacts.py.

Everything is read once at import and held in memory: the bundle is ~1.4 MB and
immutable for the life of the process, so there is no reason to touch disk per
request.

The bundle is the single source of truth. Nothing in this service recomputes a
metric, relabels a variable, or re-derives a feature — if a number is wrong, it
is fixed upstream and a new bundle version is vendored in.
"""

from __future__ import annotations

import json
import os
from functools import cached_property
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

DEFAULT_MODEL_ROOT = Path(__file__).resolve().parents[3] / "model"
MODEL_ROOT = Path(os.environ.get("TAXMORALE_MODEL_ROOT", DEFAULT_MODEL_ROOT))
BUNDLE_VERSION = os.environ.get("TAXMORALE_BUNDLE_VERSION", "v1")


class Bundle:
    def __init__(self, root: Path, version: str):
        self.version = version
        self.root = root / version
        if not self.root.is_dir():
            raise FileNotFoundError(
                f"No model bundle at {self.root}. Vendor a bundle built by "
                f"pgd-project's export_artifacts.py into model/{version}/."
            )

        self.manifest = json.loads((self.root / "manifest.json").read_text())
        self.params = json.loads(
            (self.root / "model" / "preprocess_params.json").read_text())
        self.codebook = json.loads(
            (self.root / "data" / "codebook.json").read_text())

        self.model = joblib.load(self.root / "model" / "model.joblib")

        self.feature_names: list[str] = self.params["feature_names"]
        self.medians = np.asarray(self.params["medians"], dtype=float)
        self.x_mean = np.asarray(self.params["X_mean"], dtype=float)
        self.x_std = np.asarray(self.params["X_std"], dtype=float)

        self._index = {name: i for i, name in enumerate(self.feature_names)}

        if getattr(self.model, "n_features_in_", len(self.feature_names)) != len(
                self.feature_names):
            raise ValueError(
                "Bundle is inconsistent: the serialised model expects "
                f"{self.model.n_features_in_} features but preprocess_params.json "
                f"lists {len(self.feature_names)}."
            )

    # ── lazily-read tabular parts ────────────────────────────────────────────

    @cached_property
    def results(self) -> pd.DataFrame:
        return pd.read_csv(self.root / "data" / "model_results.csv")

    @cached_property
    def importances(self) -> pd.DataFrame:
        return pd.read_csv(self.root / "data" / "feature_importances.csv")

    @cached_property
    def respondents(self) -> pd.DataFrame:
        """Row-level encoded features + target, NaNs retained (not imputed)."""
        return pd.read_parquet(self.root / "data" / "respondents.parquet")

    @property
    def figures_dir(self) -> Path:
        return self.root / "figures"

    # ── inference ────────────────────────────────────────────────────────────

    def index_of(self, feature: str) -> int:
        return self._index[feature]

    def build_vector(self, supplied: dict[str, float]) -> np.ndarray:
        """
        Assemble a full feature vector from a partial set of encoded inputs.

        Unsupplied features fall back to the training-set median. Zero is NOT a
        safe default here: it is a real encoded value for several binary
        features, so defaulting to it would silently assert "No".
        """
        x = self.medians.copy()
        for name, value in supplied.items():
            if value is None:
                continue
            x[self._index[name]] = float(value)
        return x

    def standardise(self, x: np.ndarray) -> np.ndarray:
        """Apply the training-fitted scaler. Mirrors preprocess.load_household."""
        return (x - self.x_mean) / self.x_std

    def predict(self, supplied: dict[str, float]) -> dict:
        x = self.build_vector(supplied)
        scaled = self.standardise(x).reshape(1, -1)
        proba = self.model.predict_proba(scaled)[0]
        # Class order is taken from the estimator rather than assumed: 0 = low
        # morale, 1 = high morale, per build_target() upstream.
        classes = list(self.model.classes_)
        p_low = float(proba[classes.index(0)])
        p_high = float(proba[classes.index(1)])
        return {
            "low_morale_probability": round(p_low, 4),
            "high_morale_probability": round(p_high, 4),
            "predicted_class": int(self.model.predict(scaled)[0]),
            "vector": x,
        }

    def describe(self, variable: str) -> dict | None:
        return self.codebook.get(variable.lower())

    @cached_property
    def geography(self) -> dict:
        return json.loads((self.root / "data" / "geography.json").read_text())

    def choices_for(self, feature: str) -> list[dict]:
        """
        Selectable answers for a feature, in the encoding /predict expects.

        The codebook lists raw survey codes, but the pipeline re-encodes several
        of them: yes/no items become 1/0, and confidence is reversed. Submitting
        raw codes for those would quietly feed the model the wrong values, so the
        translation is done here rather than left to each caller.
        """
        if feature == "region":
            return [{"value": float(r["id"]), "label": r["name"]}
                    for r in self.geography["regions"]]

        entry = self.describe(feature)
        if not entry or not entry["options"]:
            return []
        options = {int(k): v for k, v in entry["options"].items()}

        encoding = self.params["encodings"].get(feature)
        bounds = self.params["encoding_ranges"].get(feature)

        if encoding in ("binary_yn", "binary_yn_inv", "binary_yn_inv2", "trust"):
            # Only codes 1 and 2 survive encoding; everything else is missing.
            return [{"value": v, "label": options[code]}
                    for code, v in ((1, 1.0), (2, 0.0)) if code in options]

        if encoding in ("ordinal", "ordinal_inv") and bounds:
            low, high = bounds
            in_range = {c: t for c, t in options.items() if low <= c <= high}
            if encoding == "ordinal":
                pairs = [(float(c), t) for c, t in in_range.items()]
            else:
                pairs = [(float((high + 1) - c), t) for c, t in in_range.items()]
            return [{"value": v, "label": t} for v, t in sorted(pairs)]

        return [{"value": float(c), "label": t} for c, t in sorted(options.items())]


bundle = Bundle(MODEL_ROOT, BUNDLE_VERSION)
