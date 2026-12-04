from __future__ import annotations

import pandas as pd
import plotly.express as px
from dash import dcc, html

from analytics.similarity import find_similar_players
from ui.components.formatters import fmt_int, format_currency_eur
from ui.components.links import club_link_btn, league_link_btn, player_link_btn


SCATTER_METRICS = [
    {"label": "Nota Ponderada (GFR)", "value": "nota_ponderada"},
    {"label": "Nota na Liga (Bruta)", "value": "nota_bruta"},
    {"label": "Idade", "value": "idade"},
    {"label": "Gols / 90", "value": "gols_90"},
    {"label": "xG / 90", "value": "xg_90"},
    {"label": "Assistências / 90", "value": "assistencias_90"},
    {"label": "xA / 90", "value": "xa_90"},
    {"label": "Finalizações / 90", "value": "finalizacoes_90"},
    {"label": "Passes Decisivos", "value": "passes_decisivos"},
    {"label": "Passes Certos (%)", "value": "passes_certos_pct"},
    {"label": "Desarmes / jogo", "value": "desarmes_por_jogo"},
    {"label": "Interceptações", "value": "interceptacoes"},
    {"label": "Duelos Aéreos (%)", "value": "duelos_aereos_ganhos_pct"},
    {"label": "Dribles Certos / jogo", "value": "dribles_certos_jogo"},
    {"label": "Valor de Mercado (€)", "value": "valor_mercado_eur"},
]


