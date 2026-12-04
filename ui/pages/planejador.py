from __future__ import annotations

from typing import Any

import pandas as pd
from dash import dcc, html

from analytics.similarity import find_similar_players
from config.loader import load_positions
from ui.components.formatters import fmt_int, format_currency_eur, is_contract_expiring_soon
from ui.components.links import club_link_btn, league_link_btn, player_link_btn


STATUS_OPTIONS_SQUAD = [
    {"label": "Fica", "value": "Fica"},
    {"label": "Vende", "value": "Vende"},
    {"label": "Empresta", "value": "Empresta"},
    {"label": "Libera", "value": "Libera"},
]

STATUS_OPTIONS_TARGET = [
    {"label": "Alvo / Reforço", "value": "Alvo"},
    {"label": "Remover do Planejador", "value": "REMOVE"},
]


def _kpi(label: str, value: str, sub: str = "") -> html.Div:
    return html.Div(
        [
            html.Div(label, className="kpi-label"),
            html.Div(value, className="kpi-value", style={"fontSize": "22px"}),
            html.Div(sub, style={"fontSize": "11px", "color": "#6b7280", "marginTop": "4px"}) if sub else None,
        ],
        className="kpi-card",
    )


def _is_youth_player(idade: Any) -> bool:
    if idade is None or pd.isna(idade):
        return False
    try:
        return int(round(float(idade))) <= 20
    except (TypeError, ValueError):
        return False


