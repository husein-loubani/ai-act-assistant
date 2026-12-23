"""Intervals for shares and means, and the difference between two settings on the same questions."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.stats import bootstrap
from statsmodels.stats.proportion import proportion_confint

from ai_act_assistant import config


def share_interval(hits: int, total: int) -> tuple[float, float]:
    """Wilson interval, which stays inside 0 and 1 when almost everything is right."""
    low, high = proportion_confint(hits, total, alpha=1 - config.CONFIDENCE, method="wilson")
    return float(low), float(high)


def mean_interval(values: Sequence[float]) -> tuple[float, float]:
    """Bootstrap over the values, one per question, because repeats of one are not independent."""
    data = np.asarray(values, dtype=float)
    if len(data) < 2 or np.ptp(data) == 0:
        return float(data.mean()), float(data.mean())
    result = bootstrap(
        (data,),
        np.mean,
        confidence_level=config.CONFIDENCE,
        n_resamples=config.BOOTSTRAP_SAMPLES,
        method="percentile",
        rng=np.random.default_rng(config.SEED),
    )
    return float(result.confidence_interval.low), float(result.confidence_interval.high)