def render_analises_view(
    cohort_df: pd.DataFrame,
    all_scored_df: pd.DataFrame,
    x_metric: str = "idade",
    y_metric: str = "nota_ponderada",
    sim_target_pid: str | None = None,
    use_weighted: bool = True,
) -> html.Div:
    """Renderiza a Tela 5: Scatter Plot (Quadrantes de Scout) + Buscador de Jogadores Similares."""
    if cohort_df.empty:
        return html.Div("Nenhum jogador encontrado para análise.", className="vascout-card")

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    metric_labels = {m["value"]: m["label"] for m in SCATTER_METRICS}

    plot_df = cohort_df.dropna(subset=[x_metric, y_metric]).copy()
    fig = px.scatter(
        plot_df,
        x=x_metric,
        y=y_metric,
        color="liga_nome",
        hover_name="nome",
        hover_data={
            "clube": True,
            "idade": True,
            "gfr_rating": ":.1f",
            score_col: ":.2f",
            x_metric: ":.2f",
            y_metric: ":.2f",
        },
        text="nome" if len(plot_df) <= 22 else None,
        labels={
            x_metric: metric_labels.get(x_metric, x_metric),
            y_metric: metric_labels.get(y_metric, y_metric),
            "liga_nome": "Liga",
        },
        height=440,
    )
    if len(plot_df) <= 22:
        fig.update_traces(textposition="top center", textfont=dict(size=10, color="#374151"))
    fig.update_traces(marker=dict(size=12, line=dict(width=1.2, color="#ffffff")))

    if not plot_df.empty:
        fig.add_vline(x=float(plot_df[x_metric].mean()), line_dash="dash", line_color="#9ca3af", line_width=1.2)
        fig.add_hline(y=float(plot_df[y_metric].mean()), line_dash="dash", line_color="#9ca3af", line_width=1.2)

    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#fafafa",
        margin=dict(l=40, r=20, t=20, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    scatter_card = html.Div(
        [
            html.Div(
                [
                    html.H3(
                        [html.Span("/", className="title-slash"), "Mapa de Dispersão (Scout Finder)"],
                        className="card-title",
                        style={"margin": 0},
                    ),
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span("Eixo X:", className="filter-label"),
                                    dcc.Dropdown(
                                        id="scatter-x-dd",
                                        options=SCATTER_METRICS,
                                        value=x_metric,
                                        clearable=False,
                                        style={"width": "210px", "fontSize": "12.5px"},
                                    ),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "6px"},
                            ),
                            html.Div(
                                [
                                    html.Span("Eixo Y:", className="filter-label"),
                                    dcc.Dropdown(
                                        id="scatter-y-dd",
                                        options=SCATTER_METRICS,
                                        value=y_metric,
                                        clearable=False,
                                        style={"width": "210px", "fontSize": "12.5px"},
                                    ),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "6px"},
                            ),
                        ],
                        style={"display": "flex", "gap": "14px", "flexWrap": "wrap"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "10px", "marginBottom": "10px"},
            ),
            dcc.Graph(figure=fig, config={"displayModeBar": True}),
        ],
        className="vascout-card",
        style={"marginBottom": "18px"},
    )

    # Buscador de Jogadores Similares (otimizado para 8k+ atletas)
    top_sim_pool = all_scored_df[all_scored_df["minutos_totais"] >= 360]
    if len(top_sim_pool) < 100:
        top_sim_pool = all_scored_df
    top_sim_pool = top_sim_pool.nlargest(300, score_col)
    all_opts = [
        {"label": f"{nome} ({pos} · {clube} · {liga})", "value": pid}
        for pid, nome, pos, clube, liga in zip(
            top_sim_pool["player_id"],
            top_sim_pool["nome"],
            top_sim_pool["posicao"],
            top_sim_pool["clube"],
            top_sim_pool["liga_nome"],
        )
    ]
    if not sim_target_pid or sim_target_pid not in all_scored_df["player_id"].values:
        sim_target_pid = str(cohort_df.iloc[0]["player_id"])

    sim_df = find_similar_players(all_scored_df, target_player_id=sim_target_pid, top_n=10, same_position_only=True)
    sim_rows = [
        html.Tr(
            [
                html.Td(
                    [
                        html.Div(
                            [
                                html.Span(str(r["nome"]), style={"fontWeight": "700"}),
                                player_link_btn(str(r["player_id"]), str(r["posicao"]), f"sim_{idx_s}"),
                            ]
                        ),
                        html.Div(
                            [
                                html.Span(str(r["clube"])),
                                club_link_btn(str(r["clube"]), f"sim_{idx_s}"),
                                html.Span(f" · {r['liga_nome']} (GFR {r['gfr_rating']:.1f})", style={"marginLeft": "4px"}),
                                league_link_btn(str(r["liga_id"]), f"sim_{idx_s}"),
                            ],
                            style={"fontSize": "11px", "color": "#5b6e63", "marginTop": "2px"},
                        ),
                    ]
                ),
                html.Td(fmt_int(r.get("idade"), " anos")),
                html.Td(format_currency_eur(r.get("valor_mercado_eur"))),
                html.Td(str(r.get("fim_contrato", "—"))),
                html.Td(html.Span(f"{r['similaridade_pct']:.1f}%", className="kpi-delta-pos")),
                html.Td(html.Span(f"{r[score_col]:.2f}", className="nota-pill nota-pill-highlight")),
            ]
        )
        for idx_s, (_, r) in enumerate(sim_df.iterrows())
    ]

    sim_card = html.Div(
        [
            html.Div(
                [
                    html.H3(
                        [html.Span("/", className="title-slash"), "Buscador de Jogadores Similares"],
                        className="card-title",
                        style={"margin": 0},
                    ),
                    dcc.Dropdown(
                        id="analises-sim-player-dd",
                        options=all_opts,
                        value=sim_target_pid,
                        clearable=False,
                        style={"width": "380px", "fontSize": "13px"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "10px", "marginBottom": "12px"},
            ),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Jogador"),
                                html.Th("Idade"),
                                html.Th("Valor"),
                                html.Th("Contrato"),
                                html.Th("Similaridade"),
                                html.Th("Nota"),
                            ]
                        )
                    ),
                    html.Tbody(sim_rows),
                ],
                className="mini-comp-table",
            ),
        ],
        className="vascout-card",
    )

    return html.Div([scatter_card, sim_card])