def render_planejador_view(
    all_scored_df: pd.DataFrame,
    selected_club: str,
    plan_items: dict[str, str],
    plans_list: list[dict[str, Any]],
    active_plan_id: int | None,
    sub_target_pid: str | None = None,
    sub_max_age: int | None = None,
    sub_max_value_m: float | None = None,
    use_weighted: bool = True,
    feedback: str = "",
    club_logo_url: str | None = None,
    standing_info: dict[str, Any] | None = None,
    show_club_hero: bool = True,
) -> html.Div:
    """Renderiza a Aba Clubes: Visão Geral com Escudo + Destaques + Planejador de Elenco."""
    if all_scored_df.empty:
        return html.Div("Base de jogadores vazia.", className="vascout-card")

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    positions_cfg = load_positions()
    clubs = sorted(all_scored_df["clube"].dropna().unique().tolist())
    if selected_club not in clubs:
        selected_club = "Vasco da Gama" if "Vasco da Gama" in clubs else clubs[0]

    # Jogadores do elenco atual do clube
    club_df = all_scored_df[all_scored_df["clube"] == selected_club].copy()
    club_pids = set(club_df["player_id"].values)

    # Jogadores externos adicionados como 'Alvo'
    external_alvo_pids = [pid for pid, st in plan_items.items() if st == "Alvo" and pid not in club_pids]
    external_df = all_scored_df[all_scored_df["player_id"].isin(external_alvo_pids)].copy()

    # Junta elenco + alvos externos com status resolvido
    rows_combined: list[dict[str, Any]] = []
    for _, r in club_df.iterrows():
        pid = str(r["player_id"])
        rec = r.to_dict()
        rec["plan_status"] = plan_items.get(pid, "Fica")
        rec["is_external"] = False
        rows_combined.append(rec)
    for _, r in external_df.iterrows():
        rec = r.to_dict()
        rec["plan_status"] = "Alvo"
        rec["is_external"] = True
        rows_combined.append(rec)

    squad_df = pd.DataFrame(rows_combined)

    # Cálculos executivos
    fica_df = squad_df[squad_df["plan_status"] == "Fica"]
    vende_df = squad_df[squad_df["plan_status"] == "Vende"]
    empresta_df = squad_df[squad_df["plan_status"] == "Empresta"]
    libera_df = squad_df[squad_df["plan_status"] == "Libera"]
    alvo_df = squad_df[squad_df["plan_status"] == "Alvo"]
    planned_df = squad_df[squad_df["plan_status"].isin(["Fica", "Alvo"])]

    receita_est = float(vende_df["valor_mercado_eur"].fillna(0).sum()) if not vende_df.empty else 0.0
    custo_est = float(alvo_df["valor_mercado_eur"].fillna(0).sum()) if not alvo_df.empty else 0.0
    balanco = receita_est - custo_est
    media_idade = f"{planned_df['idade'].mean():.1f} anos" if not planned_df.empty else "—"

    # 0. Card Informativo do Clube (Logo + Dados da Liga + Destaques)
    club_total_val = float(club_df["valor_mercado_eur"].fillna(0).sum()) if not club_df.empty else 0.0
    club_avg_nota = f"{club_df[score_col].mean():.2f}" if not club_df.empty else "—"
    club_expiring = int(club_df["fim_contrato"].apply(is_contract_expiring_soon).sum()) if not club_df.empty else 0
    club_liga_id = str(club_df.iloc[0]["liga_id"]) if not club_df.empty else "BRA_1"
    club_liga_nome = str(club_df.iloc[0]["liga_nome"]) if not club_df.empty else "—"
    club_gfr = float(club_df.iloc[0]["gfr_rating"]) if not club_df.empty else 0.0

    crest_el = (
        html.Img(
            src=club_logo_url,
            alt=selected_club,
            style={"width": "68px", "height": "68px", "objectFit": "contain", "background": "#ffffff", "borderRadius": "12px", "padding": "6px"},
        )
        if club_logo_url
        else html.Div(
            selected_club[:3].upper(),
            className="player-avatar-circle",
            style={"width": "64px", "height": "64px", "fontSize": "18px"},
        )
    )

    standing_chip = None
    if standing_info:
        standing_chip = html.Span(
            f"Tabela: {int(standing_info['rank'])}º lugar · {int(standing_info['pontos'])} pts ({int(standing_info['jogos'])}J)",
            className="meta-chip meta-chip-gfr",
        )

    top3_club = club_df.sort_values(score_col, ascending=False).head(3) if not club_df.empty else pd.DataFrame()
    top3_chips = [
        html.Span(
            [
                html.B(f"{r['nome']}"),
                html.Span(f" ({r['posicao']} · {r[score_col]:.2f})", style={"color": "#5b6e63"}),
                player_link_btn(str(r["player_id"]), str(r["posicao"]), f"club_top_{i}"),
            ],
            className="meta-chip",
        )
        for i, (_, r) in enumerate(top3_club.iterrows())
    ]

    club_hero_card = html.Div(
        [
            html.Div(
                [
                    crest_el,
                    html.Div(
                        [
                            html.H2(selected_club, style={"margin": 0, "fontSize": "22px", "fontWeight": "800"}),
                            html.Div(
                                [
                                    html.Span(f"{club_liga_nome} (GFR {club_gfr:.1f})", style={"fontSize": "13px", "color": "#5b6e63", "fontWeight": "600"}),
                                    league_link_btn(club_liga_id, "club_hero"),
                                ],
                                style={"marginTop": "3px"},
                            ),
                            html.Div(
                                [
                                    standing_chip,
                                    html.Span(f"Elenco atual: {len(club_df)} atletas", className="meta-chip"),
                                    html.Span(f"Valor total: {format_currency_eur(club_total_val)}", className="meta-chip meta-chip-gfr"),
                                    html.Span(f"Nota média: {club_avg_nota}", className="meta-chip"),
                                    html.Span(
                                        f"Contratos vencendo: {club_expiring}",
                                        className="meta-chip meta-chip-alert" if club_expiring > 0 else "meta-chip",
                                    ),
                                ],
                                style={"display": "flex", "flexWrap": "wrap", "gap": "6px", "marginTop": "10px"},
                            ),
                        ],
                        style={"flex": "1"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "16px", "flexWrap": "wrap"},
            ),
            html.Div(
                [
                    html.Span("Destaques do Clube:", style={"fontSize": "11.5px", "fontWeight": "800", "color": "#007A2E", "marginRight": "8px"}),
                    *top3_chips,
                ],
                style={"display": "flex", "alignItems": "center", "flexWrap": "wrap", "gap": "6px", "marginTop": "14px", "paddingTop": "12px", "borderTop": "1px solid #dce5df"},
            )
            if top3_chips
            else None,
        ],
        className="vascout-card",
        style={"marginBottom": "16px", "borderTop": "4px solid #009739"},
    )

    # 1. Barra de controle do Planejador (Clube, Cenário e Adicionar Reforço — otimizado para 8k+ atletas)
    external_candidates = all_scored_df[~all_scored_df["player_id"].isin(club_pids | set(external_alvo_pids))]
    top_ext = external_candidates[external_candidates["minutos_totais"] >= 360]
    if len(top_ext) < 100:
        top_ext = external_candidates
    top_ext = top_ext.nlargest(250, score_col)
    add_player_opts = [
        {
            "label": f"{nome} ({pos} · {clube} · {liga} · {format_currency_eur(val)})",
            "value": pid,
        }
        for pid, nome, pos, clube, liga, val in zip(
            top_ext["player_id"],
            top_ext["nome"],
            top_ext["posicao"],
            top_ext["clube"],
            top_ext["liga_nome"],
            top_ext["valor_mercado_eur"],
        )
    ]

    plan_opts = [{"label": f"{p['name']} ({p['club']})", "value": p["id"]} for p in plans_list]

    toolbar = html.Div(
        [
            html.Div(
                [
                    html.Span("Clube do Elenco", className="filter-label"),
                    dcc.Dropdown(
                        id="planner-club-dd",
                        options=[{"label": c, "value": c} for c in clubs],
                        value=selected_club,
                        clearable=False,
                        style={"width": "210px", "fontSize": "13px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                [
                    html.Span("Cenário Salvo", className="filter-label"),
                    dcc.Dropdown(
                        id="planner-scenario-dd",
                        options=plan_opts,
                        value=active_plan_id,
                        clearable=False,
                        style={"width": "230px", "fontSize": "13px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                [
                    html.Span("Novo Cenário", className="filter-label"),
                    html.Div(
                        [
                            dcc.Input(
                                id="planner-new-scenario-input",
                                type="text",
                                placeholder="Ex.: Vasco 2027 Ofensivo",
                                className="vascout-input",
                                style={"width": "185px"},
                            ),
                            html.Button(
                                "+ Criar",
                                id="btn-create-scenario",
                                n_clicks=0,
                                className="btn-secondary",
                                title="Cria um novo cenário de planejamento para este clube",
                                **{"data-tooltip": "Cria um novo cenário salvo para comparar planos de elenco"},
                            ),
                        ],
                        style={"display": "flex", "gap": "6px"},
                    ),
                ],
                className="filter-group",
            ),
            html.Div(
                [
                    html.Span("Adicionar Jogador / Reforço ao Planejador", className="filter-label"),
                    html.Div(
                        [
                            dcc.Dropdown(
                                id="planner-add-player-dd",
                                options=add_player_opts,
                                placeholder="Buscar jogador em qualquer liga...",
                                style={"width": "320px", "fontSize": "12.5px"},
                            ),
                            html.Button(
                                "+ Adicionar Alvo",
                                id="btn-planner-add-target",
                                n_clicks=0,
                                className="btn-primary",
                                title="Inclui o jogador selecionado no elenco planejado como alvo de contratação",
                                **{"data-tooltip": "Adiciona o jogador escolhido como possível contratação (Alvo)"},
                            ),
                        ],
                        style={"display": "flex", "gap": "6px", "alignItems": "center"},
                    ),
                ],
                className="filter-group",
                style={"marginLeft": "auto"},
            ),
            html.Div(feedback, style={"width": "100%", "fontSize": "12px", "color": "#007A2E", "fontWeight": "600"})
            if feedback
            else None,
        ],
        className="planner-toolbar",
    )

    # 2. KPIs Executivos do Elenco
    kpis = html.Div(
        [
            _kpi("Elenco Planejado", str(len(planned_df)), f"Idade média: {media_idade}"),
            _kpi("Ficam", str(len(fica_df)), "Base mantida"),
            _kpi("Vendas", str(len(vende_df)), f"Receita est.: {format_currency_eur(receita_est)}"),
            _kpi("Empresta / Libera", f"{len(empresta_df)} / {len(libera_df)}", "Saídas sem taxa"),
            _kpi("Alvos / Reforços", str(len(alvo_df)), f"Custo est.: {format_currency_eur(custo_est)}"),
            _kpi(
                "Balanço de Valor",
                ("+" if balanco >= 0 else "-") + format_currency_eur(abs(balanco)),
                "Vendas − Alvos",
            ),
        ],
        className="planner-kpi-grid",
    )

    # 3. Painel de Busca de Substitutos (quando ativado para um jogador)
    replacement_panel = None
    if sub_target_pid and sub_target_pid in all_scored_df["player_id"].values:
        target_row = all_scored_df[all_scored_df["player_id"] == sub_target_pid].iloc[0]
        max_val_eur = (float(sub_max_value_m) * 1_000_000) if sub_max_value_m else None
        candidates = find_similar_players(
            all_scored_df,
            target_player_id=sub_target_pid,
            top_n=8,
            max_age=int(sub_max_age) if sub_max_age else None,
            max_value_eur=max_val_eur,
            same_position_only=True,
        )

        cand_rows = []
        for idx_c, (_, c) in enumerate(candidates.iterrows()):
            cand_pid = str(c["player_id"])
            cand_pos = str(c["posicao"])
            cand_club = str(c["clube"])
            cand_liga = str(c["liga_id"])
            already_in = cand_pid in club_pids or cand_pid in external_alvo_pids
            cand_rows.append(
                html.Tr(
                    [
                        html.Td(
                            [
                                html.Div(
                                    [
                                        html.Span(str(c["nome"]), style={"fontWeight": "700"}),
                                        player_link_btn(cand_pid, cand_pos, f"sub_{idx_c}"),
                                    ]
                                ),
                                html.Div(
                                    [
                                        html.Span(cand_club),
                                        club_link_btn(cand_club, f"sub_{idx_c}"),
                                        html.Span(f" · {c['liga_nome']} (GFR {c['gfr_rating']:.1f})", style={"marginLeft": "4px"}),
                                        league_link_btn(cand_liga, f"sub_{idx_c}"),
                                    ],
                                    style={"fontSize": "11px", "color": "#5b6e63", "marginTop": "2px"},
                                ),
                            ]
                        ),
                        html.Td(fmt_int(c.get("idade"), " anos")),
                        html.Td(format_currency_eur(c.get("valor_mercado_eur"))),
                        html.Td(str(c.get("fim_contrato", "—"))),
                        html.Td(html.Span(f"{c['similaridade_pct']:.1f}%", className="kpi-delta-pos")),
                        html.Td(html.Span(f"{c[score_col]:.2f}", className="nota-pill nota-pill-highlight")),
                        html.Td(
                            html.Button(
                                "Já no elenco" if already_in else "+ Adicionar Alvo",
                                id={"type": "planner-add-sub-btn", "pid": cand_pid},
                                n_clicks=0,
                                disabled=already_in,
                                className="btn-secondary" if already_in else "btn-primary",
                                style={"fontSize": "11px", "padding": "5px 10px"},
                            )
                        ),
                    ]
                )
            )

        replacement_panel = html.Div(
            [
                html.Div(
                    [
                        html.Div(
                            [
                                html.H3(
                                    [
                                        html.Span("/", className="title-slash"),
                                        f"Substitutos Recomendados para {target_row['nome']} ({target_row['posicao']})",
                                    ],
                                    className="card-title",
                                    style={"margin": 0},
                                ),
                                html.Div(
                                    f"Perfil de referência: {target_row['clube']} · {fmt_int(target_row.get('idade'), ' anos')} · Nota {target_row[score_col]:.2f}",
                                    style={"fontSize": "12px", "color": "#6b7280", "marginTop": "2px"},
                                ),
                            ]
                        ),
                        html.Div(
                            [
                                dcc.Input(
                                    id="sub-max-age-input",
                                    type="number",
                                    placeholder="Idade máx.",
                                    value=sub_max_age,
                                    min=17,
                                    max=42,
                                    className="vascout-input",
                                    style={"width": "110px"},
                                ),
                                dcc.Input(
                                    id="sub-max-val-input",
                                    type="number",
                                    placeholder="Valor máx (€M)",
                                    value=sub_max_value_m,
                                    min=0.5,
                                    step=0.5,
                                    className="vascout-input",
                                    style={"width": "135px"},
                                ),
                                html.Button("Fechar", id="btn-close-sub-panel", n_clicks=0, className="btn-secondary"),
                            ],
                            style={"display": "flex", "gap": "8px", "alignItems": "center"},
                        ),
                    ],
                    style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "10px", "marginBottom": "12px"},
                ),
                html.Table(
                    [
                        html.Thead(
                            html.Tr(
                                [
                                    html.Th("Candidato"),
                                    html.Th("Idade"),
                                    html.Th("Valor"),
                                    html.Th("Contrato"),
                                    html.Th("Similaridade"),
                                    html.Th("Nota"),
                                    html.Th("Ação"),
                                ]
                            )
                        ),
                        html.Tbody(cand_rows if cand_rows else [html.Tr(html.Td("Nenhum candidato dentro dos filtros.", colSpan=7))]),
                    ],
                    className="mini-comp-table",
                ),
            ],
            className="replacement-panel",
        )

    # 4. Listagem do Elenco agrupada por Posição
    pos_sections = []
    for pos_code, pos_cfg in positions_cfg.items():
        grp = squad_df[squad_df["posicao"] == pos_code].sort_values(score_col, ascending=False)
        kept_count = int(grp["plan_status"].isin(["Fica", "Alvo"]).sum()) if not grp.empty else 0
        alert_txt = " ⚠ Carência" if kept_count == 0 else ""

        player_rows = []
        for idx_p, (_, p) in enumerate(grp.iterrows()):
            pid = str(p["player_id"])
            st = str(p["plan_status"])
            exp_soon = is_contract_expiring_soon(p.get("fim_contrato"))
            is_ext = bool(p["is_external"])
            p_club = str(p["clube"])
            p_liga = str(p["liga_id"])

            player_rows.append(
                html.Div(
                    [
                        html.Div(
                            [
                                html.Div(
                                    [
                                        html.Span(str(p["nome"]), style={"fontWeight": "800"}),
                                        html.Span(
                                            " 🌱 Base",
                                            style={
                                                "fontSize": "10.5px",
                                                "fontWeight": "800",
                                                "color": "#007A2E",
                                                "background": "#e6f6ec",
                                                "padding": "1px 6px",
                                                "borderRadius": "999px",
                                                "marginLeft": "5px",
                                            },
                                            title="Jogador da Base (Sub-20)",
                                        )
                                        if _is_youth_player(p.get("idade"))
                                        else None,
                                        player_link_btn(pid, pos_code, f"plan_{pos_code}_{idx_p}"),
                                        html.Span(" [ALVO]", style={"color": "#007A2E", "fontSize": "11px", "fontWeight": "800"}) if is_ext else None,
                                    ]
                                ),
                                html.Div(
                                    [
                                        html.Span(p_club),
                                        club_link_btn(p_club, f"plan_{pos_code}_{idx_p}"),
                                        html.Span(f" · {p['liga_nome']}", style={"marginLeft": "4px"}),
                                        league_link_btn(p_liga, f"plan_{pos_code}_{idx_p}"),
                                    ]
                                    if is_ext
                                    else f"Pé: {p.get('pe_dominante') or '—'} · {fmt_int(p.get('altura_cm'), ' cm')}",
                                    style={"fontSize": "11px", "color": "#5b6e63", "marginTop": "2px"},
                                ),
                            ]
                        ),
                        html.Div(fmt_int(p.get("idade"), " anos")),
                        html.Div(format_currency_eur(p.get("valor_mercado_eur")), style={"fontWeight": "700"}),
                        html.Div(
                            f"{p.get('fim_contrato', '—')}" + (" ⚠" if exp_soon else ""),
                            style={"color": "#b45309" if exp_soon else "#374151", "fontWeight": "700" if exp_soon else "500"},
                        ),
                        html.Div(html.Span(f"{p[score_col]:.2f}", className="nota-pill nota-pill-highlight")),
                        html.Div(
                            dcc.Dropdown(
                                id={"type": "planner-status-dd", "pid": pid},
                                options=STATUS_OPTIONS_TARGET if is_ext else STATUS_OPTIONS_SQUAD,
                                value=st,
                                clearable=False,
                                style={"fontSize": "12px"},
                            )
                        ),
                        html.Div(
                            html.Button(
                                "Procurar Substituto",
                                id={"type": "planner-find-sub-btn", "pid": pid},
                                n_clicks=0,
                                className="btn-outline-red",
                                title="Busca jogadores de perfil estatístico semelhante para substituir este atleta",
                                **{"data-tooltip": "Encontrar substitutos com perfil estatístico parecido em todas as ligas"},
                            ),
                            style={"textAlign": "right"},
                        ),
                    ],
                    className=f"planner-player-row status-{st}",
                )
            )

        pos_sections.append(
            html.Div(
                [
                    html.Div(
                        [
                            html.H3(
                                [html.Span("/", className="title-slash"), f"{pos_cfg['name']} ({pos_code})"],
                                className="card-title",
                                style={"margin": 0},
                            ),
                            html.Span(
                                f"No elenco planejado: {kept_count}{alert_txt}",
                                className="meta-chip meta-chip-alert" if kept_count == 0 else "meta-chip",
                            ),
                        ],
                        className="planner-pos-header",
                    ),
                    html.Div(
                        player_rows
                        if player_rows
                        else [html.Div("Nenhum jogador nesta posição. Use 'Adicionar Alvo' acima.", style={"fontSize": "12.5px", "color": "#6b7280"})]
                    ),
                ],
                className="planner-pos-section",
            )
        )

    return html.Div(
        [
            club_hero_card if show_club_hero else None,
            toolbar,
            kpis,
            replacement_panel,
            html.Div(pos_sections),
        ]
    )
