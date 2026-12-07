from __future__ import annotations

import base64
import io
import json
import tempfile
from pathlib import Path
from typing import Any

import dash
import pandas as pd
from dash import ALL, Input, Output, State, ctx, dcc, html

from analytics.scoring import compute_position_scores
from config.loader import load_leagues_config, load_positions
from db.database import Database
from etl.apifootball_collector import sync_apifootball_league
from etl.apifootball_photos import sync_club_photos_apifootball
from etl.club_league_stats import get_or_fetch_league_club_stats
from etl.club_rankings import get_or_fetch_club_ranking_profile
from etl.csv_importer import import_players_from_csv
from etl.daily_sync import start_daily_sync_background_thread
from etl.espn_collector import fetch_club_last_5_all_competitions
from etl.league_rankings import sync_league_rankings
from etl.pipeline import run_initial_pipeline
from etl.transfermarkt_enrichment import (
    enrich_from_transfermarkt_csv,
    sync_transfermarkt_from_kaggle,
)
from ui.components.tactical_pitch import auto_fill_lineup
from ui.pages.analises import render_analises_view
from ui.pages.base_dados import render_base_dados_view
from ui.pages.clubes import (
    render_club_analytics_view,
    render_club_header_banner,
    render_club_overview_view,
    render_club_squad_stats_view,
    render_clubes_home_view,
)
from ui.pages.comparacao import render_comparacao_view
from ui.pages.ligas import render_ligas_view
from ui.pages.perfil import render_perfil_view
from ui.pages.planilha import render_planilha_view
from ui.pages.planejador import render_planejador_view


# Inicializa banco local, garante cenário padrão e inicia sync automático diário (1x/dia)
db = Database()
if db.get_players_df().empty:
    run_initial_pipeline(db=db, try_live_gfr=True)

if not db.list_squad_plans():
    db.create_squad_plan("Vasco 2027 — Cenário Base", "Vasco da Gama", "4-3-3")

start_daily_sync_background_thread(db)

POSITIONS_CFG = load_positions()
LEAGUES_CFG = load_leagues_config()
POSITION_CODES = list(POSITIONS_CFG.keys())
_SCORED_SEASON_CACHE: dict[tuple[Any, ...], pd.DataFrame] = {}


def _get_cached_season_scored(
    temporada: str,
    alpha_val: float,
    ref_rating: float,
    level_metrics: bool,
    db_ver: int,
) -> pd.DataFrame:
    """Cache em memória dos scores da temporada inteira para navegação instantânea em Clubes/Análises."""
    sync_tag = db.get_sync_meta("last_daily_sync_at") or ""
    key = (str(temporada), round(float(alpha_val), 3), round(float(ref_rating), 2), bool(level_metrics), int(db_ver), sync_tag)
    cached = _SCORED_SEASON_CACHE.get(key)
    if cached is not None:
        return cached
    raw = db.get_players_df(temporada=temporada)
    scored = compute_position_scores(
        raw,
        alpha=alpha_val,
        reference_gfr_rating=ref_rating,
        level_metrics_with_gfr=level_metrics,
    )
    if len(_SCORED_SEASON_CACHE) > 12:
        _SCORED_SEASON_CACHE.clear()
    _SCORED_SEASON_CACHE[key] = scored
    return scored

app = dash.Dash(
    __name__,
    title="BraScout — Scouting & Analytics",
    assets_folder="ui/assets",
    suppress_callback_exceptions=True,
)
server = app.server


def _get_league_options() -> list[dict[str, str]]:
    leagues_df = db.get_leagues_df()
    return [
        {"label": f"#{int(r['gfr_rank'])} {r['name']} ({r['gfr_rating']:.1f})", "value": r["liga_id"]}
        for _, r in leagues_df.iterrows()
    ]


def _get_ref_gfr_rating(ref_liga_id: str) -> float:
    leagues_df = db.get_leagues_df()
    match = leagues_df[leagues_df["liga_id"] == ref_liga_id]
    if not match.empty:
        return float(match.iloc[0]["gfr_rating"])
    return 84.0


