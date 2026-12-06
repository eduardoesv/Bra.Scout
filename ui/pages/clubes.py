from __future__ import annotations

from typing import Any

import dash_ag_grid as dag
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import dcc, html

from config.loader import get_all_metric_fields, load_positions, load_schema
from ui.components.formatters import fmt_int, format_currency_eur, is_contract_expiring_soon
from ui.components.links import club_link_btn, league_link_btn, player_link_btn


def is_youth_player(idade: Any) -> bool:
    if idade is None or pd.isna(idade):
        return False
    try:
        return int(round(float(idade))) <= 20
    except (TypeError, ValueError):
        return False


def youth_badge(idade: Any) -> html.Span | None:
    if not is_youth_player(idade):
        return None
    return html.Span(
        "🌱 Base",
        style={
            "fontSize": "10.5px",
            "fontWeight": "800",
            "color": "#007A2E",
            "background": "#e6f6ec",
            "border": "1px solid rgba(0, 151, 57, 0.25)",
            "padding": "1px 6px",
            "borderRadius": "999px",
            "marginLeft": "5px",
            "verticalAlign": "middle",
        },
        title="Atleta da Base (Sub-20)",
    )


def _club_crest_el(logo_url: str | None, club_name: str, size: int = 56) -> html.Div:
    if logo_url and pd.notna(logo_url) and str(logo_url).strip():
        return html.Div(
            html.Img(src=str(logo_url), alt=club_name, className="league-logo-img"),
            className="league-logo-box",
            style={"width": f"{size}px", "height": f"{size}px"},
        )
    return html.Div(
        club_name[:3].upper(),
        className="league-logo-box",
        style={"width": f"{size}px", "height": f"{size}px", "fontWeight": "800", "color": "#007A2E", "fontSize": "13px"},
    )


