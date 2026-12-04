from __future__ import annotations

import pandas as pd
from dash import dcc, html

from ui.components.links import club_link_btn, league_link_btn, player_link_btn


def _league_logo_el(logo_url: object, name: str, size: int = 40) -> html.Div:
    if logo_url and pd.notna(logo_url) and str(logo_url).strip():
        return html.Div(
            html.Img(src=str(logo_url), alt=name, className="league-logo-img"),
            className="league-logo-box",
            style={"width": f"{size}px", "height": f"{size}px"},
        )
    return html.Div(
        name[:3].upper(),
        className="league-logo-box",
        style={"width": f"{size}px", "height": f"{size}px", "fontWeight": "800", "color": "#007A2E", "fontSize": "12px"},
    )


def render_ligas_home_view(
    leagues_df: pd.DataFrame,
    alpha_val: float = 0.35,
    last_sync_at: str | None = None,
    total_players: int = 0,
) -> html.Div:
    """
    Página Inicial Unificada de Ligas:
    - Top 10 Ligas em Destaque (cards clicáveis com Logo + Nome + Rating GFR)
    - Ranking Completo de Ligas (GFR) com links diretos para cada liga
    - Calibração do peso da liga (α) e status da atualização automática diária
    """
    if leagues_df.empty:
        return html.Div("Nenhuma liga carregada.", className="vascout-card")

    ordered = leagues_df.sort_values("gfr_rank", ascending=True).reset_index(drop=True)
    top10 = ordered.head(10)

    # 1. Grid Top 10 Ligas em Destaque (Logo + Nome clicáveis)
    top10_cards = []
    for _, r in top10.iterrows():
        lid = str(r["liga_id"])
        lname = str(r["name"])
        top10_cards.append(
            html.Button(
                [
                    html.Span(
                        f"#{int(r['gfr_rank'])} GFR",
                        className="meta-chip meta-chip-gfr",
                        style={"fontSize": "10.5px", "padding": "2px 8px"},
                    ),
                    _league_logo_el(r.get("logo_url"), lname, size=54),
                    html.Div(lname, style={"fontWeight": "800", "fontSize": "13.5px", "color": "#0f1f17"}),
                    html.Div(
                        f"{r.get('country', '—')} · {float(r['gfr_rating']):.1f}",
                        style={"fontSize": "11.5px", "color": "#5b6e63", "fontWeight": "600"},
                    ),
                ],
                id={"type": "league-card-btn", "liga": lid},
                n_clicks=0,
                className="league-top-card",
                title=f"Abrir página da liga {lname} (classificação, jogos e destaques)",
            )
        )

    top10_section = html.Div(
        [
            html.Div(
                [
                    html.H3(
                        [html.Span("/", className="title-slash"), "Top 10 Ligas do Mundo em Destaque (GFR)"],
                        className="card-title",
                        style={"margin": 0},
                    ),
                    html.Span(
                        f"Atualização automática 1x/dia · Último sync: {(last_sync_at or 'Hoje')[:16]} · {total_players} atletas reais",
                        style={"fontSize": "11.5px", "color": "#5b6e63", "fontWeight": "600"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "8px", "marginBottom": "12px"},
            ),
            html.Div(top10_cards, className="top10-leagues-grid"),
        ]
    )

    # 2. Tabela Completa do Ranking GFR
    league_rows = [
        html.Tr(
            [
                html.Td(f"#{int(r['gfr_rank'])}", style={"fontWeight": "800", "color": "#007A2E"}),
                html.Td(
                    html.Div(
                        [
                            _league_logo_el(r.get("logo_url"), str(r["name"]), size=28),
                            html.Span(str(r["name"]), style={"fontWeight": "700"}),
                            league_link_btn(str(r["liga_id"]), f"rank_tbl_{idx_l}"),
                        ],
                        style={"display": "flex", "alignItems": "center", "gap": "8px"},
                    )
                ),
                html.Td(str(r.get("country", "—"))),
                html.Td(str(r.get("region", "—"))),
                html.Td(f"{float(r['gfr_rating']):.1f}", style={"fontWeight": "800"}),
                html.Td(f"{float(r['indice_liga']):.4f}"),
            ]
        )
        for idx_l, (_, r) in enumerate(ordered.iterrows())
    ]

    ranking_card = html.Div(
        [
            html.H3(
                [html.Span("/", className="title-slash"), "Ranking de Ligas — Global Football Rankings (GFR)"],
                className="card-title",
            ),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Rank GFR"),
                                html.Th("Liga"),
                                html.Th("País"),
                                html.Th("Região"),
                                html.Th("Rating GFR"),
                                html.Th("Índice (0–1)"),
                            ]
                        )
                    ),
                    html.Tbody(league_rows),
                ],
                className="mini-comp-table",
            ),
        ],
        className="vascout-card",
        style={"marginBottom": "18px"},
    )

    return html.Div([top10_section, ranking_card])


