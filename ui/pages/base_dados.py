from __future__ import annotations

import pandas as pd
from dash import dcc, html

from etl.apifootball_collector import get_apifootball_key
from etl.transfermarkt_enrichment import get_kaggle_token
from ui.components.links import league_link_btn


def render_base_dados_view(
    leagues_df: pd.DataFrame,
    alpha_val: float = 0.35,
    total_players: int = 0,
    source_counts: dict[str, int] | None = None,
    sync_feedback: str = "",
    upload_feedback: str = "",
    api_feedback: str = "",
) -> html.Div:
    """Renderiza a Tela 6: Ranking GFR, Coleta Real (API-Football), Peso Alpha e Import/Export CSV."""
    has_api_key = bool(get_apifootball_key())
    has_kaggle_token = bool(get_kaggle_token())
    src_counts = source_counts or {}
    seed_count = src_counts.get("seed", 0)
    real_count = sum(v for k, v in src_counts.items() if k != "seed")

    league_opts = [
        {"label": f"#{int(r['gfr_rank'])} {r['name']}", "value": r["liga_id"]}
        for _, r in leagues_df.iterrows()
    ]

    league_rows = [
        html.Tr(
            [
                html.Td(f"#{int(r['gfr_rank'])}", style={"fontWeight": "800", "color": "#007A2E"}),
                html.Td(
                    [
                        html.Span(str(r["name"]), style={"fontWeight": "700"}),
                        league_link_btn(str(r["liga_id"]), f"base_{idx_l}"),
                    ]
                ),
                html.Td(str(r.get("country", "—"))),
                html.Td(str(r.get("region", "—"))),
                html.Td(f"{float(r['gfr_rating']):.1f}", style={"fontWeight": "800"}),
                html.Td(f"{float(r['indice_liga']):.4f}"),
                html.Td(str(r.get("updated_at", "—"))[:19], style={"fontSize": "11.5px", "color": "#6b7280"}),
            ]
        )
        for idx_l, (_, r) in enumerate(leagues_df.iterrows())
    ]

    # 1. Card Coleta Real (API-Football + Kaggle Transfermarkt)
    api_status_chip = (
        html.Span("✓ API-Football ativa (.env)", className="kpi-delta-pos")
        if has_api_key
        else html.Span("⚠ Falta API_FOOTBALL_KEY no .env", className="meta-chip meta-chip-alert")
    )
    kaggle_status_chip = (
        html.Span("✓ Kaggle Token ativo (.env)", className="kpi-delta-pos")
        if has_kaggle_token
        else html.Span("⚠ Falta KAGGLE_API_TOKEN no .env", className="meta-chip meta-chip-alert")
    )

    real_data_card = html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.H3(
                                [html.Span("/", className="title-slash"), "Coleta de Dados Reais — API-Football & Transfermarkt (Kaggle)"],
                                className="card-title",
                                style={"margin": 0},
                            ),
                            html.Div(
                                f"Base atual: {real_count} registros reais · {seed_count} registros simulados (seed)",
                                style={"fontSize": "12px", "color": "#5b6e63", "marginTop": "3px"},
                            ),
                        ]
                    ),
                    html.Div([api_status_chip, kaggle_status_chip], style={"display": "flex", "gap": "8px", "flexWrap": "wrap"}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "10px", "marginBottom": "12px"},
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span("Liga para coletar", className="filter-label"),
                            dcc.Dropdown(
                                id="api-collect-league-dd",
                                options=league_opts,
                                value="BRA_1",
                                clearable=False,
                                style={"width": "240px", "fontSize": "13px"},
                            ),
                        ],
                        className="filter-group",
                    ),
                    html.Div(
                        [
                            html.Span("Temporada", className="filter-label"),
                            dcc.Dropdown(
                                id="api-collect-season-dd",
                                options=[
                                    {"label": "2026", "value": "2026"},
                                    {"label": "2025", "value": "2025"},
                                    {"label": "2024", "value": "2024"},
                                ],
                                value="2026",
                                clearable=False,
                                style={"width": "120px", "fontSize": "13px"},
                            ),
                        ],
                        className="filter-group",
                        style={"minWidth": "120px"},
                    ),
                    html.Button(
                        "⬇ Coletar Liga (API-Football)",
                        id="btn-sync-apifootball",
                        n_clicks=0,
                        className="btn-primary",
                        title="Baixa elencos e estatísticas reais da liga escolhida usando API_FOOTBALL_KEY",
                        **{"data-tooltip": "Coleta jogadores reais da liga via API-Football v3 e salva no SQLite"},
                    ),
                    html.Button(
                        "⬇ Transfermarkt (Kaggle)",
                        id="btn-sync-kaggle-tm",
                        n_clicks=0,
                        className="btn-primary",
                        title="Baixa o players.csv atualizado do Kaggle e enriquece Valor, Fim de Contrato, Altura, Pé e Foto",
                        **{"data-tooltip": "Baixa Transfermarkt do Kaggle e atualiza Valor, Contrato, Altura, Pé e Fotos"},
                    ),
                    html.Button(
                        "🗑 Limpar Dados Simulados (Seed)",
                        id="btn-clear-seed",
                        n_clicks=0,
                        className="btn-secondary",
                        title="Remove os registros simulados iniciais após importar dados reais",
                        **{"data-tooltip": "Remove a base simulada de testes mantendo apenas dados reais importados"},
                    ),
                ],
                style={"display": "flex", "alignItems": "flex-end", "gap": "12px", "flexWrap": "wrap"},
            ),
            html.Div(api_feedback, style={"fontSize": "12.5px", "color": "#007A2E", "fontWeight": "700", "marginTop": "10px"})
            if api_feedback
            else None,
        ],
        className="vascout-card",
        style={"marginBottom": "18px"},
    )

    # 2. Card Ranking GFR
    gfr_card = html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.H3(
                                [html.Span("/", className="title-slash"), "Ranking de Ligas — Global Football Rankings (GFR)"],
                                className="card-title",
                                style={"margin": 0},
                            ),
                            html.Div(
                                "Fonte: globalfootballrankings.com/rankings/leagues/men · Base para Nota Ponderada e Nivelamento",
                                style={"fontSize": "12px", "color": "#6b7280", "marginTop": "3px"},
                            ),
                        ]
                    ),
                    html.Button(
                        "↻ Atualizar Ranking GFR (Ao Vivo)",
                        id="btn-sync-gfr-live",
                        n_clicks=0,
                        className="btn-primary",
                        title="Busca as notas mais recentes diretamente de globalfootballrankings.com",
                        **{"data-tooltip": "Conecta ao Global Football Rankings e atualiza os pesos de todas as ligas"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexWrap": "wrap", "gap": "10px", "marginBottom": "12px"},
            ),
            html.Div(sync_feedback, style={"fontSize": "12.5px", "color": "#15803d", "fontWeight": "700", "marginBottom": "10px"})
            if sync_feedback
            else None,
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
                                html.Th("Atualizado em (UTC)"),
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

    # 3. Calibração Alpha
    calibration_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Calibração da Ponderação por Liga (α)"], className="card-title"),
            html.P(
                "Define o peso da força da liga (GFR) sobre a Nota Bruta do jogador. "
                "α = 0.00 ignora a liga; α = 0.35 (padrão) equilibra desempenho individual e nível competitivo.",
                style={"fontSize": "13px", "color": "#4b5563", "marginTop": 0},
            ),
            dcc.Slider(
                id="gfr-alpha-slider",
                min=0.0,
                max=0.70,
                step=0.05,
                value=alpha_val,
                marks={round(i * 0.1, 1): f"{i * 0.1:.1f}" for i in range(8)},
                tooltip={"placement": "bottom", "always_visible": True},
            ),
        ],
        className="vascout-card",
        style={"marginBottom": "18px"},
    )

    # 4. Importação CSV / Transfermarkt & Exportação
    io_card = html.Div(
        [
            html.H3([html.Span("/", className="title-slash"), "Importação CSV / Transfermarkt & Exportação"], className="card-title"),
            html.P(
                f"Total no banco local: {total_players} jogador-temporadas. "
                "Importe planilhas completas (incluindo DESEMPENHO DE CORRIDA) ou o arquivo players.csv do Transfermarkt para enriquecer Valor e Fim de Contrato.",
                style={"fontSize": "13px", "color": "#4b5563", "marginTop": 0},
            ),
            html.Div(
                [
                    dcc.Upload(
                        id="upload-players-csv",
                        children=html.Div(
                            ["Importar Jogadores (CSV/Excel): arraste ou ", html.B("clique aqui")],
                            style={"cursor": "pointer"},
                        ),
                        style={
                            "border": "2px dashed #cbd9d0",
                            "borderRadius": "10px",
                            "padding": "16px 20px",
                            "textAlign": "center",
                            "fontSize": "12.5px",
                            "color": "#2c4035",
                            "flex": "1",
                            "minWidth": "240px",
                        },
                        multiple=False,
                    ),
                    dcc.Upload(
                        id="upload-tm-csv",
                        children=html.Div(
                            ["Enriquecer Contratos/Valores (Transfermarkt CSV): ", html.B("clique aqui")],
                            style={"cursor": "pointer"},
                        ),
                        style={
                            "border": "2px dashed #009739",
                            "borderRadius": "10px",
                            "padding": "16px 20px",
                            "textAlign": "center",
                            "fontSize": "12.5px",
                            "color": "#007A2E",
                            "flex": "1",
                            "minWidth": "240px",
                        },
                        multiple=False,
                    ),
                    html.Button(
                        "⬇ Exportar Base Atual (CSV)",
                        id="btn-export-csv",
                        n_clicks=0,
                        className="btn-secondary",
                        style={"height": "46px"},
                        title="Baixa todos os jogadores da temporada selecionada em formato CSV",
                        **{"data-tooltip": "Exporta a base de jogadores da temporada atual para CSV"},
                    ),
                    dcc.Download(id="download-players-csv"),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "12px", "flexWrap": "wrap"},
            ),
            html.Div(upload_feedback, style={"fontSize": "12.5px", "color": "#007A2E", "fontWeight": "700", "marginTop": "10px"})
            if upload_feedback
            else None,
        ],
        className="vascout-card",
    )

    return html.Div([real_data_card, gfr_card, calibration_card, io_card])
