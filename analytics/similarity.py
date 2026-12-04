from __future__ import annotations

import numpy as np
import pandas as pd

from config.loader import load_positions


def find_similar_players(
    scored_df: pd.DataFrame,
    target_player_id: str,
    top_n: int = 10,
    max_age: int | None = None,
    max_value_eur: float | None = None,
    liga_ids: list[str] | None = None,
    same_position_only: bool = True,
) -> pd.DataFrame:
    """
    Encontra substitutos / jogadores similares usando similaridade de cosseno
    sobre os eixos normalizados (percentis do radar) da posição.
    """
    if scored_df.empty:
        return pd.DataFrame()

    target_rows = scored_df[scored_df["player_id"] == target_player_id]
    if target_rows.empty:
        return pd.DataFrame()

    target = target_rows.iloc[0]
    pos_code = str(target["posicao"])
    pos_cfg = load_positions().get(pos_code, {})
    feature_cols = [
        f"radar_{ax['key']}"
        for ax in pos_cfg.get("radar_axes", [])
        if f"radar_{ax['key']}" in scored_df.columns
    ]
    if not feature_cols:
        return pd.DataFrame()

    candidates = scored_df[scored_df["player_id"] != target_player_id].copy()
    if same_position_only:
        candidates = candidates[candidates["posicao"] == pos_code]
    if max_age is not None:
        candidates = candidates[candidates["idade"] <= max_age]
    if max_value_eur is not None:
        candidates = candidates[
            candidates["valor_mercado_eur"].isna() | (candidates["valor_mercado_eur"] <= max_value_eur)
        ]
    if liga_ids:
        candidates = candidates[candidates["liga_id"].isin(liga_ids)]

    if candidates.empty:
        return candidates

    target_vec = np.array([float(target[c]) for c in feature_cols], dtype=float)
    cand_matrix = candidates[feature_cols].fillna(50.0).to_numpy(dtype=float)

    # Combina similaridade de direção (cosseno) + proximidade de magnitude (distância euclidiana normalizada)
    target_norm = np.linalg.norm(target_vec)
    cand_norms = np.linalg.norm(cand_matrix, axis=1)
    denom = np.where((target_norm * cand_norms) == 0, 1.0, target_norm * cand_norms)
    cosine_sim = np.clip((cand_matrix @ target_vec) / denom, 0.0, 1.0)

    max_dist = np.sqrt(len(feature_cols) * (100.0 ** 2))
    euclid_sim = 1.0 - (np.linalg.norm(cand_matrix - target_vec, axis=1) / max_dist)

    similarity_pct = np.round((0.55 * cosine_sim + 0.45 * euclid_sim) * 100.0, 1)
    candidates["similaridade_pct"] = similarity_pct

    # Ordena por similaridade e desempata por Nota Ponderada (GFR)
    candidates = candidates.sort_values(
        by=["similaridade_pct", "nota_ponderada"], ascending=[False, False]
    )
    return candidates.head(top_n).reset_index(drop=True)
