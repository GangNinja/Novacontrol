"""Leakage-safe feature engineering preserved from the Phase 5 definitions.

Features at origin ``i`` use bars ``0..i`` only.  No formula references a
future bar.  Rolling windows run within each instrument; market context is an
equal-weight cross-section of the eligible instruments on the same date.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

WARMUP_BARS = 60
MIN_BARS = 60
DEFAULT_THRESHOLD = 0.005

PRICE_FEATURES: list[str] = [
    "ret1", "ret3", "ret5", "ret10", "ret20", "ret60",
    "vol5", "vol20", "vol60", "atr14_pct", "rsi14", "macd_norm",
    "sma5_dist", "sma20_dist", "sma60_dist", "sma20_slope5", "sma60_slope20",
    "bb_pos20", "dd60", "up_from_low60", "up_frac20", "autocorr1_20",
    "skew20", "kurt20",
]
MICRO_FEATURES: list[str] = [
    "gap", "gap5", "gap20", "body", "range1", "range5", "range20",
    "close_pos", "volume_ratio5", "volume_z20", "log_volume_change",
]
MARKET_FEATURES: list[str] = [
    "mkt_ret1", "mkt_ret5", "mkt_ret20", "rel_ret1", "rel_ret5", "rel_ret20",
    "beta60", "breadth_sma20", "breadth_up", "ad_ratio", "dispersion",
    "mkt_vol20", "mkt_drawdown60", "mkt_trend", "cs_rank_ret5",
    "cs_rank_ret20", "cs_rank_vol20",
]
CALENDAR_FEATURES: list[str] = ["dow_mon", "dow_fri"]
FEATURES: list[str] = PRICE_FEATURES + MICRO_FEATURES + MARKET_FEATURES + CALENDAR_FEATURES

FEATURE_GROUPS: dict[str, list[str]] = {
    "price": list(PRICE_FEATURES),
    "micro": list(MICRO_FEATURES),
    "market": list(MARKET_FEATURES),
    "calendar": list(CALENDAR_FEATURES),
}

FEATURE_FORMULAS: dict[str, str] = {
    "ret1": "close_t / close_{t-1} - 1",
    "ret3": "close_t / close_{t-3} - 1",
    "ret5": "close_t / close_{t-5} - 1",
    "ret10": "close_t / close_{t-10} - 1",
    "ret20": "close_t / close_{t-20} - 1",
    "ret60": "close_t / close_{t-60} - 1",
    "vol5": "rolling std(ret1, 5, min_periods=5)",
    "vol20": "rolling std(ret1, 20, min_periods=10)",
    "vol60": "rolling std(ret1, 60, min_periods=30)",
    "atr14_pct": (
        "mean(TrueRange, 14, min_periods=7) / close; "
        "TrueRange=max(high-low, |high-prev_close|, |low-prev_close|)"
    ),
    "rsi14": "(100 - 100/(1+mean(gains,14)/mean(losses,14)))/100; zero/zero -> 0.5",
    "macd_norm": "(EMA12(close) - EMA26(close)) / close",
    "sma5_dist": "close / SMA(close,5) - 1",
    "sma20_dist": "close / SMA(close,20) - 1",
    "sma60_dist": "close / SMA(close,60) - 1",
    "sma20_slope5": "SMA20_t / SMA20_{t-5} - 1",
    "sma60_slope20": "SMA60_t / SMA60_{t-20} - 1",
    "bb_pos20": "clip((close - SMA20) / (2 * rolling_std(close,20)), -3, 3)",
    "dd60": "close / rolling_max(close,60) - 1",
    "up_from_low60": "close / rolling_min(close,60) - 1",
    "up_frac20": "rolling mean(ret1 > 0, 20)",
    "autocorr1_20": "rolling 20 correlation(ret1_{t-1}, ret1_t); zero-variance -> 0.0",
    "skew20": "rolling skew(ret1, 20)",
    "kurt20": "rolling kurtosis(ret1, 20)",
    "gap": "open / prev_close - 1",
    "gap5": "rolling mean(gap, 5)",
    "gap20": "rolling mean(gap, 20)",
    "body": "close / open - 1",
    "range1": "(high - low) / close",
    "range5": "rolling mean(range1, 5)",
    "range20": "rolling mean(range1, 20)",
    "close_pos": "(close - low) / (high - low) - 0.5; zero range -> 0.0",
    "volume_ratio5": "rolling mean(volume,5) / rolling mean(volume,20)",
    "volume_z20": "(volume - rolling mean(volume,20)) / rolling std(volume,20)",
    "log_volume_change": "diff(log1p(volume))",
    "mkt_ret1": "cross-sectional mean(ret1) on the same date",
    "mkt_ret5": "cross-sectional mean(ret5) on the same date",
    "mkt_ret20": "cross-sectional mean(ret20) on the same date",
    "rel_ret1": "ret1 - mkt_ret1",
    "rel_ret5": "ret5 - mkt_ret5",
    "rel_ret20": "ret20 - mkt_ret20",
    "beta60": "rolling 60 covariance(ret1, mkt_ret1) / variance(mkt_ret1), min_periods=30",
    "breadth_sma20": "share of cross-section with sma20_dist > 0",
    "breadth_up": "share of cross-section with ret1 > 0",
    "ad_ratio": "log((advancers + 1) / (decliners + 1))",
    "dispersion": "cross-sectional std(ret1) on the same date",
    "mkt_vol20": "rolling std(mkt_ret1, 20)",
    "mkt_drawdown60": "mkt_index / rolling_max(mkt_index,60) - 1",
    "mkt_trend": "mkt_index / rolling_mean(mkt_index,20) - 1",
    "cs_rank_ret5": "cross-sectional percentile rank of ret5 on the same date",
    "cs_rank_ret20": "cross-sectional percentile rank of ret20 on the same date",
    "cs_rank_vol20": "cross-sectional percentile rank of vol20 on the same date",
    "dow_mon": "1 when session date weekday is Monday, else 0",
    "dow_fri": "1 when session date weekday is Friday, else 0",
}


def build_features(frame: Any) -> Any:
    """Compute the 54 Phase 5 features from adjusted OHLCV bars.

    ``frame`` must be the cleaned, point-in-time eligible cross-section with
    columns ``instrument, date, open, high, low, close, volume``.  Dates are
    ISO strings or date-like; rows are processed per instrument in date order.
    """
    frame = frame.sort_values(["instrument", "date"]).copy()
    frame["date"] = frame["date"].astype(str)
    grouped = frame.groupby("instrument", group_keys=False, sort=False)
    frame["ret1"] = grouped["close"].pct_change()
    for window in (3, 5, 10, 20, 60):
        frame[f"ret{window}"] = grouped["close"].pct_change(window)
    for window in (5, 20, 60):
        frame[f"vol{window}"] = grouped["ret1"].transform(
            lambda values, window=window: values.rolling(
                window, min_periods=max(5, window // 2)
            ).std()
        )
    previous_close = grouped["close"].shift(1)
    true_range = pd.concat(
        [
            frame["high"] - frame["low"],
            (frame["high"] - previous_close).abs(),
            (frame["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    frame["atr14_pct"] = (
        true_range.groupby(frame["instrument"]).transform(
            lambda values: values.rolling(14, min_periods=7).mean()
        )
        / frame["close"]
    )
    gains = frame["ret1"].clip(lower=0.0)
    losses = (-frame["ret1"]).clip(lower=0.0)
    average_gain = gains.groupby(frame["instrument"]).transform(
        lambda values: values.rolling(14, min_periods=7).mean()
    )
    average_loss = losses.groupby(frame["instrument"]).transform(
        lambda values: values.rolling(14, min_periods=7).mean()
    )
    relative_strength = average_gain / average_loss.replace(0.0, np.nan)
    frame["rsi14"] = (100.0 - 100.0 / (1.0 + relative_strength)) / 100.0
    frame["rsi14"] = frame["rsi14"].fillna(0.5)
    ema12 = grouped["close"].transform(lambda values: values.ewm(span=12, adjust=False).mean())
    ema26 = grouped["close"].transform(lambda values: values.ewm(span=26, adjust=False).mean())
    frame["macd_norm"] = (ema12 - ema26) / frame["close"]
    frame["sma5"] = grouped["close"].transform(lambda values: values.rolling(5).mean())
    frame["sma20"] = grouped["close"].transform(lambda values: values.rolling(20).mean())
    frame["sma60"] = grouped["close"].transform(lambda values: values.rolling(60).mean())
    frame["sma5_dist"] = frame["close"] / frame["sma5"] - 1.0
    frame["sma20_dist"] = frame["close"] / frame["sma20"] - 1.0
    frame["sma60_dist"] = frame["close"] / frame["sma60"] - 1.0
    frame["sma20_slope5"] = frame["sma20"] / grouped["sma20"].shift(5) - 1.0
    frame["sma60_slope20"] = frame["sma60"] / grouped["sma60"].shift(20) - 1.0
    standard_20 = grouped["close"].transform(lambda values: values.rolling(20).std())
    frame["bb_pos20"] = (
        (frame["close"] - frame["sma20"]) / (2.0 * standard_20)
    ).clip(-3.0, 3.0)
    frame["dd60"] = (
        frame["close"]
        / grouped["close"].transform(lambda values: values.rolling(60).max())
        - 1.0
    )
    frame["up_from_low60"] = (
        frame["close"]
        / grouped["close"].transform(lambda values: values.rolling(60).min())
        - 1.0
    )
    frame["up_frac20"] = grouped["ret1"].transform(
        lambda values: (values > 0).rolling(20).mean()
    )
    frame["autocorr1_20"] = grouped["ret1"].transform(
        lambda values: values.rolling(20).apply(
            lambda window: (
                float(np.corrcoef(window[:-1], window[1:])[0, 1])
                if len(window) > 2
                and np.std(window[:-1]) > 0
                and np.std(window[1:]) > 0
                else 0.0
            ),
            raw=True,
        )
    )
    frame["skew20"] = grouped["ret1"].transform(lambda values: values.rolling(20).skew())
    frame["kurt20"] = grouped["ret1"].transform(lambda values: values.rolling(20).kurt())
    frame["gap"] = frame["open"] / previous_close - 1.0
    gap_grouped = frame.groupby("instrument", group_keys=False, sort=False)
    frame["gap5"] = gap_grouped["gap"].transform(lambda values: values.rolling(5).mean())
    frame["gap20"] = gap_grouped["gap"].transform(lambda values: values.rolling(20).mean())
    frame["body"] = frame["close"] / frame["open"] - 1.0
    frame["range1"] = (frame["high"] - frame["low"]) / frame["close"]
    frame["range5"] = grouped["range1"].transform(lambda values: values.rolling(5).mean())
    frame["range20"] = grouped["range1"].transform(lambda values: values.rolling(20).mean())
    spread = (frame["high"] - frame["low"]).replace(0.0, np.nan)
    frame["close_pos"] = ((frame["close"] - frame["low"]) / spread - 0.5).fillna(0.0)
    volume20 = grouped["volume"].transform(lambda values: values.rolling(20).mean())
    frame["volume_ratio5"] = grouped["volume"].transform(
        lambda values: values.rolling(5).mean()
    ) / volume20.replace(0.0, np.nan)
    volume_std = grouped["volume"].transform(lambda values: values.rolling(20).std())
    frame["volume_z20"] = (frame["volume"] - volume20) / volume_std.replace(0.0, np.nan)
    frame["log_volume_change"] = grouped["volume"].transform(
        lambda values: np.log1p(values).diff()
    )
    frame["dow_mon"] = (pd.to_datetime(frame["date"]).dt.dayofweek == 0).astype(float)
    frame["dow_fri"] = (pd.to_datetime(frame["date"]).dt.dayofweek == 4).astype(float)

    # Equal-weight market context from the cleaned, eligible cross-section.
    daily = frame.groupby("date").agg(
        mkt_ret1=("ret1", "mean"),
        mkt_ret5=("ret5", "mean"),
        mkt_ret20=("ret20", "mean"),
        breadth_sma20=("sma20_dist", lambda values: float((values > 0).mean())),
        breadth_up=("ret1", lambda values: float((values > 0).mean())),
        dispersion=("ret1", "std"),
    ).sort_index()
    daily["advancers"] = frame[frame["ret1"] > 0].groupby("date").size().reindex(
        daily.index, fill_value=0
    )
    daily["decliners"] = frame[frame["ret1"] < 0].groupby("date").size().reindex(
        daily.index, fill_value=0
    )
    daily["ad_ratio"] = np.log((daily["advancers"] + 1.0) / (daily["decliners"] + 1.0))
    daily["mkt_index"] = (1.0 + daily["mkt_ret1"].fillna(0.0)).cumprod()
    daily["mkt_vol20"] = daily["mkt_ret1"].rolling(20).std()
    daily["mkt_drawdown60"] = daily["mkt_index"] / daily["mkt_index"].rolling(60).max() - 1.0
    daily["mkt_trend"] = daily["mkt_index"] / daily["mkt_index"].rolling(20).mean() - 1.0
    frame = frame.merge(
        daily[
            [
                "mkt_ret1", "mkt_ret5", "mkt_ret20", "breadth_sma20", "breadth_up",
                "dispersion", "ad_ratio", "mkt_vol20", "mkt_drawdown60", "mkt_trend",
            ]
        ],
        left_on="date",
        right_index=True,
        how="left",
    )
    frame["rel_ret1"] = frame["ret1"] - frame["mkt_ret1"]
    frame["rel_ret5"] = frame["ret5"] - frame["mkt_ret5"]
    frame["rel_ret20"] = frame["ret20"] - frame["mkt_ret20"]

    def rolling_beta(group: Any) -> Any:
        covariance = group["ret1"].rolling(60, min_periods=30).cov(group["mkt_ret1"])
        variance = group["mkt_ret1"].rolling(60, min_periods=30).var()
        return covariance / variance.replace(0.0, np.nan)

    beta = frame.groupby("instrument", group_keys=False).apply(
        rolling_beta, include_groups=False
    )
    if isinstance(beta.index, pd.MultiIndex):
        beta.index = beta.index.droplevel(0)
    frame["beta60"] = beta.reindex(frame.index)
    frame["cs_rank_ret5"] = frame.groupby("date")["ret5"].rank(pct=True)
    frame["cs_rank_ret20"] = frame.groupby("date")["ret20"].rank(pct=True)
    frame["cs_rank_vol20"] = frame.groupby("date")["vol20"].rank(pct=True)
    frame["bar_index"] = frame.groupby("instrument").cumcount()
    return frame


def sanitize_feature_values(frame: Any) -> Any:
    """Replace infinities and missing feature values with 0.0."""
    frame[FEATURES] = frame[FEATURES].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return frame


def add_market_regime(frame: Any) -> Any:
    """Attach a causal market regime label to every feature row.

    Regime uses the market trend sign and whether 20-session market volatility
    is above its trailing 60-session median.  Both are observable at the
    origin close; no future bar is used.
    """
    daily = (
        frame.groupby("date")[["mkt_trend", "mkt_vol20"]]
        .first()
        .sort_index()
        .copy()
    )
    vol_median = daily["mkt_vol20"].rolling(60, min_periods=20).median()
    trend_up = daily["mkt_trend"] > 0.0
    vol_high = daily["mkt_vol20"] >= vol_median
    regime = pd.Series("unknown", index=daily.index, dtype=object)
    regime[trend_up & ~vol_high] = "up_low_vol"
    regime[trend_up & vol_high] = "up_high_vol"
    regime[~trend_up & vol_high] = "down_high_vol"
    regime[~trend_up & ~vol_high] = "down_low_vol"
    regime[daily["mkt_trend"].isna() | daily["mkt_vol20"].isna()] = "unknown"
    merged = frame.merge(
        regime.rename("regime"),
        left_on="date",
        right_index=True,
        how="left",
    )
    return merged


__all__ = [
    "CALENDAR_FEATURES",
    "DEFAULT_THRESHOLD",
    "FEATURES",
    "FEATURE_FORMULAS",
    "FEATURE_GROUPS",
    "MARKET_FEATURES",
    "MICRO_FEATURES",
    "MIN_BARS",
    "PRICE_FEATURES",
    "WARMUP_BARS",
    "add_market_regime",
    "build_features",
    "sanitize_feature_values",
]