def build_layout() -> html.Div:
    league_opts = _get_league_options()
    default_ref = LEAGUES_CFG.get("default_reference_league", "BRA_1")
    default_plan = db.list_squad_plans()[0]

    return html.Div(
        [
            # Stores de estado global
            dcc.Store(id="store-position", data="CT"),
            dcc.Store(id="store-tab", data="planilha"),
            dcc.Store(id="store-selected-player", data="pablo_vegetti"),
            dcc.Store(id="store-shortlist-id", data=None),
            dcc.Store(id="store-category-group", data="resumo"),
            dcc.Store(id="store-shortlist-feedback", data=""),
            dcc.Store(id="store-shortlist-version", data=0),

            # Stores da Comparação H2H
            dcc.Store(id="store-h2h-players", data=["pablo_vegetti", "pedro_raul", "jonathan_calleri"]),
            dcc.Store(id="store-h2h-category", data="resumo"),

            # Stores de Clubes & Planejador de Elenco
            dcc.Store(id="store-planner-club", data=None),
            dcc.Store(id="store-club-subtab", data="overview"),
            dcc.Store(id="store-club-home-filters", data={"search": "", "liga": "ALL", "sort": "world_points", "sort_dir": "desc"}),
            dcc.Store(id="store-club-squad-cat", data="resumo"),
            dcc.Store(id="store-club-show-youth", data=True),
            dcc.Store(id="store-planner-plan-id", data=default_plan["id"]),
            dcc.Store(id="store-planner-version", data=0),
            dcc.Store(id="store-planner-feedback", data=""),
            dcc.Store(id="store-planner-sub-pid", data=None),
            dcc.Store(id="store-planner-sub-filters", data={"max_age": None, "max_val_m": None}),
            dcc.Store(id="store-planner-add-pos", data=None),
            dcc.Store(id="store-pitch-open", data=False),
            dcc.Store(id="store-pitch-formation", data="4-3-3"),
            dcc.Store(id="store-pitch-lineup", data={}),
            dcc.Store(id="store-pitch-slot", data="GL"),
            dcc.Store(id="store-pitch-show-backups", data=True),
            dcc.Input(id="planner-dnd-bridge", type="text", value="", style={"display": "none"}),

            # Stores de Análises
            dcc.Store(id="store-scatter-axes", data={"x": "idade", "y": "nota_ponderada"}),
            dcc.Store(id="store-analises-sim-pid", data="pablo_vegetti"),

            # Stores de Ligas & Histórico de Navegação (Voltar / Avançar)
            dcc.Store(id="store-selected-league", data=None),
            dcc.Store(
                id="store-nav-history",
                data={"stack": [], "idx": -1, "skip_once": False},
            ),
            dcc.Store(id="store-alpha", data=float(LEAGUES_CFG.get("default_alpha", 0.35))),
            dcc.Store(id="store-db-version", data=0),
            dcc.Store(id="store-sync-feedback", data=""),
            dcc.Store(id="store-upload-feedback", data=""),
            dcc.Store(id="store-api-feedback", data=""),

            # TOPBAR
            html.Header(
                [
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Button(
                                        "←",
                                        id="btn-nav-back",
                                        n_clicks=0,
                                        className="history-nav-btn",
                                        disabled=True,
                                        title="Voltar para a página anterior",
                                    ),
                                    html.Button(
                                        "→",
                                        id="btn-nav-forward",
                                        n_clicks=0,
                                        className="history-nav-btn",
                                        disabled=True,
                                        title="Avançar para a próxima página",
                                    ),
                                ],
                                className="history-nav-group",
                            ),
                            html.Img(
                                src="/assets/brascout_logo_dark.jpg",
                                alt="BraScout",
                                className="brascout-logo-img",
                            ),
                        ],
                        className="vascout-brand",
                    ),
                    html.Div(
                        [
                            html.Div(
                                dcc.Checklist(
                                    id="gfr-check-weighted",
                                    options=[{"label": " Nota Ponderada (GFR)", "value": "weighted"}],
                                    value=["weighted"],
                                    inline=True,
                                ),
                                className="gfr-toggle-pill tooltip-bottom",
                                title="Ajusta a nota do jogador pelo nível competitivo da liga no GFR",
                                **{
                                    "data-tooltip": (
                                        "Ajusta a nota do jogador pelo nível competitivo da liga no "
                                        "Global Football Rankings (GFR). Desmarque para ver a nota bruta na liga."
                                    )
                                },
                            ),
                            html.Div(
                                dcc.Checklist(
                                    id="gfr-check-level",
                                    options=[{"label": " Nivelar Métricas (/90)", "value": "level_metrics"}],
                                    value=[],
                                    inline=True,
                                ),
                                className="gfr-toggle-pill tooltip-bottom",
                                title="Equilibra gols, xG, xA e passes para a liga-base escolhida ao lado",
                                **{
                                    "data-tooltip": (
                                        "Projeta métricas volumétricas (/90) para a Liga-Base ao lado usando "
                                        "a razão dos ratings GFR (ex.: comparar Série B com Brasileirão)."
                                    )
                                },
                            ),
                            html.Div(
                                [
                                    html.Span(
                                        "Base GFR:",
                                        className="tooltip-bottom",
                                        style={"fontSize": "11.5px", "color": "#e5f3ea", "fontWeight": "700", "cursor": "help"},
                                        **{
                                            "data-tooltip": (
                                                "Liga de referência usada quando 'Nivelar Métricas (/90)' está ativo."
                                            )
                                        },
                                    ),
                                    dcc.Dropdown(
                                        id="ref-league-dd",
                                        options=league_opts,
                                        value=default_ref,
                                        clearable=False,
                                        style={"width": "225px", "color": "#0f1f17", "fontSize": "12px"},
                                    ),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "8px"},
                            ),
                        ],
                        className="vascout-topbar-controls",
                    ),
                ],
                className="vascout-topbar",
            ),

            # CORPO (SIDEBAR + MAIN)
            html.Div(
                [
                    # SIDEBAR: Módulos no topo (botões principais) + Menu Contextual em baixo
                    html.Aside(
                        [
                            html.Div("Módulos", className="sidebar-section-title"),
                            html.Button(
                                "Planilha",
                                id="nav-planilha",
                                n_clicks=0,
                                className="pos-btn active",
                                title="Tabela completa de jogadores e Listas de Scout",
                            ),
                            html.Button(
                                "Perfil",
                                id="nav-perfil",
                                n_clicks=0,
                                className="pos-btn",
                                title="Raio-X do jogador com radar, evolução e 8 categorias",
                            ),
                            html.Button(
                                "Cara a Cara",
                                id="nav-h2h",
                                n_clicks=0,
                                className="pos-btn",
                                title="Compare 2 ou 3 jogadores lado a lado com destaque automático",
                            ),
                            html.Button(
                                "Clubes",
                                id="nav-planner",
                                n_clicks=0,
                                className="pos-btn",
                                title="Visão geral do clube (escudo, destaques) e Planejador de Elenco",
                            ),
                            html.Button(
                                "Ligas",
                                id="nav-ligas",
                                n_clicks=0,
                                className="pos-btn",
                                title="Ranking GFR, Top 10 Ligas em destaque, tabela, jogos recentes e destaques",
                            ),
                            html.Button(
                                "Análises",
                                id="nav-analises",
                                n_clicks=0,
                                className="pos-btn",
                                title="Mapa de Dispersão (Scout Finder) e Buscador de Similares",
                            ),
                            html.Div(
                                id="contextual-sidebar-menu",
                                style={"display": "flex", "flexDirection": "column", "gap": "5px", "marginTop": "10px"},
                            ),
                        ],
                        className="vascout-sidebar",
                    ),

                    # ÁREA PRINCIPAL
                    html.Main(
                        [
                            # Cabeçalho compacto: Título à esquerda + Controle GFR (α) à direita na mesma linha
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.H1(id="page-main-title"),
                                            html.P(
                                                "Análise, scouting e nivelamento de jogadores pelo Global Football Rankings (GFR)",
                                                className="page-subtitle",
                                            ),
                                        ],
                                        className="page-title-block",
                                    ),
                                    html.Details(
                                        [
                                            html.Summary(
                                                [
                                                    html.Span(id="alpha-pill-label", children="α 0.35"),
                                                    html.Span("▾", className="alpha-caret"),
                                                ],
                                                className="alpha-summary tooltip-bottom",
                                                **{
                                                    "data-tooltip": "Define quanto a força da liga no GFR pesa sobre a Nota Bruta dos jogadores (padrão α = 0.35)."
                                                },
                                            ),
                                            html.Div(
                                                [
                                                    html.Div(
                                                        id="active-gfr-badge",
                                                        style={"fontSize": "11.5px", "color": "#007A2E", "fontWeight": "800", "marginBottom": "4px"},
                                                    ),
                                                    html.Div(
                                                        "Define quanto a força da liga no GFR pesa sobre a Nota Bruta dos jogadores (padrão α = 0.35).",
                                                        style={"fontSize": "11px", "color": "#5b6e63", "lineHeight": "1.35", "marginBottom": "10px"},
                                                    ),
                                                    html.Div(
                                                        dcc.Slider(
                                                            id="gfr-alpha-slider",
                                                            min=0.0,
                                                            max=0.70,
                                                            step=0.05,
                                                            value=float(LEAGUES_CFG.get("default_alpha", 0.35)),
                                                            marks={0.0: "0.0", 0.35: "0.35", 0.7: "0.7"},
                                                            updatemode="mouseup",
                                                        ),
                                                        className="alpha-slider-wrap",
                                                    ),
                                                    html.Div(
                                                        html.Button(
                                                            "↺ Padrão (0.35)",
                                                            id="btn-reset-alpha",
                                                            n_clicks=0,
                                                            className="alpha-reset-btn",
                                                            title="Redefinir peso da liga para o padrão (α = 0.35)",
                                                        ),
                                                        style={"display": "flex", "justifyContent": "flex-end", "marginTop": "10px"},
                                                    ),
                                                ],
                                                className="alpha-popover",
                                            ),
                                        ],
                                        className="alpha-dropdown",
                                    ),
                                ],
                                className="page-header",
                                style={"alignItems": "center", "marginBottom": "12px", "paddingBottom": "10px", "borderBottom": "1px solid #dce5df"},
                            ),

                            # Filtros exclusivos da aba Planilha
                            html.Div(
                                [
                                    html.Div(
                                        [
                                            html.Span("Posição", className="filter-label"),
                                            dcc.Dropdown(
                                                id="position-dd",
                                                options=[
                                                    {"label": f"{cfg['name']} ({code})", "value": code}
                                                    for code, cfg in POSITIONS_CFG.items()
                                                ],
                                                value="CT",
                                                clearable=False,
                                                style={"width": "185px", "fontSize": "13px"},
                                            ),
                                        ],
                                        className="filter-group",
                                    ),
                                    html.Div(
                                        [
                                            html.Span("Temporada", className="filter-label"),
                                            dcc.Dropdown(
                                                id="season-dd",
                                                options=[
                                                    {"label": "Temporada 2026", "value": "2026"},
                                                    {"label": "Temporada 2025", "value": "2025"},
                                                    {"label": "Temporada 2024", "value": "2024"},
                                                ],
                                                value="2026",
                                                clearable=False,
                                                style={"width": "155px", "fontSize": "13px"},
                                            ),
                                        ],
                                        className="filter-group",
                                        style={"minWidth": "155px"},
                                    ),
                                    html.Div(
                                        [
                                            html.Span("Competições", className="filter-label"),
                                            dcc.Dropdown(
                                                id="leagues-filter-dd",
                                                options=league_opts,
                                                value=[],
                                                multi=True,
                                                placeholder="Todas as competições",
                                                style={"width": "240px", "fontSize": "13px"},
                                            ),
                                        ],
                                        className="filter-group",
                                        style={"minWidth": "240px"},
                                    ),
                                    html.Div(
                                        [
                                            html.Span(
                                                "Min. jogados ≥",
                                                className="filter-label tooltip-bottom",
                                                style={"cursor": "help"},
                                                **{"data-tooltip": "Filtra jogadores com menos minutos em campo para evitar distorções nos cálculos /90"},
                                            ),
                                            dcc.Input(
                                                id="min-minutes-input",
                                                type="number",
                                                value=450,
                                                min=0,
                                                step=90,
                                                className="vascout-input",
                                                style={"width": "105px", "height": "36px"},
                                            ),
                                        ],
                                        className="filter-group",
                                        style={"minWidth": "105px"},
                                    ),
                                ],
                                id="planilha-top-filters",
                                className="filters-row",
                                style={"marginBottom": "14px"},
                            ),

                            # Conteúdo dinâmico da tela ativa
                            html.Div(id="main-content-container"),
                        ],
                        className="vascout-main",
                    ),
                ],
                className="vascout-shell",
            ),
        ]
    )


app.layout = build_layout()


# ---------- CALLBACKS DE NAVEGAÇÃO (SEMPRE NO DOM) ----------