def render_ligas_view(
    leagues_df: pd.DataFrame,
    selected_liga_id: str | None,
    standings_df: pd.DataFrame,
    fixtures_df: pd.DataFrame,
    league_players_df: pd.DataFrame,
    use_weighted: bool = True,
    alpha_val: float = 0.35,
    last_sync_at: str | None = None,
    total_players: int = 0,
) -> html.Div:
    """Se nenhuma liga estiver selecionada, mostra o Ranking + Top 10; senão, mostra a Página da Liga."""
    if not selected_liga_id:
        return render_ligas_home_view(
            leagues_df=leagues_df,
            alpha_val=alpha_val,
            last_sync_at=last_sync_at,
            total_players=total_players,
        )

    if leagues_df.empty:
        return html.Div("Nenhuma liga carregada.", className="vascout-card")

    match = leagues_df[leagues_df["liga_id"] == selected_liga_id]
    liga = match.iloc[0] if not match.empty else leagues_df.iloc[0]
    liga_id = str(liga["liga_id"])
    score_col = "nota_ponderada" if use_weighted else "nota_bruta"

    league_opts = [
        {"label": f"#{int(r['gfr_rank'])} {r['name']} — {r['country']} (GFR {r['gfr_rating']:.1f})", "value": r["liga_id"]}
        for _, r in leagues_df.sort_values("gfr_rank").iterrows()
    ]

    # 1. Cabeçalho da Liga com Logo + Botão Voltar ao Ranking + Seletor
    header_card = html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            _league_logo_el(liga.get("logo_url"), str(liga["name"]), size=66),
                            html.Div(
                                [
                                    html.Div(
                                        f"#{int(liga['gfr_rank'])} NO RANKING MUNDIAL GFR",
                                        style={"fontSize": "11px", "fontWeight": "800", "color": "#007A2E", "letterSpacing": "0.06em"},
                                    ),
                                    html.H2(str(liga["name"]), style={"margin": "2px 0 4px", "fontSize": "24px", "fontWeight": "800"}),
                                    html.Div(
                                        [
                                            html.Span(f"País: {liga.get('country', '—')}", className="meta-chip"),
                                            html.Span(f"Região: {liga.get('region', '—')}", className="meta-chip"),
                                            html.Span(f"Rating GFR: {float(liga['gfr_rating']):.1f}", className="meta-chip meta-chip-gfr"),
                                            html.Span(f"Índice: {float(liga['indice_liga']):.4f}", className="meta-chip"),
                                        ],
                                        style={"display": "flex", "gap": "6px", "flexWrap": "wrap", "marginTop": "6px"},
                                    ),
                                ]
                            ),
                        ],
                        style={"display": "flex", "alignItems": "center", "gap": "16px"},
                    ),
                    html.Div(
                        [
                            html.Button(
                                "← Ranking & Top 10 Ligas",
                                id="btn-back-to-league-ranking",
                                n_clicks=0,
                                className="btn-secondary",
                                style={"marginBottom": "8px"},
                            ),
                            dcc.Dropdown(
                                id="league-page-dd",
                                options=league_opts,
                                value=liga_id,
                                clearable=False,
                                style={"width": "310px", "fontSize": "13px"},
                            ),
                            html.Button(
                                "Simulador de Campeonato (Em breve)",
                                disabled=True,
                                className="btn-secondary",
                                style={"opacity": "0.55", "cursor": "not-allowed", "marginTop": "8px"},
                                title="Em breve: insira placares das próximas rodadas e simule a tabela final",
                            ),
                        ],
                        style={"display": "flex", "flexDirection": "column", "alignItems": "flex-end"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "14px"},
            )
        ],
        className="vascout-card",
        style={"marginBottom": "18px", "borderTop": "4px solid #009739"},
    )

    # 2. Tabela de Classificação Atualizada
    standing_rows = []
    total_teams = len(standings_df)
    for idx_s, (_, r) in enumerate(standings_df.iterrows()):
        rank = int(r["rank"])
        row_bg = ""
        if rank <= 4:
            row_bg = "#f0fdf4"
        elif total_teams >= 16 and rank > total_teams - 4:
            row_bg = "#fef2f2"

        logo = r.get("logo_url")
        clube_name = str(r["clube"])
        standing_rows.append(
            html.Tr(
                [
                    html.Td(f"{rank}º", style={"fontWeight": "800", "color": "#007A2E" if rank <= 4 else "#374151"}),
                    html.Td(
                        html.Div(
                            [
                                html.Img(src=str(logo), style={"width": "20px", "height": "20px", "objectFit": "contain"})
                                if logo and pd.notna(logo)
                                else None,
                                html.Span(clube_name, style={"fontWeight": "700"}),
                                club_link_btn(clube_name, f"liga_std_{idx_s}"),
                            ],
                            style={"display": "flex", "alignItems": "center", "gap": "6px"},
                        )
                    ),
                    html.Td(int(r["jogos"])),
                    html.Td(int(r["vitorias"])),
                    html.Td(int(r["empates"])),
                    html.Td(int(r["derrotas"])),
                    html.Td(f"{int(r['gols_pro'])}:{int(r['gols_contra'])}"),
                    html.Td(f"{'+' if int(r['saldo_gols']) > 0 else ''}{int(r['saldo_gols'])}"),
                    html.Td(html.B(str(int(r["pontos"]))), style={"color": "#007A2E"}),
                ],
                style={"backgroundColor": row_bg} if row_bg else {},
            )
        )

    standings_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Tabela de Classificação"], className="card-title"),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Pos"),
                                html.Th("Clube"),
                                html.Th("J"),
                                html.Th("V"),
                                html.Th("E"),
                                html.Th("D"),
                                html.Th("Gols"),
                                html.Th("SG"),
                                html.Th("Pts"),
                            ]
                        )
                    ),
                    html.Tbody(
                        standing_rows
                        if standing_rows
                        else [html.Tr(html.Td("Classificação será preenchida na sincronização diária automática.", colSpan=9))]
                    ),
                ],
                className="mini-comp-table",
            ),
        ],
        className="vascout-card",
    )

    # 3. Resultados das Últimas Rodadas
    fixture_cards = []
    for _, f in fixtures_df.head(10).iterrows():
        h_score = "—" if pd.isna(f.get("home_score")) else str(int(f["home_score"]))
        a_score = "—" if pd.isna(f.get("away_score")) else str(int(f["away_score"]))
        fixture_cards.append(
            html.Div(
                [
                    html.Div(
                        f"{str(f.get('match_date', ''))[:10]} · {f.get('status', '')}",
                        style={"fontSize": "10.5px", "color": "#5b6e63", "marginBottom": "6px", "fontWeight": "600"},
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Img(src=str(f["home_logo"]), style={"width": "18px", "height": "18px", "objectFit": "contain"})
                                    if f.get("home_logo") and pd.notna(f.get("home_logo"))
                                    else None,
                                    html.Span(str(f["home_team"]), style={"fontWeight": "700", "fontSize": "12.5px"}),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "6px", "flex": "1"},
                            ),
                            html.Span(
                                f"{h_score} x {a_score}",
                                className="nota-pill nota-pill-highlight",
                                style={"fontSize": "12px", "padding": "3px 8px"},
                            ),
                            html.Div(
                                [
                                    html.Span(str(f["away_team"]), style={"fontWeight": "700", "fontSize": "12.5px", "textAlign": "right"}),
                                    html.Img(src=str(f["away_logo"]), style={"width": "18px", "height": "18px", "objectFit": "contain"})
                                    if f.get("away_logo") and pd.notna(f.get("away_logo"))
                                    else None,
                                ],
                                style={"display": "flex", "alignItems": "center", "justifyContent": "flex-end", "gap": "6px", "flex": "1"},
                            ),
                        ],
                        style={"display": "flex", "alignItems": "center", "gap": "8px"},
                    ),
                ],
                style={
                    "padding": "10px 12px",
                    "border": "1px solid #dce5df",
                    "borderRadius": "9px",
                    "marginBottom": "8px",
                    "background": "#f8fbf9",
                },
            )
        )

    fixtures_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Resultados das Últimas Rodadas"], className="card-title"),
            html.Div(
                fixture_cards
                if fixture_cards
                else [html.Div("Sem jogos recentes sincronizados ainda para esta liga.", style={"fontSize": "13px", "color": "#5b6e63"})]
            ),
        ],
        className="vascout-card",
    )

    # 4. Destaques de Jogadores da Liga
    def _leaderboard(title: str, col: str, ctx_prefix: str, fmt_int: bool = False) -> html.Div:
        if league_players_df.empty or col not in league_players_df.columns:
            return html.Div([html.H3(title, className="card-title"), html.Div("Sem atletas nesta liga.", style={"fontSize": "12.5px", "color": "#5b6e63"})], className="vascout-card")
        top5 = league_players_df.sort_values(col, ascending=False).head(5)
        rows = [
            html.Tr(
                [
                    html.Td(
                        [
                            html.Div(
                                [
                                    html.Span(str(p["nome"]), style={"fontWeight": "700"}),
                                    player_link_btn(str(p["player_id"]), str(p["posicao"]), f"{ctx_prefix}_{i}"),
                                ]
                            ),
                            html.Div(
                                [
                                    html.Span(f"{p['clube']} ({p['posicao']})"),
                                    club_link_btn(str(p["clube"]), f"{ctx_prefix}_{i}"),
                                ],
                                style={"fontSize": "11px", "color": "#5b6e63"},
                            ),
                        ]
                    ),
                    html.Td(
                        html.Span(
                            str(int(round(float(p[col])))) if fmt_int else f"{float(p[col]):.2f}",
                            className="nota-pill nota-pill-highlight",
                        ),
                        style={"textAlign": "right"},
                    ),
                ]
            )
            for i, (_, p) in enumerate(top5.iterrows())
        ]
        return html.Div(
            [
                html.H3([html.Span("/", className="title-slash"), title], className="card-title"),
                html.Table([html.Tbody(rows)], className="mini-comp-table"),
            ],
            className="vascout-card",
        )

    highlights_grid = html.Div(
        [
            _leaderboard("Melhores Notas (GFR)", score_col, "lg_nota", fmt_int=False),
            _leaderboard("Artilharia", "gols", "lg_gols", fmt_int=True),
            _leaderboard("Assistências", "assistencias", "lg_ass", fmt_int=True),
        ],
        className="h2h-radars-grid",
    )

    return html.Div(
        [
            header_card,
            html.Div(
                [standings_card, fixtures_card],
                style={"display": "grid", "gridTemplateColumns": "1.35fr 1fr", "gap": "18px", "marginBottom": "18px"},
            ),
            highlights_grid,
        ]
    )
