from __future__ import annotations

from typing import Any

import pandas as pd
from dash import dcc, html

from config.loader import get_all_metric_fields, load_positions, load_schema
from ui.components.charts import build_radar_figure
from ui.components.formatters import fmt_int, format_currency_eur, format_stat_value, player_initials
from ui.components.links import club_link_btn, league_link_btn, player_link_btn


def render_comparacao_view(
    cohort_df: pd.DataFrame,
    pos_code: str,
    selected_ids: list[str | None],
    category_group: str = "resumo",
    use_weighted: bool = True,
) -> html.Div:
    """Renderiza a Tela 3: Comparação Lado a Lado (2 a 3 jogadores) inspirada no Mockup 3."""
    if cohort_df.empty:
        return html.Div("Nenhum jogador disponível para comparação nesta posição.", className="vascout-card")

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    ordered = cohort_df.sort_values(score_col, ascending=False).reset_index(drop=True)
    positions_cfg = load_positions()
    pos_cfg = positions_cfg.get(pos_code, positions_cfg["CT"])
    schema = load_schema()
    all_fields = get_all_metric_fields()

    player_opts = [
        {"label": f"{r['nome']} ({r['clube']} · {r['liga_nome']})", "value": r["player_id"]}
        for _, r in ordered.iterrows()
    ]
    valid_ids = set(ordered["player_id"].values)

    # Garante 3 slots válidos (preenche defaults da posição se vazio/inválido)
    resolved: list[str | None] = []
    defaults = ordered["player_id"].head(3).tolist()
    for idx in range(3):
        cand = selected_ids[idx] if idx < len(selected_ids) else None
        if cand and cand in valid_ids:
            resolved.append(cand)
        elif idx < len(defaults):
            # Evita repetir jogador já selecionado
            pick = next((d for d in defaults if d not in resolved), defaults[idx])
            resolved.append(pick)
        else:
            resolved.append(None)

    cat_options = [{"label": "Resumo da Posição", "value": "resumo"}] + [
        {"label": cat["label"], "value": key}
        for key, cat in schema["categories"].items()
        if key != "dados"
    ]

    # 1. Barra de seletores dos 3 jogadores + filtro de categoria
    selectors_bar = html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(f"Jogador {i + 1}", className="filter-label"),
                            dcc.Dropdown(
                                id=f"h2h-player-{i + 1}-dd",
                                options=player_opts,
                                value=resolved[i],
                                clearable=(i == 2),
                                placeholder="Opcional (3º jogador)",
                                style={"fontSize": "13px"},
                            ),
                        ],
                        style={"display": "flex", "flexDirection": "column", "gap": "4px"},
                    )
                    for i in range(3)
                ],
                className="h2h-selectors",
            ),
            html.Div(
                [
                    html.Span("Categoria de métricas:", className="filter-label"),
                    dcc.Dropdown(
                        id="h2h-category-dd",
                        options=cat_options,
                        value=category_group,
                        clearable=False,
                        style={"width": "250px", "fontSize": "13px"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "10px"},
            ),
        ],
        className="vascout-card",
        style={"marginBottom": "16px"},
    )

    active_players: list[pd.Series] = []
    for pid in resolved:
        if pid and pid in valid_ids:
            active_players.append(ordered[ordered["player_id"] == pid].iloc[0])

    if not active_players:
        return html.Div([selectors_bar, html.Div("Selecione ao menos 1 jogador.", className="vascout-card")])

    # 2. Cards de Cabeçalho dos jogadores
    header_cards: list[Any] = [
        html.Div(
            [
                html.Div("Comparativo", style={"fontSize": "12px", "color": "#6b7280", "fontWeight": "700"}),
                html.Div(f"{pos_cfg['name']}", style={"fontSize": "18px", "fontWeight": "800", "marginTop": "4px"}),
                html.Div(
                    "Célula verde = melhor marca na linha",
                    style={"fontSize": "11.5px", "color": "#15803d", "marginTop": "8px", "fontWeight": "600"},
                ),
            ],
            className="vascout-card",
            style={"display": "flex", "flexDirection": "column", "justifyContent": "center"},
        )
    ]
    for idx_p, p in enumerate(active_players):
        p_pid = str(p["player_id"])
        p_pos = str(p["posicao"])
        p_club = str(p["clube"])
        p_liga = str(p["liga_id"])
        foto_url = p.get("foto_url")
        h2h_avatar = (
            html.Img(
                src=str(foto_url),
                alt=str(p["nome"]),
                className="h2h-avatar",
                style={"objectFit": "cover"},
            )
            if foto_url and pd.notna(foto_url) and str(foto_url).strip()
            else html.Div(player_initials(str(p["nome"])), className="h2h-avatar")
        )
        header_cards.append(
            html.Div(
                [
                    h2h_avatar,
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(str(p["nome"]), style={"fontSize": "16px", "fontWeight": "800"}),
                                    player_link_btn(p_pid, p_pos, f"h2h_{idx_p}"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Span(p_club),
                                    club_link_btn(p_club, f"h2h_{idx_p}"),
                                    html.Span(f" · {fmt_int(p.get('idade'), ' anos')} · {fmt_int(p.get('altura_cm'), ' cm')}"),
                                ],
                                style={"fontSize": "12px", "color": "#4b5563", "marginTop": "2px"},
                            ),
                            html.Div(
                                [
                                    html.Span(f"{p['liga_nome']} (GFR {p['gfr_rating']:.1f})"),
                                    league_link_btn(p_liga, f"h2h_{idx_p}"),
                                    html.Span(f" · {format_currency_eur(p.get('valor_mercado_eur'))}"),
                                ],
                                style={"fontSize": "11.5px", "color": "#007A2E", "fontWeight": "700", "marginTop": "3px"},
                            ),
                            html.Div(
                                f"Pé: {p.get('pe_dominante', '—')} · Contrato: {p.get('fim_contrato', '—')}",
                                style={"fontSize": "11px", "color": "#6b7280"},
                            ),
                        ]
                    ),
                ],
                className="h2h-player-card",
            )
        )

    # 3. Matriz Comparativa com destaque verde automático
    if category_group == "resumo":
        metric_list = [
            "jogos",
            "minutos_totais",
            *pos_cfg.get("table_highlights", []),
            "nota_bruta",
            "nota_ponderada",
        ]
    else:
        metric_list = list(schema["categories"].get(category_group, {}).get("fields", {}).keys())

    # Remove duplicatas preservando ordem
    seen: set[str] = set()
    unique_metrics = [m for m in metric_list if not (m in seen or seen.add(m))]

    matrix_rows = []
    for m_col in unique_metrics:
        if pos_code != "GL" and m_col in ("defesas_pct", "gols_sofridos"):
            continue
        if m_col == "nota_bruta":
            meta = {"label": "Nota na Liga", "type": "float", "higher_is_better": True}
        elif m_col == "nota_ponderada":
            meta = {"label": "Nota Ponderada (GFR)", "type": "float", "higher_is_better": True}
        else:
            meta = all_fields.get(
                m_col,
                {"label": m_col.replace("_", " ").title(), "type": "float", "higher_is_better": True},
            )

        higher_better = bool(meta.get("higher_is_better", True))
        raw_vals = [
            float(p[m_col]) if (m_col in p.index and pd.notna(p[m_col])) else None
            for p in active_players
        ]
        valid_nums = [v for v in raw_vals if v is not None]
        best_val = (max(valid_nums) if higher_better else min(valid_nums)) if len(set(valid_nums)) > 1 else None

        tds: list[Any] = [html.Td(meta["label"], className="h2h-metric-label")]
        for val in raw_vals:
            is_best = best_val is not None and val == best_val
            tds.append(
                html.Td(
                    format_stat_value(val, meta),
                    className="h2h-val h2h-best" if is_best else "h2h-val",
                )
            )
        matrix_rows.append(html.Tr(tds))

    matrix_card = html.Div(
        [
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [html.Th("Métrica")]
                            + [html.Th(str(p["nome"]), style={"textAlign": "center"}) for p in active_players]
                        )
                    ),
                    html.Tbody(matrix_rows),
                ],
                className="h2h-matrix",
            )
        ],
        className="vascout-card",
    )

    # 4. Radares "Desempenho vs. Média da Posição" (Mockup 3)
    radar_cards = [
        html.Div(
            [
                html.Div(
                    [
                        html.Span(str(p["nome"]), style={"fontWeight": "800", "fontSize": "14px"}),
                        html.Span(
                            f"Nota {p[score_col]:.2f}",
                            className="nota-pill nota-pill-highlight",
                            style={"marginLeft": "auto"},
                        ),
                    ],
                    style={"display": "flex", "alignItems": "center", "marginBottom": "4px"},
                ),
                html.Div(
                    f"{p['clube']} · {p['liga_nome']} (vs. média 50%)",
                    style={"fontSize": "11.5px", "color": "#6b7280", "marginBottom": "6px"},
                ),
                dcc.Graph(figure=build_radar_figure(p, show_avg=True), config={"displayModeBar": False}),
            ],
            className="vascout-card",
        )
        for p in active_players
    ]

    return html.Div(
        [
            selectors_bar,
            html.Div(
                header_cards,
                className="h2h-headers-grid",
                style={"gridTemplateColumns": f"220px repeat({len(active_players)}, minmax(0, 1fr))"},
            ),
            matrix_card,
            html.Div(
                radar_cards,
                className="h2h-radars-grid",
                style={"gridTemplateColumns": f"repeat({len(active_players)}, minmax(0, 1fr))"},
            ),
        ]
    )