@app.callback(
    Output("contextual-sidebar-menu", "children"),
    Input("store-tab", "data"),
    Input("store-position", "data"),
    Input("store-planner-club", "data"),
    Input("store-club-subtab", "data"),
    Input("store-db-version", "data"),
)
def render_contextual_sidebar(
    tab: str, active_pos: str, active_club: str | None, club_subtab: str, _db_ver: int
) -> list[Any]:
    """Renderiza o menu inferior da sidebar conforme o módulo selecionado."""
    if tab == "planner":
        # Na página inicial de Clubes (nenhum clube aberto): SEM menu lateral extra
        if not active_club:
            return []
        club_tabs = [
            ("overview", "Visão Geral"),
            ("elenco", "Elenco"),
            ("planejador", "Planejador"),
            ("analises", "Análises"),
        ]
        return [
            html.Div(active_club[:18], className="sidebar-section-title", title=active_club),
            *[
                html.Button(
                    label,
                    id={"type": "club-subtab-btn", "subtab": key},
                    n_clicks=0,
                    className="nav-btn active" if key == club_subtab else "nav-btn",
                )
                for key, label in club_tabs
            ],
            html.Button(
                "← Todos Clubes",
                id="sidebar-back-clubs",
                n_clicks=0,
                className="nav-btn",
                style={"marginTop": "8px", "color": "#7ea18c"},
            ),
        ]

    if tab in ("base", "ligas"):
        leagues_df = db.get_leagues_df().sort_values("gfr_rank", ascending=True).head(10)
        return [
            html.Div("Top 10 Ligas (GFR)", className="sidebar-section-title"),
            *[
                html.Button(
                    f"#{int(r['gfr_rank'])} {r['name']}",
                    id={"type": "sidebar-league-btn", "liga": str(r["liga_id"])},
                    n_clicks=0,
                    className="nav-btn",
                    title=f"Abrir página da liga {r['name']} (GFR {r['gfr_rating']:.1f})",
                )
                for _, r in leagues_df.iterrows()
            ],
        ]

    # Padrão para Planilha, Perfil, Comp. H2H e Análises: Posições no menu inferior
    return [
        html.Div("Posições", className="sidebar-section-title"),
        *[
            html.Button(
                f"{code} · {POSITIONS_CFG[code]['singular']}",
                id={"type": "pos-btn", "code": code},
                n_clicks=0,
                className="nav-btn active" if code == active_pos else "nav-btn",
                title=f"Filtrar por {POSITIONS_CFG[code]['name']} ({code})",
            )
            for code in POSITION_CODES
        ],
    ]


@app.callback(
    Output("store-position", "data"),
    Output("position-dd", "value"),
    Input({"type": "pos-btn", "code": ALL}, "n_clicks"),
    Input("position-dd", "value"),
    State("store-position", "data"),
    prevent_initial_call=True,
)
def sync_position(btn_clicks: list[int], dd_value: str, current_pos: str) -> tuple[str, str]:
    triggered = ctx.triggered_id
    if isinstance(triggered, dict) and triggered.get("type") == "pos-btn":
        if not btn_clicks or not any(c and c > 0 for c in btn_clicks):
            return dash.no_update, dash.no_update
        new_pos = str(triggered["code"])
        return new_pos, new_pos
    if triggered == "position-dd" and dd_value:
        return dd_value, dd_value
    return current_pos, current_pos


