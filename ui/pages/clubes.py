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
    search_text: str = "",
    league_filter: str = "ALL",
    sort_by: str = "valor",
    use_weighted: bool = True,
) -> html.Div:
    """
    Página Inicial de Clubes (sem menu lateral extra):
    - Busca + Filtro por Liga + Ordenação
    - Top 10 Clubes em Destaque (Escudo + Nome clicáveis)
    - Tabela completa dos clubes
    """
    if all_scored_df.empty:
        return html.Div("Nenhum clube carregado.", className="vascout-card")

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"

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

    if league_filter and league_filter != "ALL":
        agg = agg[agg["liga_id"] == league_filter]
    if search_text and search_text.strip():
        q = search_text.strip().lower()
        agg = agg[agg["clube"].str.lower().str.contains(q, na=False)]

    sort_map = {
        "valor": ("valor_total", False),
        "nota": ("nota_media", False),
        "idade": ("idade_media", True),
        "nome": ("clube", True),
    }
    s_col, s_asc = sort_map.get(sort_by, ("valor_total", False))
    agg = agg.sort_values(s_col, ascending=s_asc).reset_index(drop=True)

    league_opts = [{"label": "Todas as ligas", "value": "ALL"}] + [
        {"label": f"#{int(r['gfr_rank'])} {r['name']}", "value": r["liga_id"]}
        for _, r in leagues_df.sort_values("gfr_rank").iterrows()
    ]

    # 1. Barra de filtros própria da Página Inicial de Clubes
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
                        style={"width": "240px", "height": "36px"},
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
                        style={"width": "230px", "fontSize": "13px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                [
                    html.Span("Ordenar por", className="filter-label"),
                    dcc.Dropdown(
                        id="clubs-home-sort-dd",
                        options=[
                            {"label": "Maior Valor de Elenco (€)", "value": "valor"},
                            {"label": "Maior Nota Média (GFR)", "value": "nota"},
                            {"label": "Elenco Mais Jovem", "value": "idade"},
                            {"label": "Nome (A–Z)", "value": "nome"},
                        ],
                        value=sort_by or "valor",
                        clearable=False,
                        style={"width": "210px", "fontSize": "13px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                f"{len(agg)} clubes encontrados",
                style={"marginLeft": "auto", "fontSize": "12.5px", "color": "#5b6e63", "fontWeight": "700", "alignSelf": "center"},
            ),
        ],
        className="planner-toolbar",
    )

    # 2. Top 10 Clubes em Destaque (cards clicáveis com Escudo + Nome)
    top10_cards = []
    for _, r in agg.head(10).iterrows():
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

    # 3. Tabela Completa de Clubes
    table_rows = []
    for idx_c, (_, r) in enumerate(agg.head(60).iterrows()):
        cname = str(r["clube"])
        logo = clubs_logos_map.get(cname)
        table_rows.append(
            html.Tr(
                [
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
                    html.Td(f"{int(r['atletas'])} ({int(r['base_qtd'])} 🌱)"),
                    html.Td(f"{float(r['idade_media']):.1f} anos" if pd.notna(r["idade_media"]) else "—"),
                    html.Td(format_currency_eur(r["valor_total"]), style={"fontWeight": "700"}),
                    html.Td(html.Span(f"{float(r['nota_media']):.2f}", className="nota-pill nota-pill-highlight")),
                ]
            )
        )

    table_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Lista de Clubes"], className="card-title"),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Clube"),
                                html.Th("Liga"),
                                html.Th("Elenco (Base)"),
                                html.Th("Idade Média"),
                                html.Th("Valor Total"),
                                html.Th("Nota Média"),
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


def render_club_overview_view(
    club_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    league_standings_df: pd.DataFrame,
    club_fixtures_df: pd.DataFrame,
    use_weighted: bool = True,
) -> html.Div:
    """Sub-página 1 do Clube: Visão Geral do momento, últimas partidas, tabela e destaques."""
    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    banner = render_club_header_banner(club_df, selected_club, club_logo_url, standing_info, use_weighted)

    # 1. Últimas partidas do clube
    match_cards = []
    for _, f in club_fixtures_df.head(6).iterrows():
        h_s = f.get("home_score")
        a_s = f.get("away_score")
        is_home = selected_club.lower().split()[0] in str(f.get("home_team", "")).lower()
        res_badge = None
        if pd.notna(h_s) and pd.notna(a_s):
            my_g, opp_g = (int(h_s), int(a_s)) if is_home else (int(a_s), int(h_s))
            if my_g > opp_g:
                res_badge = html.Span("V", className="kpi-delta-pos", style={"padding": "2px 7px"})
            elif my_g < opp_g:
                res_badge = html.Span("D", className="kpi-delta-neg", style={"padding": "2px 7px"})
            else:
                res_badge = html.Span("E", className="meta-chip", style={"padding": "2px 7px"})

        match_cards.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(f"{str(f.get('match_date', ''))[:10]} · {f.get('status', '')}", style={"fontSize": "11px", "color": "#5b6e63"}),
                            res_badge,
                        ],
                        style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "marginBottom": "6px"},
                    ),
                    html.Div(
                        [
                            html.Span(str(f["home_team"]), style={"fontWeight": "700", "fontSize": "12.5px", "flex": "1"}),
                            html.Span(
                                f"{'—' if pd.isna(h_s) else int(h_s)} x {'—' if pd.isna(a_s) else int(a_s)}",
                                className="nota-pill nota-pill-highlight",
                                style={"fontSize": "12px", "padding": "2px 8px"},
                            ),
                            html.Span(str(f["away_team"]), style={"fontWeight": "700", "fontSize": "12.5px", "flex": "1", "textAlign": "right"}),
                        ],
                        style={"display": "flex", "alignItems": "center", "gap": "8px"},
                    ),
                ],
                style={"padding": "9px 12px", "border": "1px solid #dce5df", "borderRadius": "9px", "marginBottom": "8px", "background": "#f8fbf9"},
            )
        )

    fixtures_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Últimas Partidas"], className="card-title"),
            html.Div(
                match_cards
                if match_cards
                else [html.Div("Sem partidas recentes registradas para este clube.", style={"fontSize": "13px", "color": "#5b6e63"})]
            ),
        ],
        className="vascout-card",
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
    )

    # 3. Recorte da Tabela da Liga em torno do clube
    zone_card = None
    if not league_standings_df.empty and standing_info:
        rk = int(standing_info["rank"])
        zone_df = league_standings_df[(league_standings_df["rank"] >= rk - 2) & (league_standings_df["rank"] <= rk + 2)]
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
            style={"marginTop": "16px"},
        )

    return html.Div(
        [
            banner,
            html.Div(
                [fixtures_card, highlights_card],
                style={"display": "grid", "gridTemplateColumns": "1fr 1.15fr", "gap": "18px"},
            ),
            zone_card,
        ]
    )