def render_clubes_home_view(
    all_scored_df: pd.DataFrame,
    leagues_df: pd.DataFrame,
    clubs_logos_map: dict[str, str],
    club_rankings_map: dict[str, dict[str, int | None]] | None = None,
    search_text: str = "",
    league_filter: str = "ALL",
    sort_by: str = "world_points",
    sort_dir: str = "desc",
    use_weighted: bool = True,
) -> html.Div:
    """
    Página Inicial de Clubes (sem menu lateral extra):
    - Busca + Filtro por Liga
    - Top 10 Clubes em Destaque (Escudo + Nome clicáveis)
    - Tabela completa dos clubes com Ranking Mundial (FootballDatabase) e colunas clicáveis
    """
    if all_scored_df.empty:
        return html.Div("Nenhum clube carregado.", className="vascout-card")

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    rankings_map = club_rankings_map or {}

    # Agrega métricas por clube
    agg = (
        all_scored_df.groupby(["clube", "liga_id", "liga_nome", "gfr_rating"], as_index=False)
        .agg(
            atletas=("player_id", "count"),
            idade_media=("idade", "mean"),
            valor_total=("valor_mercado_eur", "sum"),
            nota_media=(score_col, "mean"),
            base_qtd=("idade", lambda s: int((pd.to_numeric(s, errors="coerce") <= 20).sum())),
        )
    )
    agg["world_rank"] = agg["clube"].map(lambda c: rankings_map.get(str(c), {}).get("world_rank"))
    agg["world_points"] = agg["clube"].map(lambda c: rankings_map.get(str(c), {}).get("world_points"))

    if league_filter and league_filter != "ALL":
        agg = agg[agg["liga_id"] == league_filter]
    if search_text and search_text.strip():
        q = search_text.strip().lower()
        agg = agg[agg["clube"].str.lower().str.contains(q, na=False)]

    # Top 10 em destaque mantido por Valor Total de Elenco
    top10_df = agg.sort_values("valor_total", ascending=False, na_position="last").head(10)

    # Ordenação clicável da Lista de Clubes (padrão: pontuação do Ranking Mundial desc)
    valid_sort_cols = {
        "world_rank": "world_rank",
        "world_points": "world_points",
        "clube": "clube",
        "liga_nome": "liga_nome",
        "atletas": "atletas",
        "idade_media": "idade_media",
        "valor_total": "valor_total",
        "nota_media": "nota_media",
    }
    s_col = valid_sort_cols.get(sort_by, "world_points")
    s_asc = (sort_dir == "asc")
    if s_col == "world_points":
        agg_sorted = agg.sort_values(
            ["world_points", "nota_media", "valor_total"],
            ascending=[s_asc, False, False],
            na_position="last",
        ).reset_index(drop=True)
    elif s_col == "world_rank":
        agg_sorted = agg.sort_values(
            ["world_rank", "nota_media", "valor_total"],
            ascending=[s_asc, False, False],
            na_position="last",
        ).reset_index(drop=True)
    else:
        agg_sorted = agg.sort_values(s_col, ascending=s_asc, na_position="last").reset_index(drop=True)

    league_opts = [{"label": "Todas as ligas", "value": "ALL"}] + [
        {"label": f"#{int(r['gfr_rank'])} {r['name']}", "value": r["liga_id"]}
        for _, r in leagues_df.sort_values("gfr_rank").iterrows()
    ]

    # 1. Barra de filtros própria da Página Inicial de Clubes (sem menu "Ordenar por")
    filters_bar = html.Div(
        [
            html.Div(
                [
                    html.Span("Buscar Clube", className="filter-label"),
                    dcc.Input(
                        id="clubs-home-search",
                        type="text",
                        value=search_text,
                        placeholder="Digite o nome do clube...",
                        debounce=True,
                        className="vascout-input",
                        style={"width": "260px", "height": "36px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                [
                    html.Span("Liga", className="filter-label"),
                    dcc.Dropdown(
                        id="clubs-home-league-dd",
                        options=league_opts,
                        value=league_filter or "ALL",
                        clearable=False,
                        style={"width": "250px", "fontSize": "13px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                f"{len(agg_sorted)} clubes encontrados",
                style={"marginLeft": "auto", "fontSize": "12.5px", "color": "#5b6e63", "fontWeight": "700", "alignSelf": "center"},
            ),
        ],
        className="planner-toolbar",
    )

    # 2. Top 10 Clubes em Destaque (cards clicáveis com Escudo + Nome)
    top10_cards = []
    for _, r in top10_df.iterrows():
        cname = str(r["clube"])
        logo = clubs_logos_map.get(cname)
        top10_cards.append(
            html.Button(
                [
                    html.Span(
                        str(r["liga_nome"]),
                        className="meta-chip meta-chip-gfr",
                        style={"fontSize": "10px", "padding": "2px 7px"},
                    ),
                    _club_crest_el(logo, cname, size=52),
                    html.Div(cname, style={"fontWeight": "800", "fontSize": "13.5px", "color": "#0f1f17"}),
                    html.Div(
                        f"{format_currency_eur(r['valor_total'])} · Nota {float(r['nota_media']):.2f}",
                        style={"fontSize": "11.5px", "color": "#5b6e63", "fontWeight": "600"},
                    ),
                ],
                id={"type": "club-card-btn", "club": cname},
                n_clicks=0,
                className="league-top-card",
                title=f"Abrir página completa do {cname}",
            )
        )

    top10_section = html.Div(
        [
            html.H3(
                [html.Span("/", className="title-slash"), "Clubes em Destaque"],
                className="card-title",
            ),
            html.Div(top10_cards, className="top10-leagues-grid"),
        ]
    )

    # 3. Tabela Completa de Clubes com cabeçalhos limpos e clicáveis (estilo Ranking de Ligas)
    def _sort_th(label: str, col_key: str) -> html.Th:
        is_active = (s_col == col_key)
        arrow = ("▲" if s_asc else "▼") if is_active else "↕"
        return html.Th(
            html.Span(
                [
                    html.Span(label),
                    html.Span(
                        arrow,
                        style={
                            "marginLeft": "5px",
                            "fontSize": "10px",
                            "opacity": "1" if is_active else "0.45",
                            "color": "#007A2E" if is_active else "inherit",
                        },
                    ),
                ],
                style={"display": "inline-flex", "alignItems": "center"},
            ),
            id={"type": "club-list-sort-btn", "col": col_key},
            n_clicks=0,
            className="sortable-th-active" if is_active else "sortable-th",
            style={
                "cursor": "pointer",
                "userSelect": "none",
                "color": "#007A2E" if is_active else None,
            },
            title=f"Ordenar por {label}",
        )

    # Mostra até 100 clubes na visão global (e todos quando filtrado por liga ou busca) para manter renderização instantânea
    display_df = agg_sorted if (search_text and search_text.strip()) or (league_filter and league_filter != "ALL") else agg_sorted.head(100)
    table_rows = []
    for idx_c, (_, r) in enumerate(display_df.iterrows()):
        cname = str(r["clube"])
        logo = clubs_logos_map.get(cname)
        w_rank = r["world_rank"]
        w_pts = r["world_points"]
        rank_badge = (
            html.Span(f"#{int(w_rank)}", className="meta-chip meta-chip-gfr", style={"fontSize": "11px", "padding": "2px 7px"})
            if pd.notna(w_rank)
            else html.Span("—", style={"color": "#94a3b8"})
        )
        pts_cell = (
            html.Span(f"{int(w_pts):,} pts".replace(",", "."), style={"fontWeight": "800", "color": "#007A2E"})
            if pd.notna(w_pts)
            else html.Span("—", style={"color": "#94a3b8"})
        )
        table_rows.append(
            html.Tr(
                [
                    html.Td(rank_badge),
                    html.Td(
                        html.Div(
                            [
                                _club_crest_el(logo, cname, size=26),
                                html.Span(cname, style={"fontWeight": "700"}),
                                club_link_btn(cname, f"club_home_{idx_c}"),
                            ],
                            style={"display": "flex", "alignItems": "center", "gap": "8px"},
                        )
                    ),
                    html.Td(
                        [
                            html.Span(str(r["liga_nome"])),
                            league_link_btn(str(r["liga_id"]), f"club_home_{idx_c}"),
                        ]
                    ),
                    html.Td(pts_cell),
                    html.Td(f"{int(r['atletas'])} ({int(r['base_qtd'])} 🌱)"),
                    html.Td(f"{float(r['idade_media']):.1f} anos" if pd.notna(r["idade_media"]) else "—"),
                    html.Td(format_currency_eur(r["valor_total"]), style={"fontWeight": "700"}),
                    html.Td(html.Span(f"{float(r['nota_media']):.2f}", className="nota-pill nota-pill-highlight")),
                ]
            )
        )

    table_card = html.Div(
        [
            html.Div(
                [
                    html.H3([html.Span("/", className="title-slash"), "Lista de Clubes"], className="card-title", style={"marginBottom": "0"}),
                    html.Span(
                        "Ranking Mundial · FootballDatabase · clique nas colunas para ordenar",
                        className="meta-chip",
                        style={"fontSize": "11.5px"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "8px", "marginBottom": "12px"},
            ),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                _sort_th("Rank", "world_rank"),
                                _sort_th("Clube", "clube"),
                                _sort_th("Liga", "liga_nome"),
                                _sort_th("Pontuação Mundial", "world_points"),
                                _sort_th("Elenco (Base)", "atletas"),
                                _sort_th("Idade Média", "idade_media"),
                                _sort_th("Valor Total", "valor_total"),
                                _sort_th("Nota Média", "nota_media"),
                            ]
                        )
                    ),
                    html.Tbody(table_rows),
                ],
                className="mini-comp-table",
            ),
        ],
        className="vascout-card",
    )

    return html.Div([filters_bar, top10_section, table_card])


def render_club_header_banner(
    club_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    use_weighted: bool = True,
    ranking_profile: dict[str, Any] | None = None,
) -> html.Div:
    """Cabeçalho compacto comum às 4 sub-páginas dentro de um clube específico."""
    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    club_total_val = float(club_df["valor_mercado_eur"].fillna(0).sum()) if not club_df.empty else 0.0
    club_avg_nota = f"{club_df[score_col].mean():.2f}" if not club_df.empty else "—"
    club_avg_age = f"{club_df['idade'].mean():.1f} anos" if not club_df.empty and club_df["idade"].notna().any() else "—"
    club_youth_cnt = int(club_df["idade"].apply(is_youth_player).sum()) if not club_df.empty else 0
    club_expiring = int(club_df["fim_contrato"].apply(is_contract_expiring_soon).sum()) if not club_df.empty else 0
    club_liga_id = str(club_df.iloc[0]["liga_id"]) if not club_df.empty else "BRA_1"
    club_liga_nome = str(club_df.iloc[0]["liga_nome"]) if not club_df.empty else "—"
    club_gfr = float(club_df.iloc[0]["gfr_rating"]) if not club_df.empty else 0.0

    standing_chip = None
    if standing_info:
        jogos = max(1, int(standing_info["jogos"]))
        aprov = (int(standing_info["pontos"]) / (jogos * 3)) * 100.0
        standing_chip = html.Span(
            f"{int(standing_info['rank'])}º lugar · {int(standing_info['pontos'])} pts ({aprov:.0f}% aprov.)",
            className="meta-chip meta-chip-gfr",
        )

    ranking_badges = []
    if ranking_profile:
        w_rk = ranking_profile.get("world_rank")
        w_pts = ranking_profile.get("world_points")
        c_rk = ranking_profile.get("continental_rank")
        c_lbl = ranking_profile.get("continental_label") or "Continental"
        n_rk = ranking_profile.get("national_rank")
        n_lbl = ranking_profile.get("national_label") or "Nacional"
        if w_rk is not None:
            pts_str = f" ({int(w_pts):,} pts)".replace(",", ".") if w_pts is not None else ""
            ranking_badges.append(
                html.Span(
                    f"🌍 Mundial: #{int(w_rk)}{pts_str}",
                    style={
                        "fontSize": "11.5px",
                        "fontWeight": "800",
                        "color": "#ffffff",
                        "background": "#0f2e1d",
                        "padding": "3px 9px",
                        "borderRadius": "6px",
                    },
                )
            )
        if c_rk is not None:
            ranking_badges.append(
                html.Span(
                    f"🏆 {c_lbl}: #{int(c_rk)}",
                    style={
                        "fontSize": "11.5px",
                        "fontWeight": "700",
                        "color": "#ffffff",
                        "background": "#334155",
                        "padding": "3px 9px",
                        "borderRadius": "6px",
                    },
                )
            )
        if n_rk is not None:
            ranking_badges.append(
                html.Span(
                    f"📍 {n_lbl}: #{int(n_rk)}",
                    style={
                        "fontSize": "11.5px",
                        "fontWeight": "700",
                        "color": "#ffffff",
                        "background": "#007A2E",
                        "padding": "3px 9px",
                        "borderRadius": "6px",
                    },
                )
            )

    ranking_row = (
        html.Div(ranking_badges, style={"display": "flex", "flexWrap": "wrap", "gap": "6px", "marginTop": "6px"})
        if ranking_badges
        else None
    )

    return html.Div(
        [
            html.Div(
                [
                    _club_crest_el(club_logo_url, selected_club, size=66),
                    html.Div(
                        [
                            html.H2(selected_club, style={"margin": 0, "fontSize": "22px", "fontWeight": "800"}),
                            html.Div(
                                [
                                    html.Span(f"{club_liga_nome} · GFR {club_gfr:.1f}", style={"fontSize": "13px", "color": "#5b6e63", "fontWeight": "600"}),
                                    league_link_btn(club_liga_id, "club_banner"),
                                ],
                                style={"marginTop": "2px"},
                            ),
                            ranking_row,
                            html.Div(
                                [
                                    standing_chip,
                                    html.Span(f"Elenco: {len(club_df)} ({club_youth_cnt} 🌱 Base)", className="meta-chip"),
                                    html.Span(f"Idade média: {club_avg_age}", className="meta-chip"),
                                    html.Span(f"Valor: {format_currency_eur(club_total_val)}", className="meta-chip meta-chip-gfr"),
                                    html.Span(f"Nota média: {club_avg_nota}", className="meta-chip"),
                                    html.Span(
                                        f"Contratos vencendo: {club_expiring}",
                                        className="meta-chip meta-chip-alert" if club_expiring > 0 else "meta-chip",
                                    ),
                                ],
                                style={"display": "flex", "flexWrap": "wrap", "gap": "6px", "marginTop": "8px"},
                            ),
                        ],
                        style={"flex": "1"},
                    ),
                    html.Button(
                        "← Todos os Clubes",
                        id="btn-back-to-clubs-home",
                        n_clicks=0,
                        className="btn-secondary",
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "16px", "flexWrap": "wrap"},
            )
        ],
        className="vascout-card",
        style={"marginBottom": "16px", "borderTop": "4px solid #009739"},
    )


def _build_club_ranking_history_card(selected_club: str, ranking_profile: dict[str, Any] | None) -> html.Div | None:
    """Card com posições Mundial/Continental/Nacional e gráfico dual-axis (Pontos vs. Ranking ao longo do tempo)."""
    if not ranking_profile:
        return None
    history = ranking_profile.get("history") or []
    if not history:
        return None

    dates = [h["date"] for h in history]
    points = [h["points"] for h in history]
    ranks = [h["rank"] for h in history]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=points,
            name="Pontos",
            mode="lines",
            line={"color": "#1e293b", "width": 2.3},
            yaxis="y1",
            hovertemplate="<b>%{y:,.0f} pts</b><extra>Pontos</extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=ranks,
            name="Ranking Mundial",
            mode="lines",
            line={"color": "#f59e0b", "width": 2.1},
            yaxis="y2",
            hovertemplate="<b>#%{y}</b><extra>Ranking Mundial</extra>",
        )
    )

    max_rk = max(ranks) if ranks else 100
    min_rk = min(ranks) if ranks else 1
    rk_top = max(0, min_rk - max(1, int((max_rk - min_rk) * 0.08)))
    rk_bottom = max_rk + max(2, int((max_rk - min_rk) * 0.08))

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#ffffff",
        height=340,
        margin={"l": 52, "r": 52, "t": 34, "b": 24},
        hovermode="x unified",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "font": {"size": 12, "color": "#1f2937"},
        },
        xaxis={
            "showgrid": True,
            "gridcolor": "#eef2ef",
            "rangeselector": {
                "buttons": [
                    {"count": 1, "label": "1A", "step": "year", "stepmode": "backward"},
                    {"count": 3, "label": "3A", "step": "year", "stepmode": "backward"},
                    {"count": 5, "label": "5A", "step": "year", "stepmode": "backward"},
                    {"step": "all", "label": "Tudo"},
                ],
                "bgcolor": "#f1f5f3",
                "activecolor": "#009739",
                "font": {"size": 11, "color": "#0f1f17"},
                "x": 1,
                "xanchor": "right",
                "y": 1.12,
            },
            "rangeslider": {"visible": True, "thickness": 0.08, "bgcolor": "#f4f7f5"},
            "type": "date",
        },
        yaxis={
            "title": {"text": "Pontos", "font": {"size": 11.5, "color": "#1e293b"}},
            "tickfont": {"size": 11, "color": "#1e293b"},
            "showgrid": True,
            "gridcolor": "#eef2ef",
        },
        yaxis2={
            "title": {"text": "Ranking Mundial", "font": {"size": 11.5, "color": "#d97706"}},
            "tickfont": {"size": 11, "color": "#d97706"},
            "overlaying": "y",
            "side": "right",
            "range": [rk_bottom, rk_top],
            "showgrid": False,
        },
    )

    w_rk = ranking_profile.get("world_rank")
    w_pts = ranking_profile.get("world_points")
    c_rk = ranking_profile.get("continental_rank")
    c_lbl = ranking_profile.get("continental_label") or "Continental"
    n_rk = ranking_profile.get("national_rank")
    n_lbl = ranking_profile.get("national_label") or "Nacional"
    best_rk = min(ranks)
    peak_pts = max(points)

    summary_cards = html.Div(
        [
            html.Div(
                [
                    html.Div("Ranking Mundial", style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "700", "textTransform": "uppercase"}),
                    html.Div(f"#{int(w_rk)}" if w_rk is not None else "—", style={"fontSize": "22px", "fontWeight": "900", "color": "#0f1f17"}),
                    html.Div(f"{int(w_pts):,} pts".replace(",", ".") if w_pts is not None else "—", style={"fontSize": "11.5px", "color": "#007A2E", "fontWeight": "700"}),
                ],
                style={"flex": "1", "minWidth": "130px", "padding": "10px 14px", "borderRadius": "10px", "background": "#f6faf7", "border": "1px solid #dce5df"},
            ),
            html.Div(
                [
                    html.Div(f"Ranking {c_lbl}", style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "700", "textTransform": "uppercase"}),
                    html.Div(f"#{int(c_rk)}" if c_rk is not None else "—", style={"fontSize": "22px", "fontWeight": "900", "color": "#0f1f17"}),
                    html.Div("Posição continental", style={"fontSize": "11px", "color": "#64748b"}),
                ],
                style={"flex": "1", "minWidth": "130px", "padding": "10px 14px", "borderRadius": "10px", "background": "#f8fafc", "border": "1px solid #e2e8f0"},
            ),
            html.Div(
                [
                    html.Div(f"Ranking {n_lbl}", style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "700", "textTransform": "uppercase"}),
                    html.Div(f"#{int(n_rk)}" if n_rk is not None else "—", style={"fontSize": "22px", "fontWeight": "900", "color": "#007A2E"}),
                    html.Div("Posição nacional", style={"fontSize": "11px", "color": "#64748b"}),
                ],
                style={"flex": "1", "minWidth": "130px", "padding": "10px 14px", "borderRadius": "10px", "background": "#f6faf7", "border": "1px solid #dce5df"},
            ),
            html.Div(
                [
                    html.Div("Melhor Marca Histórica", style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "700", "textTransform": "uppercase"}),
                    html.Div(f"#{int(best_rk)}", style={"fontSize": "22px", "fontWeight": "900", "color": "#d97706"}),
                    html.Div(f"Pico: {int(peak_pts):,} pts".replace(",", "."), style={"fontSize": "11.5px", "color": "#64748b", "fontWeight": "600"}),
                ],
                style={"flex": "1", "minWidth": "130px", "padding": "10px 14px", "borderRadius": "10px", "background": "#fffbeb", "border": "1px solid #fde68a"},
            ),
        ],
        style={"display": "flex", "gap": "12px", "flexWrap": "wrap", "marginBottom": "12px"},
    )

    return html.Div(
        [
            html.Div(
                [
                    html.H3(
                        [html.Span("/", className="title-slash"), f"Histórico no Ranking Mundial · {selected_club}"],
                        className="card-title",
                        style={"marginBottom": "0"},
                    ),
                    html.Span("Fonte: FootballDatabase (2010–2026)", className="meta-chip", style={"fontSize": "11px"}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "8px", "marginBottom": "12px"},
            ),
            summary_cards,
            dcc.Graph(figure=fig, config={"displayModeBar": False}, style={"width": "100%"}),
        ],
        className="vascout-card",
        style={"marginBottom": "16px"},
    )


def _build_club_league_stats_card(
    selected_club: str,
    league_stats_df: pd.DataFrame | None,
) -> html.Div:
    """Card com médias da temporada do clube na liga + posição (#N) entre todos os times da liga."""
    if league_stats_df is None or league_stats_df.empty:
        return html.Div(
            [
                html.H3([html.Span("/", className="title-slash"), "Estatísticas na Liga (Média / Jogo)"], className="card-title"),
                html.Div("Sem estatísticas detalhadas disponíveis para esta liga no momento.", style={"fontSize": "13px", "color": "#5b6e63"}),
            ],
            className="vascout-card",
        )

    df = league_stats_df.copy()
    exact = df[df["clube"].str.lower() == selected_club.lower()]
    if exact.empty:
        tok = selected_club.lower().split()[0]
        exact = df[df["clube"].str.lower().str.contains(tok, na=False)]
    if exact.empty:
        return html.Div(
            [
                html.H3([html.Span("/", className="title-slash"), "Estatísticas na Liga (Média / Jogo)"], className="card-title"),
                html.Div(f"Estatísticas detalhadas ainda não sincronizadas para {selected_club}.", style={"fontSize": "13px", "color": "#5b6e63"}),
            ],
            className="vascout-card",
        )

    me = exact.iloc[0]
    total_teams = len(df)
    n_games = int(me.get("matches_sampled") or 0)

    def _rank_of(col: str, higher_is_better: bool = True) -> int:
        s = pd.to_numeric(df[col], errors="coerce")
        ranks = s.rank(ascending=not higher_is_better, method="min")
        val = ranks.loc[me.name]
        return int(val) if pd.notna(val) else total_teams

    def _rank_pill(rk: int) -> html.Span:
        if rk <= max(3, int(total_teams * 0.25)):
            bg, fg = "#e6f6ec", "#007A2E"
        elif rk >= max(total_teams - 4, int(total_teams * 0.75)):
            bg, fg = "#fef2f2", "#b91c1c"
        else:
            bg, fg = "#f1f5f9", "#475569"
        return html.Span(
            f"#{rk}",
            style={
                "fontSize": "11px",
                "fontWeight": "800",
                "padding": "2px 7px",
                "borderRadius": "999px",
                "background": bg,
                "color": fg,
                "minWidth": "30px",
                "textAlign": "center",
                "display": "inline-block",
            },
            title=f"{rk}º de {total_teams} clubes na liga",
        )

    p_acc = int(round(float(me.get("passes_acc_pg") or 0)))
    p_att = int(round(float(me.get("passes_att_pg") or 0)))

    metrics_spec = [
        ("Média de gols por partida", f"{float(me['goals_pg']):.2f}", _rank_of("goals_pg", True)),
        ("Média de gols sofridos por partida", f"{float(me['goals_against_pg']):.2f}", _rank_of("goals_against_pg", False)),
        ("Média de posse de bola", f"{float(me['possession_pct']):.1f}%", _rank_of("possession_pct", True)),
        ("Média de chances claras", f"{float(me['big_chances_pg']):.2f}", _rank_of("big_chances_pg", True)),
        ("Média de xG por partida", f"{float(me['xg_pg']):.2f}", _rank_of("xg_pg", True)),
        ("Média de xG contra por partida", f"{float(me['xga_pg']):.2f}", _rank_of("xga_pg", False)),
        ("Média de finalizações", f"{float(me['shots_pg']):.1f}", _rank_of("shots_pg", True)),
        ("Média de finalizações no alvo", f"{float(me['shots_on_target_pg']):.1f}", _rank_of("shots_on_target_pg", True)),
        ("Passes certos / tentados", f"({p_acc}/{p_att})", _rank_of("passes_acc_pg", True)),
        ("Média de precisão dos passes", f"{float(me['pass_pct']):.1f}%", _rank_of("pass_pct", True)),
        ("Média de faltas", f"{float(me['fouls_pg']):.1f}", _rank_of("fouls_pg", False)),
        ("Média de cartões amarelos", f"{float(me['yellow_pg']):.2f}", _rank_of("yellow_pg", False)),
        ("Média de cartões vermelhos", f"{float(me['red_pg']):.2f}", _rank_of("red_pg", False)),
        ("Média de escanteios", f"{float(me['corners_pg']):.1f}", _rank_of("corners_pg", True)),
    ]

    rows = [
        html.Div(
            [
                html.Span(lbl, style={"fontSize": "12.5px", "color": "#334155", "fontWeight": "600"}),
                html.Div(
                    [
                        html.Span(val_str, style={"fontSize": "13px", "fontWeight": "800", "color": "#0f1f17"}),
                        _rank_pill(rk),
                    ],
                    style={"display": "flex", "alignItems": "center", "gap": "8px"},
                ),
            ],
            style={
                "display": "flex",
                "justifyContent": "space-between",
                "alignItems": "center",
                "padding": "6px 10px",
                "borderBottom": "1px solid #eef2ef",
                "gap": "8px",
            },
        )
        for lbl, val_str, rk in metrics_spec
    ]

    return html.Div(
        [
            html.Div(
                [
                    html.H3(
                        [html.Span("/", className="title-slash"), "Estatísticas na Liga (Média / Jogo)"],
                        className="card-title",
                        style={"marginBottom": "0"},
                    ),
                    html.Span(f"{n_games} jogos · #pos na liga ({total_teams} times)", className="meta-chip", style={"fontSize": "11px"}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "8px", "marginBottom": "10px"},
            ),
            html.Div(rows, style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "columnGap": "14px"}),
        ],
        className="vascout-card",
    )


def render_club_overview_view(
    club_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    league_standings_df: pd.DataFrame,
    club_fixtures_df: pd.DataFrame,
    use_weighted: bool = True,
    ranking_profile: dict[str, Any] | None = None,
    league_stats_df: pd.DataFrame | None = None,
    clubs_logos_map: dict[str, str] | None = None,
) -> html.Div:
    """Sub-página 1 do Clube: Visão Geral (Tabela + Partidas -> Estatísticas na Liga + Destaques -> Histórico no Ranking)."""
    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    logos_map = clubs_logos_map or {}
    banner = render_club_header_banner(
        club_df, selected_club, club_logo_url, standing_info, use_weighted, ranking_profile=ranking_profile
    )
    ranking_history_card = _build_club_ranking_history_card(selected_club, ranking_profile)
    league_stats_card = _build_club_league_stats_card(selected_club, league_stats_df)
    league_stats_card.style = {**(getattr(league_stats_card, "style", None) or {}), "height": "100%", "boxSizing": "border-box", "marginBottom": "0"}

    # 1. Últimas 5 partidas do clube (incluindo copas nacionais e internacionais, data centralizada + escudos)
    def _team_mini_crest(team_name: str, direct_logo: Any) -> html.Img | html.Span:
        src = str(direct_logo).strip() if direct_logo is not None and pd.notna(direct_logo) and str(direct_logo).strip() else ""
        if not src:
            src = logos_map.get(team_name, "")
        if not src:
            low = team_name.lower()
            for k, v in logos_map.items():
                if k.lower() == low or (len(low) >= 4 and low in k.lower()):
                    src = v
                    break
        if src:
            return html.Img(
                src=src,
                alt=team_name,
                style={"width": "22px", "height": "22px", "objectFit": "contain", "flexShrink": "0"},
            )
        return html.Span(
            team_name[:3].upper(),
            style={
                "width": "22px",
                "height": "22px",
                "borderRadius": "50%",
                "background": "#e6f6ec",
                "color": "#007A2E",
                "fontSize": "8.5px",
                "fontWeight": "800",
                "display": "inline-flex",
                "alignItems": "center",
                "justifyContent": "center",
                "flexShrink": "0",
            },
        )

    match_cards = []
    for _, f in club_fixtures_df.head(5).iterrows():
        h_s = f.get("home_score")
        a_s = f.get("away_score")
        h_team = str(f.get("home_team") or "")
        a_team = str(f.get("away_team") or "")
        is_home = selected_club.lower().split()[0] in h_team.lower()
        res_badge = html.Span("")
        score_style = {
            "fontSize": "12px",
            "fontWeight": "800",
            "padding": "3px 10px",
            "borderRadius": "999px",
            "whiteSpace": "nowrap",
            "background": "#f1f5f9",
            "color": "#475569",
            "border": "1px solid #cbd5e1",
        }
        if pd.notna(h_s) and pd.notna(a_s):
            my_g, opp_g = (int(h_s), int(a_s)) if is_home else (int(a_s), int(h_s))
            if my_g > opp_g:
                res_badge = html.Span("V", className="kpi-delta-pos", style={"padding": "2px 7px"})
                score_style.update({"background": "#e6f6ec", "color": "#007A2E", "border": "1px solid rgba(0, 151, 57, 0.30)"})
            elif my_g < opp_g:
                res_badge = html.Span("D", className="kpi-delta-neg", style={"padding": "2px 7px"})
                score_style.update({"background": "#fef2f2", "color": "#b91c1c", "border": "1px solid rgba(185, 28, 28, 0.28)"})
            else:
                res_badge = html.Span("E", className="meta-chip", style={"padding": "2px 7px"})
                score_style.update({"background": "#f1f5f9", "color": "#475569", "border": "1px solid #cbd5e1"})

        comp_label = str(f.get("competition_name") or "").strip()
        meta_txt = f"{str(f.get('match_date', ''))[:10]}" + (f" · {comp_label}" if comp_label else f" · {f.get('status', '')}")
        match_cards.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(""),
                            html.Span(
                                meta_txt,
                                style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "600", "textAlign": "center"},
                            ),
                            html.Div(res_badge, style={"display": "flex", "justifyContent": "flex-end"}),
                        ],
                        style={
                            "display": "grid",
                            "gridTemplateColumns": "34px 1fr 34px",
                            "alignItems": "center",
                            "marginBottom": "7px",
                        },
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span(
                                        h_team,
                                        style={
                                            "fontWeight": "700",
                                            "fontSize": "12.5px",
                                            "textAlign": "right",
                                            "overflow": "hidden",
                                            "textOverflow": "ellipsis",
                                            "whiteSpace": "nowrap",
                                        },
                                    ),
                                    _team_mini_crest(h_team, f.get("home_logo")),
                                ],
                                style={"display": "flex", "alignItems": "center", "justifyContent": "flex-end", "gap": "7px", "minWidth": "0"},
                            ),
                            html.Span(
                                f"{'—' if pd.isna(h_s) else int(h_s)} x {'—' if pd.isna(a_s) else int(a_s)}",
                                style=score_style,
                            ),
                            html.Div(
                                [
                                    _team_mini_crest(a_team, f.get("away_logo")),
                                    html.Span(
                                        a_team,
                                        style={
                                            "fontWeight": "700",
                                            "fontSize": "12.5px",
                                            "textAlign": "left",
                                            "overflow": "hidden",
                                            "textOverflow": "ellipsis",
                                            "whiteSpace": "nowrap",
                                        },
                                    ),
                                ],
                                style={"display": "flex", "alignItems": "center", "justifyContent": "flex-start", "gap": "7px", "minWidth": "0"},
                            ),
                        ],
                        style={"display": "grid", "gridTemplateColumns": "1fr auto 1fr", "alignItems": "center", "gap": "10px"},
                    ),
                ],
                style={"padding": "9px 12px", "border": "1px solid #dce5df", "borderRadius": "9px", "marginBottom": "8px", "background": "#f8fbf9"},
            )
        )

    fixtures_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Últimas 5 Partidas (Liga & Copas)"], className="card-title"),
            html.Div(
                match_cards
                if match_cards
                else [html.Div("Sem partidas recentes registradas para este clube.", style={"fontSize": "13px", "color": "#5b6e63"})],
                style={"flex": "1", "display": "flex", "flexDirection": "column", "justifyContent": "space-between"},
            ),
        ],
        className="vascout-card",
        style={"height": "100%", "boxSizing": "border-box", "marginBottom": "0", "display": "flex", "flexDirection": "column"},
    )

    # 2. Destaques do momento no clube (com badge 🌱 Base)
    top5 = club_df.sort_values(score_col, ascending=False).head(6) if not club_df.empty else pd.DataFrame()
    destaque_rows = [
        html.Tr(
            [
                html.Td(
                    [
                        html.Div(
                            [
                                html.Span(str(p["nome"]), style={"fontWeight": "700"}),
                                youth_badge(p.get("idade")),
                                player_link_btn(str(p["player_id"]), str(p["posicao"]), f"ov_top_{i}"),
                            ]
                        ),
                        html.Div(
                            f"{p['posicao']} · {fmt_int(p.get('idade'), ' anos')} · {int(p['jogos'])}J · {int(p['gols'])}G / {int(p['assistencias'])}A",
                            style={"fontSize": "11px", "color": "#5b6e63"},
                        ),
                    ]
                ),
                html.Td(format_currency_eur(p.get("valor_mercado_eur")), style={"fontWeight": "600"}),
                html.Td(html.Span(f"{float(p[score_col]):.2f}", className="nota-pill nota-pill-highlight"), style={"textAlign": "right"}),
            ]
        )
        for i, (_, p) in enumerate(top5.iterrows())
    ]

    highlights_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Destaques do Momento no Elenco"], className="card-title"),
            html.Table([html.Tbody(destaque_rows)], className="mini-comp-table"),
        ],
        className="vascout-card",
        style={"height": "100%", "boxSizing": "border-box", "marginBottom": "0"},
    )

    # 3. Recorte da Tabela da Liga em torno do clube (sempre 9 times para equilibrar com os 5 jogos)
    zone_card = None
    if not league_standings_df.empty and standing_info:
        rk = int(standing_info["rank"])
        max_rk_tbl = int(league_standings_df["rank"].max())
        win_size = 9
        r_start = max(1, min(rk - (win_size // 2), max_rk_tbl - win_size + 1))
        r_end = min(max_rk_tbl, r_start + win_size - 1)
        zone_df = league_standings_df[(league_standings_df["rank"] >= r_start) & (league_standings_df["rank"] <= r_end)]
        z_rows = []
        for idx_z, (_, r) in enumerate(zone_df.iterrows()):
            is_me = int(r["rank"]) == rk
            z_rows.append(
                html.Tr(
                    [
                        html.Td(f"{int(r['rank'])}º", style={"fontWeight": "800"}),
                        html.Td(
                            [
                                html.Span(str(r["clube"]), style={"fontWeight": "800" if is_me else "600"}),
                                club_link_btn(str(r["clube"]), f"zone_{idx_z}") if not is_me else None,
                            ]
                        ),
                        html.Td(int(r["jogos"])),
                        html.Td(int(r["vitorias"])),
                        html.Td(int(r["empates"])),
                        html.Td(int(r["derrotas"])),
                        html.Td(f"{'+' if int(r['saldo_gols']) > 0 else ''}{int(r['saldo_gols'])}"),
                        html.Td(html.B(str(int(r["pontos"]))), style={"color": "#007A2E"}),
                    ],
                    style={"backgroundColor": "#e6f6ec"} if is_me else {},
                )
            )
        zone_card = html.Div(
            [
                html.H3([html.Span("/", className="title-slash"), "Situação na Tabela da Liga"], className="card-title"),
                html.Table(
                    [
                        html.Thead(html.Tr([html.Th("Pos"), html.Th("Clube"), html.Th("J"), html.Th("V"), html.Th("E"), html.Th("D"), html.Th("SG"), html.Th("Pts")])),
                        html.Tbody(z_rows),
                    ],
                    className="mini-comp-table",
                ),
            ],
            className="vascout-card",
            style={"height": "100%", "boxSizing": "border-box", "marginBottom": "0"},
        )

    top_row = (
        html.Div(
            [zone_card, fixtures_card],
            style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "18px", "alignItems": "stretch"},
        )
        if zone_card is not None
        else fixtures_card
    )

    middle_row = html.Div(
        [league_stats_card, highlights_card],
        style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "18px", "marginTop": "16px", "alignItems": "stretch"},
    )

    history_block = (
        html.Div(ranking_history_card, style={"marginTop": "16px"})
        if ranking_history_card is not None
        else None
    )

    return html.Div(
        [
            banner,
            top_row,
            middle_row,
            history_block,
        ]
    )


def render_club_squad_stats_view(
    club_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    category_group: str = "resumo",
    use_weighted: bool = True,
    show_youth: bool = True,
    ranking_profile: dict[str, Any] | None = None,
) -> html.Div:
    """Sub-página 2 do Clube: Elenco — Estatísticas completas dos jogadores do clube + toggle Base."""
    filtered_df = club_df.copy()
    if not show_youth and not filtered_df.empty:
        filtered_df = filtered_df[~filtered_df["idade"].apply(is_youth_player)]

    banner = render_club_header_banner(
        filtered_df, selected_club, club_logo_url, standing_info, use_weighted, ranking_profile=ranking_profile
    )
    if filtered_df.empty:
        return html.Div([banner, html.Div("Nenhum jogador cadastrado para este filtro.", className="vascout-card")])

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    schema = load_schema()
    all_fields = get_all_metric_fields()

    cat_options = [{"label": "Resumo Geral", "value": "resumo"}] + [
        {"label": cat["label"], "value": key}
        for key, cat in schema["categories"].items()
        if key != "dados"
    ]

    grid_df = filtered_df.copy()
    grid_df["nome_exibicao"] = grid_df.apply(
        lambda r: f"{r['nome']} 🌱" if is_youth_player(r.get("idade")) else str(r["nome"]),
        axis=1,
    )
    grid_df["origem_tag"] = grid_df["idade"].apply(lambda i: "Base" if is_youth_player(i) else "Profissional")
    grid_df["valor_fmt"] = grid_df["valor_mercado_eur"].apply(format_currency_eur)
    grid_df = grid_df.sort_values(score_col, ascending=False)

    base_cols: list[dict[str, Any]] = [
        {
            "field": "nome_exibicao",
            "headerName": "Jogador (🌱 = Base)",
            "pinned": "left",
            "minWidth": 195,
            "filter": True,
            "cellRenderer": "LinkCellRenderer",
            "cellRendererParams": {"kind": "player"},
        },
        {"field": "posicao", "headerName": "Pos", "width": 78, "filter": True},
        {"field": "origem_tag", "headerName": "Categoria", "width": 105, "filter": True},
        {"field": "idade", "headerName": "Idade", "width": 80, "type": "numericColumn"},
        {"field": "valor_fmt", "headerName": "Valor", "width": 98},
        {"field": "fim_contrato", "headerName": "Contrato", "width": 108},
        {"field": "jogos", "headerName": "Jogos", "width": 80, "type": "numericColumn"},
        {"field": "minutos_totais", "headerName": "Min", "width": 84, "type": "numericColumn"},
        {
            "field": score_col,
            "headerName": "Nota (GFR)" if use_weighted else "Nota (Liga)",
            "width": 108,
            "sort": "desc",
            "type": "numericColumn",
            "cellStyle": {"fontWeight": "800", "color": "#007A2E", "backgroundColor": "#E6F6EC", "textAlign": "center"},
        },
    ]

    if category_group == "resumo":
        dyn_fields = ["gols", "assistencias", "finalizacoes", "chutes_certos_por_jogo", "cartoes_amarelos"]
    else:
        dyn_fields = list(schema["categories"].get(category_group, {}).get("fields", {}).keys())

    dyn_cols = [
        {
            "field": c,
            "headerName": all_fields.get(c, {"label": c.replace("_", " ").title()})["label"],
            "minWidth": 115,
            "type": "numericColumn",
            "valueFormatter": {"function": "params.value == null ? '—' : params.value"},
        }
        for c in dyn_fields
        if c not in ("jogos", "minutos_totais")
    ]

    toolbar = html.Div(
        [
            html.Button(
                "🌱 Ocultar Base (Sub-20)" if show_youth else "🌱 Mostrar Base (Sub-20)",
                id="btn-toggle-club-youth",
                n_clicks=0,
                className="btn-primary" if show_youth else "btn-secondary",
                title="Exibe ou oculta atletas da base (Sub-20) na tabela e nos indicadores do cabeçalho do clube",
                **{"data-tooltip": "Alterna exibição de atletas da Base e recalcula os KPIs do clube acima"},
            ),
            html.Span(
                "Exibindo Profissional + Base" if show_youth else "Apenas Profissional (Base oculta)",
                className="meta-chip meta-chip-gfr",
            ),
            html.Div(
                [
                    html.Span("Categoria de estatísticas:", className="filter-label"),
                    dcc.Dropdown(
                        id="club-squad-cat-dd",
                        options=cat_options,
                        value=category_group,
                        clearable=False,
                        style={"width": "240px", "fontSize": "13px"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "8px", "marginLeft": "auto"},
            ),
        ],
        className="shortlist-bar",
    )

    grid_card = html.Div(
        [
            dag.AgGrid(
                id="club-squad-ag-grid",
                rowData=grid_df.where(pd.notna(grid_df), None).to_dict(orient="records"),
                columnDefs=base_cols + dyn_cols,
                defaultColDef={"sortable": True, "resizable": True},
                dashGridOptions={"pagination": True, "paginationPageSize": 20, "rowHeight": 40, "headerHeight": 40},
                className="ag-theme-alpine",
                style={"height": "540px", "width": "100%"},
            )
        ],
        className="vascout-card",
    )

    return html.Div([banner, toolbar, grid_card])


def render_club_analytics_view(
    club_df: pd.DataFrame,
    league_players_df: pd.DataFrame,
    league_standings_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    use_weighted: bool = True,
    ranking_profile: dict[str, Any] | None = None,
) -> html.Div:
    """Sub-página 4 do Clube: Perfil Analítico Completo (Efetividade de Ataque, Defesa e Média da Liga)."""
    banner = render_club_header_banner(
        club_df, selected_club, club_logo_url, standing_info, use_weighted, ranking_profile=ranking_profile
    )
    if club_df.empty or league_players_df.empty:
        return html.Div([banner, html.Div("Dados insuficientes para análise comparativa.", className="vascout-card")])

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"

    # Métricas ofensivas e defensivas agregadas do clube vs. média do campeonato
    def _club_profile_metrics(df_sub: pd.DataFrame) -> dict[str, float]:
        gols = float(df_sub["gols"].fillna(0).sum())
        fin = float(df_sub["finalizacoes"].fillna(0).sum())
        conv = (gols / fin * 100.0) if fin > 0 else 0.0
        shots_per_goal = (fin / gols) if gols > 0 else 0.0
        chutes_certos_sum = float((df_sub["chutes_certos_por_jogo"].fillna(0) * df_sub["jogos"].fillna(0)).sum())
        precisao_chute = (chutes_certos_sum / fin * 100.0) if fin > 0 else 0.0
        gl_df = df_sub[df_sub["posicao"] == "GL"]
        defesas_gl = float(gl_df["defesas_pct"].dropna().mean()) if not gl_df.empty and gl_df["defesas_pct"].notna().any() else 0.0
        cards_total = float(df_sub["cartoes_amarelos"].fillna(0).sum() + df_sub["cartoes_vermelhos"].fillna(0).sum() * 2)
        faltas_med = float(df_sub["faltas_por_jogo"].fillna(0).mean())
        return {
            "gols": gols,
            "finalizacoes": fin,
            "conversao_pct": round(conv, 1),
            "chutes_por_gol": round(shots_per_goal, 1),
            "precisao_chute_pct": round(precisao_chute, 1),
            "defesas_gl_pct": round(defesas_gl, 1),
            "cartoes_total": cards_total,
            "faltas_med": round(faltas_med, 2),
        }

    me_prof = _club_profile_metrics(club_df)
    lg_prof = _club_profile_metrics(league_players_df)

    # Gols Pró/Contra por jogo na tabela
    gp_jogo = gc_jogo = lg_gp_jogo = lg_gc_jogo = 0.0
    if standing_info and int(standing_info.get("jogos", 0)) > 0:
        j_me = int(standing_info["jogos"])
        gp_jogo = round(int(standing_info["gols_pro"]) / j_me, 2)
        gc_jogo = round(int(standing_info["gols_contra"]) / j_me, 2)
    if not league_standings_df.empty and (league_standings_df["jogos"] > 0).any():
        valid_st = league_standings_df[league_standings_df["jogos"] > 0]
        lg_gp_jogo = round(float((valid_st["gols_pro"] / valid_st["jogos"]).mean()), 2)
        lg_gc_jogo = round(float((valid_st["gols_contra"] / valid_st["jogos"]).mean()), 2)

    # 1. KPIs de Efetividade Ofensiva e Defensiva (Clube vs. Média da Liga)
    def _kpi_comp(label: str, val_txt: str, avg_txt: str, better: bool) -> html.Div:
        return html.Div(
            [
                html.Div(label, className="kpi-label"),
                html.Div(
                    [
                        html.Span(val_txt, className="kpi-value", style={"fontSize": "22px"}),
                        html.Span(f"Liga: {avg_txt}", className="kpi-delta-pos" if better else "kpi-delta-neg"),
                    ],
                    className="kpi-value-row",
                ),
            ],
            className="kpi-card",
        )

    analytics_kpis = html.Div(
        [
            _kpi_comp("Conversão de Gols", f"{me_prof['conversao_pct']:.1f}%", f"{lg_prof['conversao_pct']:.1f}%", me_prof["conversao_pct"] >= lg_prof["conversao_pct"]),
            _kpi_comp("Chutes por Gol", f"{me_prof['chutes_por_gol']:.1f}" if me_prof["chutes_por_gol"] else "—", f"{lg_prof['chutes_por_gol']:.1f}", me_prof["chutes_por_gol"] <= lg_prof["chutes_por_gol"]),
            _kpi_comp("Gols Pró / Jogo", f"{gp_jogo:.2f}" if gp_jogo else "—", f"{lg_gp_jogo:.2f}", gp_jogo >= lg_gp_jogo),
            _kpi_comp("Gols Sofridos / Jogo", f"{gc_jogo:.2f}" if gc_jogo else "—", f"{lg_gc_jogo:.2f}", gc_jogo <= lg_gc_jogo),
            _kpi_comp("Defesas % (Goleiros)", f"{me_prof['defesas_gl_pct']:.1f}%" if me_prof["defesas_gl_pct"] else "—", f"{lg_prof['defesas_gl_pct']:.1f}%", me_prof["defesas_gl_pct"] >= lg_prof["defesas_gl_pct"]),
        ],
        className="kpi-grid-5",
    )

    # Agrega todos os clubes da mesma liga
    clubs_agg = (
        league_players_df.groupby("clube", as_index=False)
        .agg(
            nota_media=(score_col, "mean"),
            idade_media=("idade", "mean"),
            valor_total_m=("valor_mercado_eur", lambda s: round(float(s.fillna(0).sum()) / 1_000_000, 2)),
            gols_total=("gols", "sum"),
            base_pct=("idade", lambda s: round(float((pd.to_numeric(s, errors="coerce") <= 20).mean() * 100.0), 1)),
        )
    )
    clubs_agg["destaque"] = clubs_agg["clube"].apply(lambda c: selected_club if c == selected_club else "Demais clubes da liga")

    # 2. Radar Comparativo: Clube vs. Média da Liga (Ataque, Defesa, Conversão, Precisão, Nota GFR, Elenco)
    radar_cats = ["Ataque (Gols/J)", "Solidez Defensiva", "Conversão (%)", "Precisão Chute (%)", "Nota Média GFR"]
    atk_idx = min(100.0, (gp_jogo / max(0.1, lg_gp_jogo)) * 50.0) if lg_gp_jogo else 50.0
    def_idx = min(100.0, (lg_gc_jogo / max(0.1, gc_jogo)) * 50.0) if (gc_jogo and lg_gc_jogo) else 50.0
    conv_idx = min(100.0, (me_prof["conversao_pct"] / max(1.0, lg_prof["conversao_pct"])) * 50.0)
    prec_idx = min(100.0, (me_prof["precisao_chute_pct"] / max(1.0, lg_prof["precisao_chute_pct"])) * 50.0)
    me_row = clubs_agg[clubs_agg["clube"] == selected_club].iloc[0]
    nota_idx = min(100.0, (float(me_row["nota_media"]) / max(1.0, float(clubs_agg["nota_media"].mean()))) * 50.0)

    r_vals = [round(atk_idx, 1), round(def_idx, 1), round(conv_idx, 1), round(prec_idx, 1), round(nota_idx, 1)]
    radar_fig = go.Figure()
    radar_fig.add_trace(
        go.Scatterpolar(
            r=[50, 50, 50, 50, 50, 50],
            theta=radar_cats + [radar_cats[0]],
            fill="toself",
            fillcolor="rgba(100,116,139,0.10)",
            line=dict(color="#64748B", width=1.6, dash="dash"),
            name="Média da Liga (50)",
        )
    )
    radar_fig.add_trace(
        go.Scatterpolar(
            r=r_vals + [r_vals[0]],
            theta=radar_cats + [radar_cats[0]],
            fill="toself",
            fillcolor="rgba(0,151,57,0.22)",
            line=dict(color="#009739", width=2.6),
            name=selected_club,
        )
    )
    radar_fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100], showticklabels=False, gridcolor="#e2ebe5")),
        height=330,
        margin=dict(l=40, r=40, t=20, b=45),
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="top", y=-0.1, xanchor="center", x=0.5),
    )

    # 3. Perfil Defensivo & Origem dos Gols (Diagnóstico Analítico)
    gols_dentro = int(club_df["gols_dentro_area"].fillna(0).sum()) if "gols_dentro_area" in club_df.columns else 0
    gols_fora = int(club_df["gols_fora_area"].fillna(0).sum()) if "gols_fora_area" in club_df.columns else 0
    gols_cab = int(club_df["gols_cabeca"].fillna(0).sum()) if "gols_cabeca" in club_df.columns else 0

    def_diag_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Diagnóstico Defensivo & Origem de Gols"], className="card-title"),
            html.Div(
                [
                    html.Div([html.Span("Gols sofridos na liga", className="stat-label"), html.Span(str(int(standing_info["gols_contra"])) if standing_info else "—", className="stat-val")], className="stat-row"),
                    html.Div([html.Span("Média de gols sofridos / jogo", className="stat-label"), html.Span(f"{gc_jogo:.2f} (Liga: {lg_gc_jogo:.2f})", className="stat-val")], className="stat-row"),
                    html.Div([html.Span("Defesas % dos goleiros", className="stat-label"), html.Span(f"{me_prof['defesas_gl_pct']:.1f}%" if me_prof["defesas_gl_pct"] else "—", className="stat-val")], className="stat-row"),
                    html.Div([html.Span("Faltas médias por jogador/jogo", className="stat-label"), html.Span(f"{me_prof['faltas_med']:.2f} (Liga: {lg_prof['faltas_med']:.2f})", className="stat-val")], className="stat-row"),
                    html.Div([html.Span("Precisão de finalização (no alvo)", className="stat-label"), html.Span(f"{me_prof['precisao_chute_pct']:.1f}% (Liga: {lg_prof['precisao_chute_pct']:.1f}%)", className="stat-val")], className="stat-row"),
                    html.Div([html.Span("Gols marcados (Dentro / Fora / Cabeça)", className="stat-label"), html.Span(f"{gols_dentro} / {gols_fora} / {gols_cab}" if (gols_dentro + gols_fora + gols_cab) > 0 else "Aguardando eventos detalhados", className="stat-val")], className="stat-row"),
                ]
            ),
            html.Div(
                "ℹ Mapa espacial de 'local do gol sofrido' (canto/área) exige feed de coordenadas x/y por chute (StatsBomb/Opta). Assim que importado via CSV/API de eventos, este painel exibirá o mapa de calor automaticamente.",
                style={"fontSize": "11.5px", "color": "#5b6e63", "marginTop": "12px", "background": "#f4f8f5", "padding": "9px 11px", "borderRadius": "8px", "borderLeft": "3px solid #009739"},
            ),
        ],
        className="vascout-card",
    )

    # 4. Scatter Plot: Valor do Elenco (€M) vs. Nota Média na Liga
    scatter_fig = px.scatter(
        clubs_agg,
        x="valor_total_m",
        y="nota_media",
        color="destaque",
        color_discrete_map={selected_club: "#009739", "Demais clubes da liga": "#94a3b8"},
        hover_name="clube",
        text="clube",
        labels={"valor_total_m": "Valor Total do Elenco (€ Milhões)", "nota_media": "Nota Média (GFR)", "destaque": ""},
        height=340,
    )
    scatter_fig.update_traces(textposition="top center", textfont=dict(size=10), marker=dict(size=13, line=dict(width=1.5, color="#ffffff")))
    scatter_fig.add_vline(x=float(clubs_agg["valor_total_m"].mean()), line_dash="dash", line_color="#cbd5e1")
    scatter_fig.add_hline(y=float(clubs_agg["nota_media"].mean()), line_dash="dash", line_color="#cbd5e1")
    scatter_fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#fafafa",
        margin=dict(l=40, r=20, t=24, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    # 5. Gráfico Gols Pró vs. Gols Contra na Liga
    standings_chart_card = None
    if not league_standings_df.empty:
        st_plot = league_standings_df.copy()
        st_plot["destaque"] = st_plot["clube"].apply(
            lambda c: selected_club if selected_club.lower().split()[0] in str(c).lower() else "Demais clubes"
        )
        goals_fig = px.scatter(
            st_plot,
            x="gols_pro",
            y="gols_contra",
            color="destaque",
            color_discrete_map={selected_club: "#009739", "Demais clubes": "#94a3b8"},
            hover_name="clube",
            text="clube",
            labels={"gols_pro": "Gols Pró (Ataque)", "gols_contra": "Gols Sofridos (Defesa — menor é melhor)", "destaque": ""},
            height=340,
        )
        goals_fig.update_yaxes(autorange="reversed")
        goals_fig.update_traces(textposition="top center", textfont=dict(size=10), marker=dict(size=12))
        goals_fig.add_vline(x=float(st_plot["gols_pro"].mean()), line_dash="dash", line_color="#cbd5e1")
        goals_fig.add_hline(y=float(st_plot["gols_contra"].mean()), line_dash="dash", line_color="#cbd5e1")
        goals_fig.update_layout(
            paper_bgcolor="#ffffff",
            plot_bgcolor="#fafafa",
            margin=dict(l=40, r=20, t=24, b=40),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        standings_chart_card = html.Div(
            [
                html.H3([html.Span("/", className="title-slash"), "Ataque vs. Defesa na Liga"], className="card-title"),
                dcc.Graph(figure=goals_fig, config={"displayModeBar": False}),
            ],
            className="vascout-card",
        )

    return html.Div(
        [
            banner,
            analytics_kpis,
            html.Div(
                [
                    html.Div(
                        [
                            html.H3([html.Span("/", className="title-slash"), f"Perfil Comparativo: {selected_club} vs. Média da Liga"], className="card-title"),
                            dcc.Graph(figure=radar_fig, config={"displayModeBar": False}),
                        ],
                        className="vascout-card",
                    ),
                    def_diag_card,
                ],
                style={"display": "grid", "gridTemplateColumns": "1.1fr 1fr", "gap": "18px", "marginBottom": "18px"},
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H3([html.Span("/", className="title-slash"), "Investimento (€M) vs. Nota Média na Liga"], className="card-title"),
                            dcc.Graph(figure=scatter_fig, config={"displayModeBar": False}),
                        ],
                        className="vascout-card",
                    ),
                    standings_chart_card,
                ],
                style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "18px"},
            ),
        ]
    )