@app.callback(
    Output("store-club-subtab", "data", allow_duplicate=True),
    Input({"type": "club-subtab-btn", "subtab": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_club_subtab(clicks: list[int]) -> Any:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "club-subtab-btn":
        return str(trig["subtab"])
    return dash.no_update


@app.callback(
    Output("store-planner-club", "data", allow_duplicate=True),
    Output("store-planner-plan-id", "data", allow_duplicate=True),
    Output("store-club-subtab", "data", allow_duplicate=True),
    Input({"type": "club-card-btn", "club": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def open_club_from_home_card(clicks: list[int]) -> tuple[Any, Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "club-card-btn":
        club = str(trig["club"])
        plans = db.list_squad_plans()
        match = next((p for p in plans if p["club"] == club), None)
        plan_id = int(match["id"]) if match else db.create_squad_plan(f"{club} 2027 — Base", club)
        return club, plan_id, "overview"
    return dash.no_update, dash.no_update, dash.no_update


@app.callback(
    Output("store-planner-club", "data", allow_duplicate=True),
    Input("btn-back-to-clubs-home", "n_clicks"),
    prevent_initial_call=True,
)
def back_to_clubs_home(n_clicks: int) -> Any:
    if n_clicks and n_clicks > 0:
        return None
    return dash.no_update


@app.callback(
    Output("store-planner-club", "data", allow_duplicate=True),
    Input("sidebar-back-clubs", "n_clicks"),
    prevent_initial_call=True,
)
def sidebar_back_to_clubs_home(n_clicks: int) -> Any:
    if n_clicks and n_clicks > 0:
        return None
    return dash.no_update


@app.callback(
    Output("store-club-home-filters", "data"),
    Input("clubs-home-search", "value"),
    Input("clubs-home-league-dd", "value"),
    State("store-club-home-filters", "data"),
    prevent_initial_call=True,
)
def update_clubs_home_filters(search: str | None, liga: str | None, cur: dict[str, str] | None) -> dict[str, str]:
    base = dict(cur or {})
    return {
        "search": search or "",
        "liga": liga or "ALL",
        "sort": base.get("sort", "world_points"),
        "sort_dir": base.get("sort_dir", "desc"),
    }


@app.callback(
    Output("store-club-home-filters", "data", allow_duplicate=True),
    Input({"type": "club-list-sort-btn", "col": ALL}, "n_clicks"),
    State("store-club-home-filters", "data"),
    prevent_initial_call=True,
)
def sort_clubs_home_table(clicks: list[int | None], cur: dict[str, str] | None):
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if not isinstance(trig, dict) or not trig.get("col"):
        return dash.no_update
    col = str(trig["col"])
    base = dict(cur or {"search": "", "liga": "ALL", "sort": "world_points", "sort_dir": "desc"})
    cur_col = base.get("sort", "world_points")
    cur_dir = base.get("sort_dir", "desc")
    if cur_col == col:
        new_dir = "asc" if cur_dir == "desc" else "desc"
    else:
        new_dir = "asc" if col in ("world_rank", "clube", "liga_nome", "idade_media") else "desc"
    base["sort"] = col
    base["sort_dir"] = new_dir
    return base


@app.callback(
    Output("store-club-squad-cat", "data"),
    Input("club-squad-cat-dd", "value"),
    prevent_initial_call=True,
)
def update_club_squad_cat(val: str | None) -> str:
    return val or "resumo"


@app.callback(
    Output("store-club-show-youth", "data"),
    Input("btn-toggle-club-youth", "n_clicks"),
    State("store-club-show-youth", "data"),
    prevent_initial_call=True,
)
def toggle_club_youth(n_clicks: int, cur_show: bool) -> Any:
    if n_clicks and n_clicks > 0:
        return not bool(cur_show)
    return dash.no_update


@app.callback(
    Output("store-planner-feedback", "data", allow_duplicate=True),
    Output("store-planner-version", "data", allow_duplicate=True),
    Input("planner-dnd-bridge", "value"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def handle_planner_drag_drop(raw_val: str | None, plan_id: int, version: int) -> tuple[Any, Any]:
    if not raw_val:
        return dash.no_update, dash.no_update
    try:
        payload = json.loads(raw_val)
        pid = str(payload.get("pid") or "")
        pos = str(payload.get("pos") or "")
        if pid and pos in POSITIONS_CFG:
            db.set_squad_plan_custom_pos(plan_id, pid, pos)
            return f"Jogador movido para {POSITIONS_CFG[pos]['name']} ({pos})!", version + 1
    except Exception:
        pass
    return dash.no_update, dash.no_update


@app.callback(
    Output("store-planner-feedback", "data", allow_duplicate=True),
    Output("store-planner-version", "data", allow_duplicate=True),
    Output("store-pitch-lineup", "data", allow_duplicate=True),
    Input("btn-reset-planner", "n_clicks"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def reset_planner_scenario(n_clicks: int, plan_id: int, version: int) -> tuple[Any, Any, Any]:
    if not n_clicks or n_clicks <= 0:
        return dash.no_update, dash.no_update, dash.no_update
    db.reset_squad_plan(plan_id)
    return "Planejamento resetado para o elenco original!", version + 1, {}


@app.callback(
    Output("store-pitch-open", "data"),
    Input("btn-toggle-pitch", "n_clicks"),
    State("store-pitch-open", "data"),
    prevent_initial_call=True,
)
def toggle_tactical_pitch(n_clicks: int, is_open: bool) -> Any:
    if n_clicks and n_clicks > 0:
        return not bool(is_open)
    return dash.no_update


@app.callback(
    Output("store-pitch-formation", "data"),
    Output("store-pitch-lineup", "data", allow_duplicate=True),
    Input({"type": "pitch-formation-btn", "fmt": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def change_pitch_formation(clicks: list[int]) -> tuple[Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "pitch-formation-btn":
        return str(trig["fmt"]), {}
    return dash.no_update, dash.no_update


@app.callback(
    Output("store-planner-add-pos", "data"),
    Output("store-planner-feedback", "data", allow_duplicate=True),
    Input({"type": "planner-add-blank-card", "pos": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def filter_add_dropdown_by_blank_card(clicks: list[int]) -> tuple[Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "planner-add-blank-card":
        pos = str(trig["pos"])
        return pos, f"Busca de reforços filtrada para {POSITIONS_CFG[pos]['name']} ({pos}) — escolha o jogador no topo e clique em '+ Adicionar Alvo'."
    return dash.no_update, dash.no_update


@app.callback(
    Output("store-pitch-lineup", "data", allow_duplicate=True),
    Input("btn-pitch-autofill", "n_clicks"),
    Input("btn-pitch-clear", "n_clicks"),
    State("store-pitch-lineup", "data"),
    State("store-pitch-formation", "data"),
    State("store-planner-club", "data"),
    State("store-planner-plan-id", "data"),
    State("season-dd", "value"),
    State("store-alpha", "data"),
    State("ref-league-dd", "value"),
    State("gfr-check-weighted", "value"),
    State("gfr-check-level", "value"),
    State("store-db-version", "data"),
    prevent_initial_call=True,
)
def autofill_or_clear_pitch(
    auto_clicks: int,
    clear_clicks: int,
    cur_lineup: dict[str, list[str]] | None,
    formation: str,
    club: str | None,
    plan_id: int,
    temporada: str,
    alpha_val: float,
    ref_liga_id: str,
    w_chk: list[str] | None,
    lvl_chk: list[str] | None,
    db_ver: int,
) -> Any:
    trig = ctx.triggered_id
    if trig == "btn-pitch-clear" and clear_clicks and clear_clicks > 0:
        try:
            db.save_squad_plan_lineup(plan_id, formation or "4-3-3", "{}")
        except Exception:
            pass
        return {}

    if trig == "btn-pitch-autofill" and auto_clicks and auto_clicks > 0 and club:
        use_w = "weighted" in (w_chk or [])
        lvl = "level_metrics" in (lvl_chk or [])
        score_col = "nota_ponderada" if use_w else "nota_bruta"
        all_scored = _get_cached_season_scored(temporada, alpha_val, _get_ref_gfr_rating(ref_liga_id), lvl, db_ver)
        items_list = db.get_squad_plan_items(plan_id)
        plan_items_map = {str(i["player_id"]): str(i["status"]) for i in items_list}
        pos_overrides_map = {str(i["player_id"]): str(i["custom_pos"]) for i in items_list if i.get("custom_pos")}

        club_df = all_scored[all_scored["clube"] == club].copy()
        club_pids = set(club_df["player_id"].values)
        ext_pids = [pid for pid, st in plan_items_map.items() if st == "Alvo" and pid not in club_pids]
        ext_df = all_scored[all_scored["player_id"].isin(ext_pids)].copy()

        rows = []
        for _, r in club_df.iterrows():
            pid = str(r["player_id"])
            st = plan_items_map.get(pid, "Fica")
            if st in ("Fica", "Renova", "Alvo"):
                rec = r.to_dict()
                rec["effective_pos"] = pos_overrides_map.get(pid) or str(r["posicao"])
                rows.append(rec)
        for _, r in ext_df.iterrows():
            pid = str(r["player_id"])
            rec = r.to_dict()
            rec["effective_pos"] = pos_overrides_map.get(pid) or str(r["posicao"])
            rows.append(rec)

        planned_df = pd.DataFrame(rows)
        filled = auto_fill_lineup(
            planned_df,
            formation=formation or "4-3-3",
            score_col=score_col,
            existing_lineup=cur_lineup or {},
        )
        try:
            db.save_squad_plan_lineup(plan_id, formation or "4-3-3", json.dumps(filled))
        except Exception:
            pass
        return filled

    return dash.no_update


@app.callback(
    Output("store-pitch-slot", "data"),
    Input({"type": "pitch-slot-btn", "slot": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_pitch_slot(clicks: list[int]) -> Any:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "pitch-slot-btn":
        return str(trig["slot"])
    return dash.no_update


@app.callback(
    Output("store-pitch-lineup", "data", allow_duplicate=True),
    Input("pitch-slot-starter-dd", "value"),
    Input("pitch-slot-sub1-dd", "value"),
    Input("pitch-slot-sub2-dd", "value"),
    State("store-pitch-slot", "data"),
    State("store-pitch-lineup", "data"),
    State("store-pitch-formation", "data"),
    State("store-planner-plan-id", "data"),
    prevent_initial_call=True,
)
def update_pitch_slot_players(
    starter: str | None,
    sub1: str | None,
    sub2: str | None,
    slot_id: str,
    cur_lineup: dict[str, list[str]] | None,
    formation: str,
    plan_id: int,
) -> Any:
    updated = dict(cur_lineup or {})
    chosen = [p for p in (starter, sub1, sub2) if p]
    updated[slot_id] = chosen
    try:
        db.save_squad_plan_lineup(plan_id, formation, json.dumps(updated))
    except Exception:
        pass
    return updated


@app.callback(
    Output("store-pitch-show-backups", "data"),
    Input("pitch-show-backups-chk", "value"),
    prevent_initial_call=True,
)
def toggle_pitch_backups(vals: list[str] | None) -> bool:
    return "show" in (vals or [])


@app.callback(
    Output("store-selected-player", "data", allow_duplicate=True),
    Output("store-position", "data", allow_duplicate=True),
    Output("position-dd", "value", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input("club-squad-ag-grid", "cellRendererData"),
    prevent_initial_call=True,
)
def navigate_from_club_squad_grid(cell_data: dict[str, Any] | None) -> tuple[Any, ...]:
    no = dash.no_update
    if not cell_data or not isinstance(cell_data, dict):
        return no, no, no, no
    payload = cell_data.get("value") or {}
    if payload.get("pid"):
        pos = str(payload.get("pos") or "CT")
        return str(payload["pid"]), pos, pos, "perfil"
    return no, no, no, no


@app.callback(
    Output("store-selected-league", "data", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input({"type": "sidebar-league-btn", "liga": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_league_from_sidebar(clicks: list[int]) -> tuple[Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "sidebar-league-btn":
        return str(trig["liga"]), "ligas"
    return dash.no_update, dash.no_update


@app.callback(
    Output("store-selected-league", "data", allow_duplicate=True),
    Input("league-page-dd", "value"),
    prevent_initial_call=True,
)
def select_league_from_page_dd(liga_id: str | None) -> Any:
    return liga_id or dash.no_update


@app.callback(
    Output("store-selected-league", "data", allow_duplicate=True),
    Input({"type": "league-card-btn", "liga": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def select_league_from_top10_card(clicks: list[int]) -> Any:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "league-card-btn":
        return str(trig["liga"])
    return dash.no_update


@app.callback(
    Output("store-selected-league", "data", allow_duplicate=True),
    Input("btn-back-to-league-ranking", "n_clicks"),
    prevent_initial_call=True,
)
def back_to_league_ranking(n_clicks: int) -> Any:
    if n_clicks and n_clicks > 0:
        return None
    return dash.no_update


@app.callback(
    Output("store-tab", "data"),
    Output("store-selected-league", "data", allow_duplicate=True),
    Output("store-planner-club", "data", allow_duplicate=True),
    Input("nav-planilha", "n_clicks"),
    Input("nav-perfil", "n_clicks"),
    Input("nav-h2h", "n_clicks"),
    Input("nav-planner", "n_clicks"),
    Input("nav-ligas", "n_clicks"),
    Input("nav-analises", "n_clicks"),
    State("store-tab", "data"),
    prevent_initial_call=True,
)
def switch_tab(
    _np: int, _npf: int, _nh: int, _npl: int, _nl: int, _na: int, current_tab: str
) -> tuple[str, Any, Any]:
    trig = ctx.triggered_id
    mapping = {
        "nav-planilha": "planilha",
        "nav-perfil": "perfil",
        "nav-h2h": "h2h",
        "nav-planner": "planner",
        "nav-ligas": "ligas",
        "nav-analises": "analises",
    }
    new_tab = mapping.get(str(trig), current_tab)
    if trig == "nav-ligas":
        return "ligas", None, dash.no_update
    if trig == "nav-planner":
        return "planner", dash.no_update, None
    return new_tab, dash.no_update, dash.no_update


@app.callback(
    Output("store-tab", "data", allow_duplicate=True),
    Input("btn-open-selected-profile", "n_clicks"),
    prevent_initial_call=True,
)
def open_selected_profile(n_clicks: int) -> str:
    if n_clicks and n_clicks > 0:
        return "perfil"
    return dash.no_update


@app.callback(
    Output("nav-planilha", "className"),
    Output("nav-perfil", "className"),
    Output("nav-h2h", "className"),
    Output("nav-planner", "className"),
    Output("nav-ligas", "className"),
    Output("nav-analises", "className"),
    Output("planilha-top-filters", "style"),
    Input("store-tab", "data"),
)
def update_tab_classes(tab: str) -> tuple[Any, ...]:
    filters_style = {"display": "flex", "marginBottom": "14px"} if tab == "planilha" else {"display": "none"}
    return (
        "pos-btn active" if tab == "planilha" else "pos-btn",
        "pos-btn active" if tab == "perfil" else "pos-btn",
        "pos-btn active" if tab == "h2h" else "pos-btn",
        "pos-btn active" if tab == "planner" else "pos-btn",
        "pos-btn active" if tab == "ligas" else "pos-btn",
        "pos-btn active" if tab == "analises" else "pos-btn",
        filters_style,
    )


# ---------- HISTÓRICO VOLTAR (←) E AVANÇAR (→) ----------

@app.callback(
    Output("store-nav-history", "data"),
    Output("btn-nav-back", "disabled"),
    Output("btn-nav-forward", "disabled"),
    Input("store-tab", "data"),
    Input("store-position", "data"),
    Input("store-selected-player", "data"),
    Input("store-planner-club", "data"),
    Input("store-selected-league", "data"),
    State("store-nav-history", "data"),
)
def record_navigation_history(
    tab: str, pos: str, pid: str | None, club: str, liga: str | None, hist: dict[str, Any] | None
) -> tuple[dict[str, Any], bool, bool]:
    state_now = {"tab": tab, "pos": pos, "pid": pid, "club": club, "liga": liga}
    if not hist or not hist.get("stack"):
        return {"stack": [state_now], "idx": 0, "skip_once": False}, True, True

    stack = list(hist["stack"])
    idx = int(hist.get("idx", len(stack) - 1))

    # Se acabou de voltar/avançar, apenas limpa a flag sem truncar o histórico futuro
    if hist.get("skip_once"):
        can_back = idx > 0
        can_forward = idx < len(stack) - 1
        return {"stack": stack, "idx": idx, "skip_once": False}, (not can_back), (not can_forward)

    current_entry = stack[idx] if 0 <= idx < len(stack) else None
    if current_entry != state_now:
        stack = stack[: idx + 1]
        stack.append(state_now)
        if len(stack) > 40:
            stack = stack[-40:]
        idx = len(stack) - 1

    can_back = idx > 0
    can_forward = idx < len(stack) - 1
    return {"stack": stack, "idx": idx, "skip_once": False}, (not can_back), (not can_forward)


@app.callback(
    Output("store-nav-history", "data", allow_duplicate=True),
    Output("btn-nav-back", "disabled", allow_duplicate=True),
    Output("btn-nav-forward", "disabled", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Output("store-position", "data", allow_duplicate=True),
    Output("position-dd", "value", allow_duplicate=True),
    Output("store-selected-player", "data", allow_duplicate=True),
    Output("store-planner-club", "data", allow_duplicate=True),
    Output("store-selected-league", "data", allow_duplicate=True),
    Input("btn-nav-back", "n_clicks"),
    Input("btn-nav-forward", "n_clicks"),
    State("store-nav-history", "data"),
    prevent_initial_call=True,
)
def step_navigation_history(_back: int, _fwd: int, hist: dict[str, Any] | None) -> tuple[Any, ...]:
    no = dash.no_update
    if not hist or not hist.get("stack"):
        return no, no, no, no, no, no, no, no, no

    stack = list(hist["stack"])
    idx = int(hist.get("idx", 0))
    trig = ctx.triggered_id

    if trig == "btn-nav-back" and idx > 0:
        idx -= 1
    elif trig == "btn-nav-forward" and idx < len(stack) - 1:
        idx += 1
    else:
        return no, no, no, no, no, no, no, no, no

    target = stack[idx]
    can_back = idx > 0
    can_forward = idx < len(stack) - 1
    return (
        {"stack": stack, "idx": idx, "skip_once": True},
        (not can_back),
        (not can_forward),
        target["tab"],
        target["pos"],
        target["pos"],
        target["pid"],
        target["club"],
        target["liga"],
    )


# ---------- CALLBACK DOS BOTÕES ↗ DENTRO DAS CÉLULAS DA PLANILHA (AG GRID) ----------

@app.callback(
    Output("store-selected-player", "data", allow_duplicate=True),
    Output("store-position", "data", allow_duplicate=True),
    Output("position-dd", "value", allow_duplicate=True),
    Output("store-planner-club", "data", allow_duplicate=True),
    Output("store-planner-plan-id", "data", allow_duplicate=True),
    Output("store-selected-league", "data", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input("players-ag-grid", "cellRendererData"),
    prevent_initial_call=True,
)
def navigate_from_grid_cell_link(cell_data: dict[str, Any] | None) -> tuple[Any, ...]:
    no = dash.no_update
    if not cell_data or not isinstance(cell_data, dict):
        return no, no, no, no, no, no, no
    payload = cell_data.get("value") or {}
    kind = payload.get("kind")

    if kind == "player" and payload.get("pid"):
        pos = str(payload.get("pos") or "CT")
        return str(payload["pid"]), pos, pos, no, no, no, "perfil"

    if kind == "club" and payload.get("club"):
        club = str(payload["club"])
        plans = db.list_squad_plans()
        match = next((p for p in plans if p["club"] == club), None)
        plan_id = int(match["id"]) if match else db.create_squad_plan(f"{club} 2027 — Base", club)
        return no, no, no, club, plan_id, no, "planner"

    if kind == "league" and payload.get("liga_id"):
        return no, no, no, no, no, str(payload["liga_id"]), "ligas"

    return no, no, no, no, no, no, no


# ---------- CALLBACKS DOS BOTÕES DE LINK DIAGONAL (↗) ----------

@app.callback(
    Output("store-selected-player", "data", allow_duplicate=True),
    Output("store-position", "data", allow_duplicate=True),
    Output("position-dd", "value", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input({"type": "go-player-btn", "pid": ALL, "pos": ALL, "ctx": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def navigate_to_player(clicks: list[int]) -> tuple[Any, Any, Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update, dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "go-player-btn":
        pid = str(trig["pid"])
        pos = str(trig["pos"])
        return pid, pos, pos, "perfil"
    return dash.no_update, dash.no_update, dash.no_update, dash.no_update


@app.callback(
    Output("store-planner-club", "data", allow_duplicate=True),
    Output("store-planner-plan-id", "data", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input({"type": "go-club-btn", "club": ALL, "ctx": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def navigate_to_club(clicks: list[int]) -> tuple[Any, Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "go-club-btn":
        club = str(trig["club"])
        plans = db.list_squad_plans()
        match = next((p for p in plans if p["club"] == club), None)
        plan_id = int(match["id"]) if match else db.create_squad_plan(f"{club} 2027 — Base", club)
        return club, plan_id, "planner"
    return dash.no_update, dash.no_update, dash.no_update


@app.callback(
    Output("store-selected-league", "data", allow_duplicate=True),
    Output("store-tab", "data", allow_duplicate=True),
    Input({"type": "go-league-btn", "liga": ALL, "ctx": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def navigate_to_league(clicks: list[int]) -> tuple[Any, Any]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "go-league-btn":
        return str(trig["liga"]), "ligas"
    return dash.no_update, dash.no_update


# ---------- CALLBACKS DE PLANILHA & PERFIL ----------

@app.callback(
    Output("store-selected-player", "data"),
    Input("players-ag-grid", "selectedRows"),
    State("store-selected-player", "data"),
    prevent_initial_call=True,
)
def capture_grid_selection(selected_rows: list[dict[str, Any]] | None, current_pid: str) -> str:
    if selected_rows and "player_id" in selected_rows[0]:
        return str(selected_rows[0]["player_id"])
    return current_pid


@app.callback(
    Output("store-selected-player", "data", allow_duplicate=True),
    Input("profile-player-dd", "value"),
    prevent_initial_call=True,
)
def capture_profile_dropdown(player_id: str | None) -> str:
    return player_id or dash.no_update


@app.callback(
    Output("store-category-group", "data"),
    Input("planilha-category-dd", "value"),
    prevent_initial_call=True,
)
def update_category_group(cat_val: str) -> str:
    return cat_val or "resumo"


@app.callback(
    Output("store-shortlist-id", "data"),
    Output("store-shortlist-feedback", "data"),
    Output("store-shortlist-version", "data"),
    Input("shortlist-filter-dd", "value"),
    Input("btn-create-shortlist", "n_clicks"),
    Input("btn-add-to-shortlist", "n_clicks"),
    Input("btn-remove-from-shortlist", "n_clicks"),
    Input("btn-delete-shortlist", "n_clicks"),
    State("new-shortlist-name", "value"),
    State("store-selected-player", "data"),
    State("store-shortlist-id", "data"),
    State("store-shortlist-version", "data"),
    prevent_initial_call=True,
)
def manage_shortlists(
    dd_val: str | None,
    _create_clicks: int,
    _add_clicks: int,
    _remove_clicks: int,
    _delete_clicks: int,
    new_name: str | None,
    selected_pid: str | None,
    current_sl_id: int | None,
    version: int,
) -> tuple[int | None, str, int]:
    trig = ctx.triggered_id
    if trig == "shortlist-filter-dd":
        if not dd_val or dd_val == "ALL":
            return None, "", version
        return int(dd_val), "", version
    if trig == "btn-create-shortlist":
        if not new_name or not new_name.strip():
            return current_sl_id, "Digite um nome para criar a lista.", version
        try:
            sl_id = db.create_shortlist(new_name.strip())
            return sl_id, f"Lista '{new_name.strip()}' criada!", version + 1
        except Exception:
            return current_sl_id, "Já existe uma lista com esse nome.", version
    if trig == "btn-add-to-shortlist":
        if not current_sl_id:
            return current_sl_id, "Selecione ou crie uma lista antes de adicionar jogadores.", version
        if not selected_pid:
            return current_sl_id, "Clique em um jogador na tabela primeiro.", version
        db.add_player_to_shortlist(current_sl_id, selected_pid)
        return current_sl_id, "Jogador adicionado à lista!", version + 1
    if trig == "btn-remove-from-shortlist":
        if not current_sl_id:
            return current_sl_id, "Selecione uma lista para remover jogadores.", version
        if not selected_pid:
            return current_sl_id, "Clique em um jogador na tabela primeiro.", version
        db.remove_player_from_shortlist(current_sl_id, selected_pid)
        return current_sl_id, "Jogador removido da lista!", version + 1
    if trig == "btn-delete-shortlist":
        if not current_sl_id:
            return current_sl_id, "Selecione uma lista para excluir.", version
        db.delete_shortlist(current_sl_id)
        return None, "Lista excluída com sucesso.", version + 1
    return current_sl_id, "", version


# ---------- CALLBACKS DE COMPARAÇÃO H2H ----------

@app.callback(
    Output("store-h2h-players", "data"),
    Input("h2h-player-1-dd", "value"),
    Input("h2h-player-2-dd", "value"),
    Input("h2h-player-3-dd", "value"),
    prevent_initial_call=True,
)
def update_h2h_players(p1: str | None, p2: str | None, p3: str | None) -> list[str | None]:
    return [p1, p2, p3]


@app.callback(
    Output("store-h2h-category", "data"),
    Input("h2h-category-dd", "value"),
    prevent_initial_call=True,
)
def update_h2h_category(cat: str | None) -> str:
    return cat or "resumo"


# ---------- CALLBACKS DO PLANEJADOR DE ELENCO ----------

@app.callback(
    Output("store-planner-feedback", "data"),
    Output("store-planner-version", "data"),
    Input("btn-planner-add-target", "n_clicks"),
    State("planner-add-player-dd", "value"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def manage_planner_add_target(
    n_clicks: int,
    target_pid: str | None,
    cur_plan_id: int,
    version: int,
) -> tuple[Any, Any]:
    if not n_clicks or n_clicks <= 0:
        return dash.no_update, dash.no_update
    if not target_pid:
        return "Selecione um jogador para adicionar como alvo.", version
    db.set_squad_plan_item(cur_plan_id, target_pid, "Alvo")
    return "Reforço adicionado ao planejador!", version + 1


@app.callback(
    Output("store-planner-version", "data", allow_duplicate=True),
    Input({"type": "planner-status-dd", "pid": ALL}, "value"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def update_planner_player_status(_values: list[str], plan_id: int, version: int) -> int:
    trig = ctx.triggered_id
    if not isinstance(trig, dict) or trig.get("type") != "planner-status-dd":
        return dash.no_update
    pid = str(trig["pid"])
    new_status = ctx.triggered[0]["value"]
    if new_status == "REMOVE":
        db.remove_squad_plan_item(plan_id, pid)
    elif new_status in ("Fica", "Renova", "Compra", "Vende", "Empresta", "Libera", "Alvo"):
        db.set_squad_plan_item(plan_id, pid, new_status)
    return version + 1


@app.callback(
    Output("store-planner-version", "data", allow_duplicate=True),
    Input({"type": "planner-loan-toggle", "pid": ALL}, "n_clicks"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def toggle_planner_player_loan(clicks: list[int | None], plan_id: int, version: int):
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if not isinstance(trig, dict) or trig.get("type") != "planner-loan-toggle":
        return dash.no_update
    pid = str(trig["pid"])
    db.toggle_squad_plan_item_loan(plan_id, pid)
    return version + 1


@app.callback(
    Output("store-planner-sub-pid", "data"),
    Input({"type": "planner-find-sub-btn", "pid": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def open_replacement_panel(clicks: list[int]) -> str | None:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "planner-find-sub-btn":
        return str(trig["pid"])
    return dash.no_update


@app.callback(
    Output("store-planner-sub-pid", "data", allow_duplicate=True),
    Input("btn-close-sub-panel", "n_clicks"),
    prevent_initial_call=True,
)
def close_replacement_panel(n_clicks: int) -> None:
    if n_clicks and n_clicks > 0:
        return None
    return dash.no_update


@app.callback(
    Output("store-planner-sub-filters", "data"),
    Input("sub-max-age-input", "value"),
    Input("sub-max-val-input", "value"),
    prevent_initial_call=True,
)
def update_sub_filters(max_age: int | None, max_val_m: float | None) -> dict[str, Any]:
    return {"max_age": max_age, "max_val_m": max_val_m}


@app.callback(
    Output("store-planner-feedback", "data", allow_duplicate=True),
    Output("store-planner-version", "data", allow_duplicate=True),
    Input({"type": "planner-add-sub-btn", "pid": ALL}, "n_clicks"),
    State("store-planner-plan-id", "data"),
    State("store-planner-version", "data"),
    prevent_initial_call=True,
)
def add_replacement_as_target(clicks: list[int], plan_id: int, version: int) -> tuple[str, int]:
    if not clicks or not any(c and c > 0 for c in clicks):
        return dash.no_update, dash.no_update
    trig = ctx.triggered_id
    if isinstance(trig, dict) and trig.get("type") == "planner-add-sub-btn":
        pid = str(trig["pid"])
        db.set_squad_plan_item(plan_id, pid, "Alvo", "Via Busca de Substitutos")
        return "Substituto adicionado ao planejador como Alvo!", version + 1
    return dash.no_update, dash.no_update


# ---------- CALLBACKS DE ANÁLISES ----------

@app.callback(
    Output("store-scatter-axes", "data"),
    Input("scatter-x-dd", "value"),
    Input("scatter-y-dd", "value"),
    prevent_initial_call=True,
)
def update_scatter_axes(x_val: str | None, y_val: str | None) -> dict[str, str]:
    return {"x": x_val or "idade", "y": y_val or "nota_ponderada"}


@app.callback(
    Output("store-analises-sim-pid", "data"),
    Input("analises-sim-player-dd", "value"),
    prevent_initial_call=True,
)
def update_analises_sim_pid(pid: str | None) -> str:
    return pid or dash.no_update


# ---------- CALLBACKS DE BASE DE DADOS & GFR ----------

@app.callback(
    Output("store-alpha", "data"),
    Output("gfr-alpha-slider", "value"),
    Output("alpha-pill-label", "children"),
    Input("gfr-alpha-slider", "value"),
    Input("btn-reset-alpha", "n_clicks"),
    prevent_initial_call=True,
)
def update_alpha(val: float | None, _reset_clicks: int) -> tuple[float, Any, str]:
    default_alpha = float(LEAGUES_CFG.get("default_alpha", 0.35))
    if ctx.triggered_id == "btn-reset-alpha":
        return default_alpha, default_alpha, f"α {default_alpha:.2f}"
    resolved = float(val) if val is not None else default_alpha
    return resolved, dash.no_update, f"α {resolved:.2f}"


@app.callback(
    Output("store-sync-feedback", "data"),
    Output("store-db-version", "data"),
    Input("btn-sync-gfr-live", "n_clicks"),
    State("store-db-version", "data"),
    prevent_initial_call=True,
)
def sync_gfr_now(n_clicks: int, ver: int) -> tuple[str, int]:
    if not n_clicks:
        return dash.no_update, dash.no_update
    leagues, source = sync_league_rankings(db, try_live=True)
    origin_txt = "ao vivo do Global Football Rankings" if source == "gfr_live" else "fallback offline"
    return f"{len(leagues)} ligas sincronizadas ({origin_txt})!", ver + 1


@app.callback(
    Output("store-upload-feedback", "data"),
    Output("store-db-version", "data", allow_duplicate=True),
    Input("upload-players-csv", "contents"),
    State("upload-players-csv", "filename"),
    State("store-db-version", "data"),
    prevent_initial_call=True,
)
def handle_csv_upload(contents: str | None, filename: str | None, ver: int) -> tuple[str, int]:
    if not contents or not filename:
        return dash.no_update, dash.no_update
    try:
        _header, b64data = contents.split(",", 1)
        decoded = base64.b64decode(b64data)
        suffix = Path(filename).suffix or ".csv"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(decoded)
            tmp_path = Path(tmp.name)
        count = import_players_from_csv(db, tmp_path)
        tmp_path.unlink(missing_ok=True)
        return f"Importação concluída: {count} registros atualizados de '{filename}'.", ver + 1
    except Exception as exc:
        return f"Erro ao importar '{filename}': {exc}", ver


@app.callback(
    Output("store-api-feedback", "data"),
    Output("store-db-version", "data", allow_duplicate=True),
    Input("btn-sync-apifootball", "n_clicks"),
    Input("btn-sync-kaggle-tm", "n_clicks"),
    Input("btn-clear-seed", "n_clicks"),
    State("api-collect-league-dd", "value"),
    State("api-collect-season-dd", "value"),
    State("store-db-version", "data"),
    prevent_initial_call=True,
)
def handle_real_data_actions(
    _sync_clicks: int,
    _kaggle_clicks: int,
    _clear_clicks: int,
    liga_id: str,
    season: str,
    ver: int,
) -> tuple[str, int]:
    trig = ctx.triggered_id
    if trig == "btn-sync-apifootball":
        try:
            count = sync_apifootball_league(db, liga_id=liga_id, season=season)
            return f"API-Football: {count} jogadores reais coletados para {liga_id} ({season})!", ver + 1
        except Exception as exc:
            return f"Aviso API-Football: {exc}", ver

    if trig == "btn-sync-kaggle-tm":
        try:
            updated, _path = sync_transfermarkt_from_kaggle(db)
            return f"Transfermarkt (Kaggle): {updated} jogadores enriquecidos com Valor, Contrato, Altura, Pé e Foto!", ver + 1
        except Exception as exc:
            return f"Aviso Kaggle: {exc}", ver

    if trig == "btn-clear-seed":
        counts = db.get_source_counts()
        real_total = sum(v for k, v in counts.items() if k != "seed")
        if real_total == 0:
            return "Importe ao menos 1 liga real (API-Football ou CSV) antes de limpar os dados simulados.", ver
        removed = db.delete_players_by_source("seed")
        return f"{removed} registros simulados removidos! A base agora contém apenas dados reais.", ver + 1

    return dash.no_update, dash.no_update


@app.callback(
    Output("store-upload-feedback", "data", allow_duplicate=True),
    Output("store-db-version", "data", allow_duplicate=True),
    Input("upload-tm-csv", "contents"),
    State("upload-tm-csv", "filename"),
    State("store-db-version", "data"),
    prevent_initial_call=True,
)
def handle_transfermarkt_upload(contents: str | None, filename: str | None, ver: int) -> tuple[str, int]:
    if not contents or not filename:
        return dash.no_update, dash.no_update
    try:
        _header, b64data = contents.split(",", 1)
        decoded = base64.b64decode(b64data)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp.write(decoded)
            tmp_path = Path(tmp.name)
        updated = enrich_from_transfermarkt_csv(db, tmp_path)
        tmp_path.unlink(missing_ok=True)
        return f"Transfermarkt: {updated} jogadores enriquecidos com Valor/Contrato de '{filename}'.", ver + 1
    except Exception as exc:
        return f"Erro no enriquecimento Transfermarkt: {exc}", ver


@app.callback(
    Output("download-players-csv", "data"),
    Input("btn-export-csv", "n_clicks"),
    State("season-dd", "value"),
    prevent_initial_call=True,
)
def export_csv(n_clicks: int, temporada: str) -> Any:
    if not n_clicks:
        return dash.no_update
    df = db.get_players_df(temporada=temporada)
    return dcc.send_data_frame(df.to_csv, f"brascout_base_{temporada}.csv", index=False)


# ---------- RENDERIZAÇÃO PRINCIPAL ----------

@app.callback(
    Output("page-main-title", "children"),
    Output("active-gfr-badge", "children"),
    Output("main-content-container", "children"),
    Input("store-position", "data"),
    Input("store-tab", "data"),
    Input("season-dd", "value"),
    Input("leagues-filter-dd", "value"),
    Input("min-minutes-input", "value"),
    Input("gfr-check-weighted", "value"),
    Input("gfr-check-level", "value"),
    Input("ref-league-dd", "value"),
    Input("store-selected-player", "data"),
    Input("store-shortlist-id", "data"),
    Input("store-category-group", "data"),
    Input("store-shortlist-feedback", "data"),
    Input("store-shortlist-version", "data"),
    Input("store-h2h-players", "data"),
    Input("store-h2h-category", "data"),
    Input("store-planner-club", "data"),
    Input("store-club-subtab", "data"),
    Input("store-club-home-filters", "data"),
    Input("store-club-squad-cat", "data"),
    Input("store-club-show-youth", "data"),
    Input("store-planner-plan-id", "data"),
    Input("store-planner-version", "data"),
    Input("store-planner-feedback", "data"),
    Input("store-planner-sub-pid", "data"),
    Input("store-planner-sub-filters", "data"),
    Input("store-planner-add-pos", "data"),
    Input("store-pitch-open", "data"),
    Input("store-pitch-formation", "data"),
    Input("store-pitch-lineup", "data"),
    Input("store-pitch-slot", "data"),
    Input("store-pitch-show-backups", "data"),
    Input("store-scatter-axes", "data"),
    Input("store-analises-sim-pid", "data"),
    Input("store-selected-league", "data"),
    Input("store-alpha", "data"),
    Input("store-db-version", "data"),
    Input("store-sync-feedback", "data"),
    Input("store-upload-feedback", "data"),
    Input("store-api-feedback", "data"),
)
def render_main_view(
    pos_code: str,
    tab: str,
    temporada: str,
    league_ids: list[str] | None,
    min_minutes: int | None,
    gfr_weighted_check: list[str] | None,
    gfr_level_check: list[str] | None,
    ref_liga_id: str,
    selected_pid: str | None,
    shortlist_id: int | None,
    category_group: str,
    shortlist_feedback: str,
    _sl_version: int,
    h2h_players: list[str | None],
    h2h_category: str,
    planner_club: str | None,
    club_subtab: str,
    club_home_filters: dict[str, str],
    club_squad_cat: str,
    club_show_youth: bool,
    planner_plan_id: int,
    _planner_ver: int,
    planner_feedback: str,
    planner_sub_pid: str | None,
    planner_sub_filters: dict[str, Any],
    planner_add_pos: str | None,
    pitch_open: bool,
    pitch_formation: str,
    pitch_lineup: dict[str, list[str]] | None,
    pitch_slot: str,
    pitch_show_backups: bool,
    scatter_axes: dict[str, str],
    analises_sim_pid: str | None,
    selected_league_id: str,
    alpha_val: float,
    _db_ver: int,
    sync_feedback: str,
    upload_feedback: str,
    api_feedback: str,
) -> tuple[list[Any], str, html.Div]:
    use_weighted = "weighted" in (gfr_weighted_check or [])
    level_metrics = "level_metrics" in (gfr_level_check or [])
    ref_rating = _get_ref_gfr_rating(ref_liga_id)
    liga_filter = league_ids if league_ids else None

    badge = (
        f"Modo: {'Nota Ponderada GFR' if use_weighted else 'Nota Bruta na Liga'} (α={alpha_val:.2f})"
        + (f" · Métricas /90 niveladas à base (GFR {ref_rating:.1f})" if level_metrics else "")
    )

    # TELA 6 — BASE DE DADOS & GFR
    if tab == "base":
        title = [html.Span("/", className="title-slash"), "Base de Dados & Ranking GFR"]
        body = render_base_dados_view(
            leagues_df=db.get_leagues_df(),
            alpha_val=alpha_val,
            total_players=len(db.get_players_df()),
            source_counts=db.get_source_counts(),
            sync_feedback=sync_feedback,
            upload_feedback=upload_feedback,
            api_feedback=api_feedback,
        )
        return title, badge, body

    # TELA LIGAS UNIFICADA (Ranking GFR + Top 10 -> Página da Liga)
    if tab == "ligas":
        liga_players_scored = pd.DataFrame()
        standings = pd.DataFrame()
        fixtures = pd.DataFrame()
        if selected_league_id:
            liga_players_raw = db.get_players_df(temporada=temporada, liga_ids=[selected_league_id])
            liga_players_scored = compute_position_scores(
                liga_players_raw,
                alpha=alpha_val,
                reference_gfr_rating=ref_rating,
                level_metrics_with_gfr=level_metrics,
            )
            standings = db.get_standings_df(selected_league_id)
            fixtures = db.get_recent_fixtures_df(selected_league_id)

        title = [
            html.Span("/", className="title-slash"),
            "Ligas & Ranking Mundial (GFR)" if not selected_league_id else "Detalhes da Liga",
        ]
        body = render_ligas_view(
            leagues_df=db.get_leagues_df(),
            selected_liga_id=selected_league_id,
            standings_df=standings,
            fixtures_df=fixtures,
            league_players_df=liga_players_scored,
            use_weighted=use_weighted,
            alpha_val=alpha_val,
            last_sync_at=db.get_sync_meta("last_daily_sync_at"),
            total_players=len(db.get_players_df()),
        )
        return title, badge, body

    # TELA 4 — CLUBES (HOME -> VISÃO GERAL | ELENCO | PLANEJADOR | ANÁLISES)
    if tab == "planner":
        all_scored = _get_cached_season_scored(temporada, alpha_val, ref_rating, level_metrics, _db_ver)

        # Página inicial de Clubes (nenhum clube aberto)
        if not planner_club:
            f_cfg = club_home_filters or {}
            title = [html.Span("/", className="title-slash"), "Clubes"]
            body = render_clubes_home_view(
                all_scored_df=all_scored,
                leagues_df=db.get_leagues_df(),
                clubs_logos_map=db.get_all_club_logos(),
                club_rankings_map=db.get_club_world_rankings(),
                search_text=f_cfg.get("search", ""),
                league_filter=f_cfg.get("liga", "ALL"),
                sort_by=f_cfg.get("sort", "world_points"),
                sort_dir=f_cfg.get("sort_dir", "desc"),
                use_weighted=use_weighted,
            )
            return title, badge, body

        # Dentro de um Clube Específico
        club_df = all_scored[all_scored["clube"] == planner_club].copy()
        club_logo = db.get_club_logo(planner_club)
        c_liga = str(club_df.iloc[0]["liga_id"]) if not club_df.empty else "BRA_1"
        # Sincroniza fotos padronizadas de frente via API-Football (1x a cada 30 dias por clube)
        af_photo_res = sync_club_photos_apifootball(db, planner_club, c_liga)
        if af_photo_res.get("updated", 0) > 0:
            _SCORED_SEASON_CACHE.clear()
            all_scored = _get_cached_season_scored(temporada, alpha_val, ref_rating, level_metrics, _db_ver)
            club_df = all_scored[all_scored["clube"] == planner_club].copy()
        ranking_profile = get_or_fetch_club_ranking_profile(db, planner_club)
        st_df = db.get_standings_df(c_liga)
        standing_info = None
        if not st_df.empty:
            m = st_df[st_df["clube"].str.lower().str.contains(planner_club.lower().split()[0], na=False)]
            if not m.empty:
                standing_info = m.iloc[0].to_dict()

        if club_subtab == "elenco":
            title = [html.Span("/", className="title-slash"), f"{planner_club} · Elenco"]
            body = render_club_squad_stats_view(
                club_df=club_df,
                selected_club=planner_club,
                club_logo_url=club_logo,
                standing_info=standing_info,
                category_group=club_squad_cat,
                use_weighted=use_weighted,
                show_youth=bool(club_show_youth),
                ranking_profile=ranking_profile,
            )
            return title, badge, body

        if club_subtab == "planejador":
            items_list = db.get_squad_plan_items(planner_plan_id)
            plan_items_map = {str(i["player_id"]): str(i["status"]) for i in items_list}
            pos_overrides_map = {
                str(i["player_id"]): str(i["custom_pos"])
                for i in items_list
                if i.get("custom_pos")
            }
            loan_map = {
                str(i["player_id"]): bool(i.get("is_loaned"))
                for i in items_list
                if i.get("is_loaned")
            }
            banner = render_club_header_banner(
                club_df, planner_club, club_logo, standing_info, use_weighted, ranking_profile=ranking_profile
            )
            planner_body = render_planejador_view(
                all_scored_df=all_scored,
                selected_club=planner_club,
                plan_items=plan_items_map,
                plans_list=db.list_squad_plans(),
                active_plan_id=planner_plan_id,
                sub_target_pid=planner_sub_pid,
                sub_max_age=(planner_sub_filters or {}).get("max_age"),
                sub_max_value_m=(planner_sub_filters or {}).get("max_val_m"),
                use_weighted=use_weighted,
                feedback=planner_feedback,
                club_logo_url=club_logo,
                standing_info=standing_info,
                show_club_hero=False,
                plan_pos_overrides=pos_overrides_map,
                plan_loan_map=loan_map,
                pitch_open=bool(pitch_open),
                pitch_formation=pitch_formation or "4-3-3",
                pitch_lineup=pitch_lineup,
                pitch_selected_slot=pitch_slot,
                pitch_show_backups=bool(pitch_show_backups),
                add_pos_filter=planner_add_pos,
            )
            title = [html.Span("/", className="title-slash"), f"{planner_club} · Planejador de Elenco"]
            return title, badge, html.Div(
                [banner, planner_body],
                style={"paddingRight": "425px" if pitch_open else "0px", "transition": "padding-right 0.16s ease"},
            )

        if club_subtab == "analises":
            league_players = all_scored[all_scored["liga_id"] == c_liga]
            title = [html.Span("/", className="title-slash"), f"{planner_club} · Análises"]
            body = render_club_analytics_view(
                club_df=club_df,
                league_players_df=league_players,
                league_standings_df=st_df,
                selected_club=planner_club,
                club_logo_url=club_logo,
                standing_info=standing_info,
                use_weighted=use_weighted,
                ranking_profile=ranking_profile,
            )
            return title, badge, body

        # Padrão: Visão Geral do Clube (garante últimas 5 partidas incluindo copas + estatísticas na liga)
        club_fixtures = db.get_club_fixtures_df(planner_club, limit=5)
        if len(club_fixtures) < 5:
            fetch_club_last_5_all_competitions(db, planner_club, c_liga)
            club_fixtures = db.get_club_fixtures_df(planner_club, limit=5)
        league_stats_df = get_or_fetch_league_club_stats(db, c_liga)

        title = [html.Span("/", className="title-slash"), f"{planner_club} · Visão Geral"]
        body = render_club_overview_view(
            club_df=club_df,
            selected_club=planner_club,
            club_logo_url=club_logo,
            standing_info=standing_info,
            league_standings_df=st_df,
            club_fixtures_df=club_fixtures,
            use_weighted=use_weighted,
            ranking_profile=ranking_profile,
            league_stats_df=league_stats_df,
            clubs_logos_map=db.get_all_club_logos(),
        )
        return title, badge, body

    # Dados filtrados por posição/temporada/ligas/minutagem para Planilha, Perfil, H2H e Análises
    min_mins_val = int(min_minutes) if (min_minutes is not None and min_minutes >= 0) else 0
    raw_df = db.get_players_df(
        temporada=temporada,
        posicao=None if (tab == "planilha" and shortlist_id) else pos_code,
        liga_ids=liga_filter,
        min_minutes=0 if (tab == "planilha" and shortlist_id) else min_mins_val,
        shortlist_id=shortlist_id if tab == "planilha" else None,
    )
    scored_df = compute_position_scores(
        raw_df,
        alpha=alpha_val,
        reference_gfr_rating=ref_rating,
        level_metrics_with_gfr=level_metrics,
    )

    # TELA 1 — PLANILHA & LISTAS DE SCOUT
    if tab == "planilha":
        title = [html.Span("/", className="title-slash"), "Lista de Jogadores"]
        body = render_planilha_view(
            df=scored_df,
            pos_code=pos_code,
            category_group=category_group,
            use_weighted=use_weighted,
            shortlists=db.list_shortlists(),
            active_shortlist_id=shortlist_id,
            shortlist_feedback=shortlist_feedback,
        )
        return title, badge, body

    # TELA 3 — CARA A CARA
    if tab == "h2h":
        title = [html.Span("/", className="title-slash"), "Comparação Cara a Cara"]
        body = render_comparacao_view(
            cohort_df=scored_df,
            pos_code=pos_code,
            selected_ids=h2h_players or [],
            category_group=h2h_category,
            use_weighted=use_weighted,
        )
        return title, badge, body

    # TELA 5 — ANÁLISES (SCOUT FINDER — COM CACHE INSTANTÂNEO)
    if tab == "analises":
        all_season_scored = _get_cached_season_scored(temporada, alpha_val, ref_rating, level_metrics, _db_ver)
        if liga_filter:
            all_season_scored = all_season_scored[all_season_scored["liga_id"].isin(liga_filter)]
        title = [html.Span("/", className="title-slash"), "Análises & Scout Finder"]
        body = render_analises_view(
            cohort_df=scored_df,
            all_scored_df=all_season_scored,
            x_metric=(scatter_axes or {}).get("x", "idade"),
            y_metric=(scatter_axes or {}).get("y", "nota_ponderada"),
            sim_target_pid=analises_sim_pid,
            use_weighted=use_weighted,
        )
        return title, badge, body

    # TELA 2 — PERFIL DO JOGADOR (carrega todas as temporadas para evolução da nota)
    all_raw = db.get_players_df(posicao=pos_code, liga_ids=liga_filter)
    all_scored_list = [
        compute_position_scores(
            grp,
            alpha=alpha_val,
            reference_gfr_rating=ref_rating,
            level_metrics_with_gfr=level_metrics,
        )
        for _, grp in all_raw.groupby("temporada")
    ]
    all_scored_hist = pd.concat(all_scored_list, ignore_index=True) if all_scored_list else scored_df

    title = [html.Span("/", className="title-slash"), "Perfil & Comparação"]
    body = render_perfil_view(
        cohort_df=scored_df,
        all_seasons_df=all_scored_hist,
        selected_player_id=selected_pid,
        use_weighted=use_weighted,
    )
    return title, badge, body


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=8050)