def render_club_squad_stats_view(
    club_df: pd.DataFrame,
    selected_club: str,
    club_logo_url: str | None,
    standing_info: dict[str, Any] | None,
    category_group: str = "resumo",
    use_weighted: bool = True,
) -> html.Div:
    """Sub-página 2 do Clube: Elenco — Estatísticas completas dos jogadores do clube estilo Planilha."""
    banner = render_club_header_banner(club_df, selected_club, club_logo_url, standing_info, use_weighted)
    if club_df.empty:
        return html.Div([banner, html.Div("Nenhum jogador cadastrado para este clube.", className="vascout-card")])

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    schema = load_schema()
    all_fields = get_all_metric_fields()

    cat_options = [{"label": "Resumo Geral", "value": "resumo"}] + [
        {"label": cat["label"], "value": key}
        for key, cat in schema["categories"].items()
        if key != "dados"
    ]

    grid_df = club_df.copy()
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
            html.Span("🌱 = Jogador da Base (Sub-20)", className="meta-chip meta-chip-gfr"),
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
) -> html.Div:
    """Sub-página 4 do Clube: Análises contextuais do clube vs. liga e média geral."""
    banner = render_club_header_banner(club_df, selected_club, club_logo_url, standing_info, use_weighted)
    if club_df.empty or league_players_df.empty:
        return html.Div([banner, html.Div("Dados insuficientes para análise comparativa.", className="vascout-card")])

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"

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

    # 1. Gráfico de Barras: Clube vs. Média da Liga
    me_row = clubs_agg[clubs_agg["clube"] == selected_club].iloc[0]
    metrics_labels = ["Nota Média (GFR)", "Idade Média", "% Elenco Base (Sub-20)"]
    me_vals = [round(float(me_row["nota_media"]), 2), round(float(me_row["idade_media"]), 1), float(me_row["base_pct"])]
    lg_vals = [round(float(clubs_agg["nota_media"].mean()), 2), round(float(clubs_agg["idade_media"].mean()), 1), round(float(clubs_agg["base_pct"].mean()), 1)]

    bar_fig = go.Figure(
        data=[
            go.Bar(name=selected_club, x=metrics_labels, y=me_vals, marker_color="#009739", text=me_vals, textposition="outside"),
            go.Bar(name="Média da Liga", x=metrics_labels, y=lg_vals, marker_color="#94a3b8", text=lg_vals, textposition="outside"),
        ]
    )
    bar_fig.update_layout(
        barmode="group",
        height=320,
        margin=dict(l=30, r=20, t=30, b=30),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#fafafa",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    # 2. Scatter Plot: Valor do Elenco (€M) vs. Nota Média na Liga (destacando o clube)
    scatter_fig = px.scatter(
        clubs_agg,
        x="valor_total_m",
        y="nota_media",
        color="destaque",
        color_discrete_map={selected_club: "#009739", "Demais clubes da liga": "#94a3b8"},
        hover_name="clube",
        text="clube",
        labels={"valor_total_m": "Valor Total do Elenco (€ Milhões)", "nota_media": "Nota Média (GFR)", "destaque": ""},
        height=360,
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

    # 3. Gráfico Gols Pró vs. Gols Contra na Liga (se standings disponível)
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
                html.H3([html.Span("/", className="title-slash"), "Desempenho na Liga: Ataque vs. Defesa"], className="card-title"),
                dcc.Graph(figure=goals_fig, config={"displayModeBar": False}),
            ],
            className="vascout-card",
            style={"marginTop": "18px"},
        )

    return html.Div(
        [
            banner,
            html.Div(
                [
                    html.Div(
                        [
                            html.H3([html.Span("/", className="title-slash"), f"{selected_club} vs. Média da Liga"], className="card-title"),
                            dcc.Graph(figure=bar_fig, config={"displayModeBar": False}),
                        ],
                        className="vascout-card",
                    ),
                    html.Div(
                        [
                            html.H3([html.Span("/", className="title-slash"), "Investimento (€M) vs. Nota Média na Liga"], className="card-title"),
                            dcc.Graph(figure=scatter_fig, config={"displayModeBar": False}),
                        ],
                        className="vascout-card",
                    ),
                ],
                style={"display": "grid", "gridTemplateColumns": "1fr 1.25fr", "gap": "18px"},
            ),
            standings_chart_card,
        ]
    )
