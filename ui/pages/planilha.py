from __future__ import annotations

from typing import Any

import dash_ag_grid as dag
import pandas as pd
from dash import dcc, html

from config.loader import get_all_metric_fields, load_positions, load_schema
from ui.components.formatters import format_currency_eur, format_stat_value


def _build_kpi_card(label: str, value: str, delta: str | None = None, positive: bool = True) -> html.Div:
    children: list[Any] = [html.Span(value, className="kpi-value")]
    if delta:
        cls = "kpi-delta-pos" if positive else "kpi-delta-neg"
        children.append(html.Span(delta, className=cls))
    return html.Div(
        [
            html.Div(label, className="kpi-label"),
            html.Div(children, className="kpi-value-row"),
        ],
        className="kpi-card",
    )


def render_planilha_view(
    df: pd.DataFrame,
    pos_code: str,
    category_group: str = "resumo",
    use_weighted: bool = True,
    shortlists: list[dict[str, Any]] | None = None,
    active_shortlist_id: int | None = None,
    shortlist_feedback: str = "",
) -> html.Div:
    """Renderiza a Tela 1: KPIs da posição + Barra de Listas de Scout + Planilha AG Grid."""
    positions_cfg = load_positions()
    pos_cfg = positions_cfg.get(pos_code, positions_cfg["CT"])
    schema = load_schema()
    all_fields = get_all_metric_fields()

    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    score_header = "Nota (GFR)" if use_weighted else "Nota (Liga)"

    # 1. KPIs agregados (5 cards como no Layout 2)
    count_players = len(df)
    avg_nota = f"{df[score_col].mean():.2f}" if count_players and score_col in df.columns else "—"

    kpi_cards = [
        _build_kpi_card(f"{pos_cfg['name']} analisados", str(count_players)),
        _build_kpi_card("Nota média", avg_nota, "GFR" if use_weighted else "Liga", positive=True),
    ]
    for metric_col in pos_cfg.get("kpi_metrics", [])[:3]:
        meta = all_fields.get(metric_col, {"label": metric_col.replace("_", " ").title(), "type": "float"})
        if count_players and metric_col in df.columns and df[metric_col].notna().any():
            val_str = format_stat_value(df[metric_col].mean(), meta)
        else:
            val_str = "—"
        kpi_cards.append(_build_kpi_card(f"{meta['label']} (média)", val_str))

    # 2. Barra de Listas de Scout (Shortlists) + seletor de grupo de colunas
    shortlist_options = [{"label": "Todos os jogadores (sem lista)", "value": "ALL"}]
    for sl in shortlists or []:
        shortlist_options.append(
            {"label": f"★ {sl['name']} ({sl['player_count']})", "value": str(sl["id"])}
        )

    cat_options = [{"label": "Resumo da Posição", "value": "resumo"}] + [
        {"label": cat["label"], "value": key}
        for key, cat in schema["categories"].items()
        if key != "dados"
    ]

    shortlist_bar = html.Div(
        [
            html.Div(
                [
                    html.Span("Lista de Scout:", className="filter-label"),
                    dcc.Dropdown(
                        id="shortlist-filter-dd",
                        options=shortlist_options,
                        value=str(active_shortlist_id) if active_shortlist_id else "ALL",
                        clearable=False,
                        style={"width": "240px", "fontSize": "13px"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "8px"},
            ),
            html.Div(
                [
                    dcc.Input(
                        id="new-shortlist-name",
                        type="text",
                        placeholder="Nova lista (ex.: Alvos 2027)...",
                        className="vascout-input",
                        style={"width": "210px"},
                    ),
                    html.Button(
                        "+ Criar Lista",
                        id="btn-create-shortlist",
                        n_clicks=0,
                        className="btn-secondary",
                        title="Cria uma nova lista personalizada salva no banco local",
                        **{"data-tooltip": "Cria uma nova lista personalizada para organizar alvos"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "6px"},
            ),
            html.Div(
                [
                    html.Button(
                        "+ Adicionar Selecionado à Lista",
                        id="btn-add-to-shortlist",
                        n_clicks=0,
                        className="btn-primary",
                        title="Adiciona o jogador selecionado na tabela à lista ativa",
                        **{"data-tooltip": "Salva o jogador selecionado na lista escolhida ao lado"},
                    ),
                    html.Button(
                        "− Remover da Lista",
                        id="btn-remove-from-shortlist",
                        n_clicks=0,
                        className="btn-secondary",
                        title="Remove o jogador selecionado da lista ativa",
                        **{"data-tooltip": "Remove o jogador selecionado da lista de scout ativa"},
                    ),
                    html.Button(
                        "🗑 Excluir Lista",
                        id="btn-delete-shortlist",
                        n_clicks=0,
                        className="btn-secondary",
                        title="Exclui permanentemente a lista de scout selecionada",
                        **{"data-tooltip": "Exclui a lista de scout selecionada no menu ao lado"},
                    ),
                    html.Button(
                        "Abrir Perfil ↗",
                        id="btn-open-selected-profile",
                        n_clicks=0,
                        className="btn-secondary",
                        title="Abre a tela de Perfil detalhado do jogador selecionado",
                        **{"data-tooltip": "Ir para o Perfil completo do jogador selecionado"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "6px", "marginLeft": "auto"},
            ),
            html.Div(
                [
                    html.Span("Colunas:", className="filter-label"),
                    dcc.Dropdown(
                        id="planilha-category-dd",
                        options=cat_options,
                        value=category_group,
                        clearable=False,
                        style={"width": "220px", "fontSize": "13px"},
                    ),
                ],
                style={"display": "flex", "alignItems": "center", "gap": "8px"},
            ),
            html.Div(shortlist_feedback, style={"fontSize": "12px", "color": "#007A2E", "fontWeight": "600"})
            if shortlist_feedback
            else None,
        ],
        className="shortlist-bar",
    )

    # 3. Colunas da tabela AG Grid (com botão ↗ inline nas células de Jogador, Clube e Liga)
    base_cols: list[dict[str, Any]] = [
        {
            "field": "nome",
            "headerName": "Jogador",
            "pinned": "left",
            "minWidth": 185,
            "filter": True,
            "cellRenderer": "LinkCellRenderer",
            "cellRendererParams": {"kind": "player"},
        },
        {"field": "idade", "headerName": "Idade", "width": 80, "type": "numericColumn"},
        {
            "field": "clube",
            "headerName": "Clube",
            "minWidth": 165,
            "filter": True,
            "cellRenderer": "LinkCellRenderer",
            "cellRendererParams": {"kind": "club"},
        },
        {
            "field": "liga_nome",
            "headerName": "Liga",
            "minWidth": 175,
            "filter": True,
            "cellRenderer": "LinkCellRenderer",
            "cellRendererParams": {"kind": "league"},
        },
        {"field": "gfr_rating", "headerName": "GFR", "width": 78, "type": "numericColumn"},
        {"field": "valor_fmt", "headerName": "Valor", "width": 98},
        {"field": "fim_contrato", "headerName": "Contrato", "width": 108},
        {"field": "jogos", "headerName": "Jogos", "width": 82, "type": "numericColumn"},
        {"field": "minutos_totais", "headerName": "Min", "width": 85, "type": "numericColumn"},
        {
            "field": score_col,
            "headerName": score_header,
            "width": 110,
            "sort": "desc",
            "type": "numericColumn",
            "cellStyle": {
                "fontWeight": "800",
                "color": "#007A2E",
                "backgroundColor": "#E6F6EC",
                "textAlign": "center",
            },
        },
    ]

    if category_group == "resumo":
        dynamic_fields = pos_cfg.get("table_highlights", [])
    else:
        dynamic_fields = list(schema["categories"].get(category_group, {}).get("fields", {}).keys())

    dynamic_cols: list[dict[str, Any]] = []
    for col in dynamic_fields:
        if col in ("jogos", "minutos_totais"):
            continue
        meta = all_fields.get(col, {"label": col.replace("_", " ").title(), "type": "float"})
        dynamic_cols.append(
            {
                "field": col,
                "headerName": meta["label"],
                "minWidth": 120,
                "type": "numericColumn",
                "valueFormatter": {"function": "params.value == null ? '—' : params.value"},
            }
        )

    # Prepara dados para o AG Grid
    grid_df = df.copy()
    if not grid_df.empty:
        grid_df["valor_fmt"] = grid_df["valor_mercado_eur"].apply(format_currency_eur)
        grid_df = grid_df.sort_values(score_col, ascending=False)
    row_data = grid_df.where(pd.notna(grid_df), None).to_dict(orient="records")

    table_card = html.Div(
        [
            dag.AgGrid(
                id="players-ag-grid",
                rowData=row_data,
                columnDefs=base_cols + dynamic_cols,
                defaultColDef={"sortable": True, "resizable": True, "filter": False},
                dashGridOptions={
                    "rowSelection": "single",
                    "animateRows": True,
                    "pagination": True,
                    "paginationPageSize": 15,
                    "rowHeight": 42,
                    "headerHeight": 42,
                },
                className="ag-theme-alpine",
                style={"height": "520px", "width": "100%"},
            )
        ],
        className="vascout-card",
    )

    return html.Div(
        [
            html.Div(kpi_cards, className="kpi-grid-5"),
            shortlist_bar,
            table_card,
        ]
    )
