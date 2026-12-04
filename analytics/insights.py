from __future__ import annotations

import pandas as pd

from config.loader import load_positions


def generate_player_insight(
    player_row: pd.Series,
    cohort_df: pd.DataFrame,
    use_weighted: bool = True,
) -> str:
    """
    Gera texto automático de resumo de scout para o card 'Insights da Comparação'.
    """
    pos_code = str(player_row.get("posicao", "CT"))
    pos_cfg = load_positions().get(pos_code, {})
    pos_plural = pos_cfg.get("name", "jogadores").lower()

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    score_label = "nota ponderada (GFR)" if use_weighted else "nota na liga"
    score_val = float(player_row.get(score_col, 0.0))

    same_pos = cohort_df[cohort_df["posicao"] == pos_code] if not cohort_df.empty else pd.DataFrame()
    if not same_pos.empty and score_col in same_pos.columns:
        ordered = same_pos.sort_values(score_col, ascending=False).reset_index(drop=True)
        matches = ordered.index[ordered["player_id"] == player_row["player_id"]].tolist()
        rank = matches[0] + 1 if matches else int(player_row.get("ranking_posicao", 1))
        total = len(ordered)
    else:
        rank = int(player_row.get("ranking_posicao", 1))
        total = int(player_row.get("total_na_posicao", 1))

    # Identifica os 2 melhores eixos do radar
    axes_scores: list[tuple[str, float]] = []
    for axis in pos_cfg.get("radar_axes", []):
        col = f"radar_{axis['key']}"
        if col in player_row and pd.notna(player_row[col]):
            axes_scores.append((axis["label"], float(player_row[col])))
    axes_scores.sort(key=lambda x: x[1], reverse=True)

    nome = player_row.get("nome", "Jogador")
    liga = player_row.get("liga_nome", "")
    gfr = player_row.get("gfr_rating", None)
    gfr_txt = f" ({liga}, GFR {gfr:.1f})" if liga and pd.notna(gfr) else ""

    if len(axes_scores) >= 2:
        top1, top2 = axes_scores[0], axes_scores[1]
        destaque = f"com destaque em {top1[0]} (percentil {top1[1]:.0f}%) e {top2[0]} (percentil {top2[1]:.0f}%)."
    elif len(axes_scores) == 1:
        top1 = axes_scores[0]
        destaque = f"com destaque em {top1[0]} (percentil {top1[1]:.0f}%)."
    else:
        destaque = "com desempenho consistente na amostra analisada."

    return (
        f"{nome}{gfr_txt} ocupa a {rank}ª posição entre {total} {pos_plural} analisados "
        f"({score_label} {score_val:.2f}), {destaque}"
    )
