from __future__ import annotations

from typing import Any

import pandas as pd
from dash import dcc, html

from analytics.insights import generate_player_insight
from config.loader import load_positions, load_schema
from ui.components.charts import build_evolution_figure, build_radar_figure
from ui.components.formatters import (
    fmt_int,
    format_currency_eur,
    format_stat_value,
    is_contract_expiring_soon,
    player_initials,
)
from ui.components.links import club_link_btn, league_link_btn, player_link_btn


def _inline_progress_cell(value_pct: float, is_selected: bool) -> html.Td:
    pct = max(0.0, min(100.0, float(value_pct)))
    fill_cls = "inline-bar-fill inline-bar-fill-red" if is_selected else "inline-bar-fill"
    return html.Td(
        html.Div(
            [
                html.Span(f"{pct:.0f}%", style={"fontSize": "12px", "fontWeight": "700"}),
                html.Div(
                    html.Div(className=fill_cls, style={"width": f"{pct:.0f}%"}),
                    className="inline-bar-track",
                ),
            ],
            className="inline-bar-wrap",
        )
    )


def render_perfil_view(
    cohort_df: pd.DataFrame,
    all_seasons_df: pd.DataFrame,
    selected_player_id: str | None,
    use_weighted: bool = True,
) -> html.Div:
    """Renderiza a Tela 2: Perfil do Jogador (Mockup 1) + Estatísticas Completas (8 Categorias)."""
    if cohort_df.empty:
        return html.Div(
            "Nenhum jogador encontrado para os filtros selecionados.",
            className="vascout-card",
        )

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    ordered_cohort = cohort_df.sort_values(score_col, ascending=False).reset_index(drop=True)

    # Garante jogador válido selecionado
    if not selected_player_id or selected_player_id not in ordered_cohort["player_id"].values:
        selected_player_id = str(ordered_cohort.iloc[0]["player_id"])

    player = ordered_cohort[ordered_cohort["player_id"] == selected_player_id].iloc[0]
    pos_code = str(player["posicao"])
    positions_cfg = load_positions()
    pos_cfg = positions_cfg.get(pos_code, positions_cfg["CT"])
    schema = load_schema()

    # Histórico do jogador (para evolução da nota e delta)
    history_df = all_seasons_df[all_seasons_df["player_id"] == selected_player_id].sort_values("temporada")
    nota_atual = float(player[score_col])
    delta_txt = None
    delta_pos = True
    if len(history_df) >= 2:
        prev_nota = float(history_df.iloc[-2][score_col])
        diff = nota_atual - prev_nota
        delta_pos = diff >= 0
        delta_txt = f"{'+' if diff >= 0 else ''}{diff:.2f}"

    rank_idx = ordered_cohort.index[ordered_cohort["player_id"] == selected_player_id].tolist()[0] + 1
    total_pos = len(ordered_cohort)

    # 1. Card Hero do Jogador (DADOS)
    expiring_soon = is_contract_expiring_soon(player.get("fim_contrato"))
    contract_chip_cls = "meta-chip meta-chip-alert" if expiring_soon else "meta-chip"
    contract_label = f"Contrato: {player.get('fim_contrato', '—')}" + (" ⚠" if expiring_soon else "")

    foto_url = player.get("foto_url")
    avatar_el = (
        html.Img(
            src=str(foto_url),
            alt=str(player["nome"]),
            className="player-avatar-circle",
            style={"objectFit": "cover", "padding": 0},
        )
        if foto_url and pd.notna(foto_url) and str(foto_url).strip()
        else html.Div(player_initials(str(player["nome"])), className="player-avatar-circle")
    )

    hero_card = html.Div(
        [
            html.Div(
                [
                    avatar_el,
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(str(player["clube"])),
                                    club_link_btn(str(player["clube"]), "perfil_hero", dark=True),
                                ],
                                style={"fontSize": "13px", "fontWeight": "700", "opacity": "0.95"},
                            ),
                            html.Div(
                                [
                                    html.Span(f"{player['liga_nome']} · GFR {player['gfr_rating']:.1f}"),
                                    league_link_btn(str(player["liga_id"]), "perfil_hero", dark=True),
                                ],
                                style={"fontSize": "11px", "opacity": "0.88", "marginTop": "4px"},
                            ),
                        ],
                        style={"textAlign": "right"},
                    ),
                ],
                className="player-hero-banner",
            ),
            html.Div(
                [
                    html.H2(str(player["nome"]), className="player-hero-name"),
                    html.Div(f"{pos_cfg['singular']} ({pos_code})", className="player-hero-sub"),
                    html.Div(
                        [
                            html.Span(f"🏳 {player.get('nacionalidade') or '—'}", className="meta-chip"),
                            html.Span(fmt_int(player.get("idade"), " anos"), className="meta-chip"),
                            html.Span(fmt_int(player.get("altura_cm"), " cm"), className="meta-chip"),
                            html.Span(f"Pé: {player.get('pe_dominante') or '—'}", className="meta-chip"),
                            html.Span(
                                f"Valor: {format_currency_eur(player.get('valor_mercado_eur'))}",
                                className="meta-chip meta-chip-gfr",
                            ),
                            html.Span(contract_label, className=contract_chip_cls),
                        ],
                        className="player-meta-chips",
                    ),
                ],
                className="player-hero-body",
            ),
        ],
        className="player-hero-card",
    )

    # 2. Card Radar (Perfil de Atributos)
    radar_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Perfil de Atributos"], className="card-title"),
            dcc.Graph(
                figure=build_radar_figure(player, show_avg=True),
                config={"displayModeBar": False},
            ),
        ],
        className="vascout-card",
    )

    # 3. Linha superior direita: Nota Geral + Ranking + Evolução da Nota
    top_kpis = html.Div(
        [
            html.Div(
                [
                    html.Div("Nota Geral (GFR)" if use_weighted else "Nota na Liga", className="kpi-label"),
                    html.Div(
                        [
                            html.Span(f"{nota_atual:.2f}", className="kpi-value"),
                            html.Span(delta_txt, className="kpi-delta-pos" if delta_pos else "kpi-delta-neg")
                            if delta_txt
                            else None,
                        ],
                        className="kpi-value-row",
                    ),
                    html.Div(
                        f"Bruta: {player['nota_bruta']:.2f} · Índice GFR: {player['indice_liga']:.2f}",
                        style={"fontSize": "11px", "color": "#6b7280", "marginTop": "8px"},
                    ),
                ],
                className="kpi-card",
            ),
            html.Div(
                [
                    html.Div("Ranking na Posição", className="kpi-label"),
                    html.Div(
                        [
                            html.Span(f"{rank_idx}º", className="kpi-value"),
                            html.Span(f"/ {total_pos}", style={"fontSize": "18px", "color": "#6b7280", "fontWeight": "700"}),
                        ],
                        className="kpi-value-row",
                    ),
                    html.Div(
                        f"{player['jogos']} jogos · {int(player['minutos_totais'])} min",
                        style={"fontSize": "11px", "color": "#6b7280", "marginTop": "8px"},
                    ),
                ],
                className="kpi-card",
            ),
            html.Div(
                [
                    html.H3([html.Span("/", className="title-slash"), "Evolução da Nota"], className="card-title", style={"marginBottom": "4px"}),
                    dcc.Graph(
                        figure=build_evolution_figure(history_df, use_weighted=use_weighted),
                        config={"displayModeBar": False},
                    ),
                ],
                className="vascout-card",
                style={"padding": "12px 16px"},
            ),
        ],
        className="profile-top-kpis",
    )

    # 4. Mini-tabela Comparativo na Posição (Mockup 1)
    top_axes = pos_cfg["radar_axes"][:3]
    peers = ordered_cohort[ordered_cohort["player_id"] != selected_player_id].head(4)
    comp_df = pd.concat([ordered_cohort[ordered_cohort["player_id"] == selected_player_id], peers], ignore_index=True)

    comp_rows = []
    for idx_row, (_, row) in enumerate(comp_df.iterrows()):
        is_sel = row["player_id"] == selected_player_id
        r_pid = str(row["player_id"])
        r_pos = str(row["posicao"])
        r_club = str(row["clube"])
        r_liga = str(row["liga_id"])
        tds: list[Any] = [
            html.Td(
                [
                    html.Div(
                        [
                            html.Span(str(row["nome"]), style={"fontWeight": "700"}),
                            player_link_btn(r_pid, r_pos, f"perfil_comp_{idx_row}"),
                        ]
                    ),
                    html.Div(
                        [
                            html.Span(r_club),
                            club_link_btn(r_club, f"perfil_comp_{idx_row}"),
                            html.Span(f" · {row['liga_nome']}", style={"marginLeft": "4px"}),
                            league_link_btn(r_liga, f"perfil_comp_{idx_row}"),
                        ],
                        style={"fontSize": "11px", "color": "#5b6e63", "marginTop": "2px"},
                    ),
                ]
            )
        ]
        for ax in top_axes:
            tds.append(_inline_progress_cell(float(row.get(f"radar_{ax['key']}", 50.0)), is_sel))
        tds.append(
            html.Td(
                html.Span(
                    f"{row[score_col]:.2f}",
                    className="nota-pill nota-pill-highlight" if is_sel else "nota-pill",
                )
            )
        )
        comp_rows.append(html.Tr(tds, className="mini-comp-row-selected" if is_sel else ""))

    comp_card = html.Div(
        [
            html.H3(
                [html.Span("/", className="title-slash"), f"Comparativo de {pos_cfg['name']}"],
                className="card-title",
            ),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [html.Th("Jogador")]
                            + [html.Th(ax["label"]) for ax in top_axes]
                            + [html.Th("Nota")]
                        )
                    ),
                    html.Tbody(comp_rows),
                ],
                className="mini-comp-table",
            ),
        ],
        className="vascout-card",
    )

    # 5. Insights da Comparação
    insight_text = generate_player_insight(player, ordered_cohort, use_weighted=use_weighted)
    insights_box = html.Div(
        [
            html.Div("Insights da Comparação", className="insights-title"),
            html.Div(insight_text, className="insights-text"),
        ],
        className="insights-box",
    )

    # 6. Estatísticas Completas (todas as categorias estatísticas solicitadas)
    cat_cards = []
    for cat_key, cat_data in schema["categories"].items():
        if cat_key == "dados":
            continue
        rows = []
        for field_name, meta in cat_data["fields"].items():
            # Omite campos exclusivos de goleiro para jogadores de linha
            if pos_code != "GL" and field_name in ("defesas_pct", "gols_sofridos"):
                continue
            val = player.get(field_name) if field_name in player.index else None
            rows.append(
                html.Div(
                    [
                        html.Span(meta["label"], className="stat-label"),
                        html.Span(format_stat_value(val, meta), className="stat-val"),
                    ],
                    className="stat-row",
                )
            )
        cat_cards.append(
            html.Div(
                [
                    html.Div(cat_data["label"], className="cat-card-header"),
                    html.Div(rows),
                ],
                className="cat-card",
            )
        )

    full_stats_card = html.Div(
        [
            html.H3(
                [html.Span("/", className="title-slash"), "Ficha Estatística Completa (por Categoria)"],
                className="card-title",
            ),
            html.Div(cat_cards, className="categories-grid"),
        ],
        className="vascout-card",
    )

    # Seletor de jogador no topo do Perfil
    player_options = [
        {"label": f"{r['nome']} — {r['clube']} ({r['liga_nome']})", "value": r["player_id"]}
        for _, r in ordered_cohort.iterrows()
    ]
    selector_bar = html.Div(
        [
            html.Span("Jogador selecionado:", className="filter-label"),
            dcc.Dropdown(
                id="profile-player-dd",
                options=player_options,
                value=selected_player_id,
                clearable=False,
                style={"width": "380px", "fontSize": "13px"},
            ),
        ],
        style={"display": "flex", "alignItems": "center", "gap": "10px", "marginBottom": "14px"},
    )

    return html.Div(
        [
            selector_bar,
            html.Div(
                [
                    html.Div([hero_card, radar_card], className="profile-left-col"),
                    html.Div([top_kpis, comp_card, insights_box], className="profile-right-col"),
                ],
                className="profile-grid",
            ),
            full_stats_card,
        ]
    )
