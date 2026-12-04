from __future__ import annotations

import numpy as np
import pandas as pd

from analytics.metrics import add_per_90_metrics, apply_gfr_leveling
from config.loader import load_positions


def _percentile_series(series: pd.Series, higher_is_better: bool = True) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.dropna().empty:
        return pd.Series(50.0, index=series.index)
    if numeric.nunique(dropna=True) <= 1:
        return pd.Series(50.0, index=series.index)

    filled = numeric.fillna(numeric.median())
    pct = filled.rank(pct=True, ascending=higher_is_better) * 100.0
    return pct.clip(0.0, 100.0).round(1)


def compute_position_scores(
    df: pd.DataFrame,
    alpha: float = 0.35,
    reference_gfr_rating: float | None = None,
    level_metrics_with_gfr: bool = False,
) -> pd.DataFrame:
    """
    Calcula percentis dos 5 eixos de radar por posição, Nota Bruta (5.5–9.2),
    Nota Ponderada pelo GFR e Ranking na Posição.
    """
    if df.empty:
        return df.copy()

    out = add_per_90_metrics(df)
    if level_metrics_with_gfr and reference_gfr_rating:
        out = apply_gfr_leveling(out, reference_gfr_rating)

    positions_cfg = load_positions()
    out["nota_bruta"] = 6.5
    out["nota_ponderada"] = 6.5
    out["ranking_posicao"] = 1
    out["total_na_posicao"] = 1

    # Inicializa colunas dos eixos de radar (padrão 5 eixos nomeados por slot + chave)
    for pos_code, pos_cfg in positions_cfg.items():
        mask = out["posicao"] == pos_code
        if not mask.any():
            continue

        pos_df = out.loc[mask]
        weighted_pct = pd.Series(0.0, index=pos_df.index)
        total_weight = 0.0

        for idx, axis in enumerate(pos_cfg["radar_axes"], start=1):
            metric_col = axis["metric"]
            weight = float(axis["weight"])
            higher = bool(axis.get("higher_is_better", True))

            if metric_col in pos_df.columns:
                pct = _percentile_series(pos_df[metric_col], higher_is_better=higher)
            else:
                pct = pd.Series(50.0, index=pos_df.index)

            out.loc[mask, f"radar_axis_{idx}"] = pct
            out.loc[mask, f"radar_{axis['key']}"] = pct
            weighted_pct += pct * weight
            total_weight += weight

        avg_pct = weighted_pct / total_weight if total_weight > 0 else pd.Series(50.0, index=pos_df.index)
        nota_bruta = (5.5 + (avg_pct / 100.0) * 3.7).round(2)

        indice_liga = pd.to_numeric(pos_df["indice_liga"], errors="coerce").fillna(0.80)
        factor = (1.0 - alpha) + (alpha * indice_liga)
        nota_ponderada = (nota_bruta * factor).clip(4.5, 9.8).round(2)

        out.loc[mask, "nota_bruta"] = nota_bruta
        out.loc[mask, "nota_ponderada"] = nota_ponderada
        out.loc[mask, "ranking_posicao"] = (
            nota_ponderada.rank(method="min", ascending=False).astype(int)
        )
        out.loc[mask, "total_na_posicao"] = int(mask.sum())

    return out
