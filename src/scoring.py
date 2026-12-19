"""Score only rules that actually ran."""

import pandas as pd

from .schema import DIMENSION_WEIGHTS, DIMENSIONS


def calculate_scores(opportunities: dict, failures: dict) -> tuple[dict, float | None]:
    scores = {}

    for dimension in DIMENSIONS:
        total = opportunities[dimension]
        failed = failures[dimension]

        if not 0 <= failed <= total:
            raise ValueError("Failed checks must be a subset of applicable checks.")
        scores[dimension] = 100 * (1 - failed / total) if total > 0 else None

    available = [dimension for dimension in DIMENSIONS if scores[dimension] is not None]

    denominator = sum(DIMENSION_WEIGHTS[dimension] for dimension in available)

    overall = (
        sum(
            score * DIMENSION_WEIGHTS[name]
            for name, score in scores.items()
            if score is not None
        )
        / denominator
        if denominator
        else None
    )

    return scores, overall


def compare_assessments(before, after):
    """
    Compare findings by stable row, column and rule identity.

    A resolved finding is an original rule failure that no longer
    exists. New findings are reported separately.
    """

    def identities(findings):
        return {
            (
                int(item.row) if not pd.isna(item.row) else None,
                item.column,
                item.rule,
            )
            for item in findings.itertuples(index=False)
        }

    before_keys = identities(before["findings"])
    after_keys = identities(after["findings"])

    resolved = before_keys - after_keys
    new = after_keys - before_keys
    persistent = before_keys & after_keys

    return {
        "resolved": len(resolved),
        "new": len(new),
        "persistent": len(persistent),
    }
