from __future__ import annotations

import numpy as np
import pandas as pd

from config.loader import get_all_metric_fields


DERIVED_PER_90_MAP = {
    "gols_90": "gols",
    "xg_90": "xg",
    "assistencias_90": "assistencias",
    "xa_90": "xa",
    "finalizacoes_90": "finalizacoes",
}


def add_per_90_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Adiciona taxas por 90 minutos padronizadas ao DataFrame de jogadores."""
    out = df.copy()
    mins = pd.to_numeric(out["minutos_totais"], errors="coerce").fillna(0.0)
    nineties = np.where(mins > 0, mins / 90.0, np.nan)

    for target_col, src_col in DERIVED_PER_90_MAP.items():
        if src_col in out.columns:
            vals = pd.to_numeric(out[src_col], errors="coerce").fillna(0.0)
            out[target_col] = np.where(np.isnan(nineties), 0.0, np.round(vals / nineties, 2))
        else:
            out[target_col] = 0.0

    out["participacoes_gols_90"] = np.round(out["gols_90"] + out["assistencias_90"], 2)
    return out


def apply_gfr_leveling(df: pd.DataFrame, reference_gfr_rating: float) -> pd.DataFrame:
    """
    Equipa/nivela métricas volumétricas de jogadores de ligas diferentes para uma liga-base
    usando a razão Rating_GFR_Origem / Rating_GFR_Referencia.
    """
    if df.empty or reference_gfr_rating <= 0:
        return df.copy()

    out = df.copy()
    ratio = pd.to_numeric(out["gfr_rating"], errors="coerce").fillna(reference_gfr_rating) / float(reference_gfr_rating)
    out["gfr_level_ratio"] = np.round(ratio, 4)

    schema_fields = get_all_metric_fields()
    scalable_cols = [
        col for col, meta in schema_fields.items()
        if meta.get("scale_with_gfr") and col in out.columns
    ]
    scalable_cols.extend(
        col for col in (*DERIVED_PER_90_MAP.keys(), "participacoes_gols_90")
        if col in out.columns
    )

    for col in scalable_cols:
        vals = pd.to_numeric(out[col], errors="coerce")
        out[col] = np.round(vals * ratio, 2)

    return out
