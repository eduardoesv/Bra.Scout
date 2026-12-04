from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from config.loader import load_positions


BRASCOUT_GREEN = "#009739"
BRASCOUT_GREEN_FILL = "rgba(0, 151, 57, 0.22)"
AVG_GRAY = "#64748B"
AVG_FILL = "rgba(100, 116, 139, 0.10)"


def build_radar_figure(player_row: pd.Series, show_avg: bool = True) -> go.Figure:
    """Gráfico aranha (5 eixos) com percentis do jogador vs. média da posição (50%) e legenda."""
    pos_code = str(player_row.get("posicao", "CT"))
    pos_cfg = load_positions().get(pos_code, {})
    axes = pos_cfg.get("radar_axes", [])

    labels = [ax["label"] for ax in axes]
    values = [float(player_row.get(f"radar_{ax['key']}", 50.0)) for ax in axes]
    if not labels:
        return go.Figure()

    labels_closed = labels + [labels[0]]
    values_closed = values + [values[0]]
    avg_closed = [50.0] * len(labels_closed)

    fig = go.Figure()
    if show_avg:
        fig.add_trace(
            go.Scatterpolar(
                r=avg_closed,
                theta=labels_closed,
                fill="toself",
                fillcolor=AVG_FILL,
                line=dict(color=AVG_GRAY, width=1.6, dash="dash"),
                name="Média da Posição (50%)",
                hovertemplate="%{theta}: 50%<extra>Média</extra>",
            )
        )

    fig.add_trace(
        go.Scatterpolar(
            r=values_closed,
            theta=labels_closed,
            fill="toself",
            fillcolor=BRASCOUT_GREEN_FILL,
            line=dict(color=BRASCOUT_GREEN, width=2.6),
            marker=dict(size=6, color=BRASCOUT_GREEN),
            name=str(player_row.get("nome", "Jogador")),
            hovertemplate="%{theta}: <b>%{r:.0f}%</b><extra></extra>",
        )
    )

    fig.update_layout(
        polar=dict(
            bgcolor="#ffffff",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                showticklabels=False,
                gridcolor="#e2ebe5",
                linecolor="#e2ebe5",
            ),
            angularaxis=dict(
                tickfont=dict(size=11, color="#2c4035"),
                gridcolor="#e2ebe5",
                linecolor="#e2ebe5",
            ),
        ),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.12,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color="#374151"),
        ),
        margin=dict(l=38, r=38, t=22, b=46),
        height=300,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_evolution_figure(history_df: pd.DataFrame, use_weighted: bool = True) -> go.Figure:
    """Gráfico de linha/área da Evolução da Nota por temporada com legenda."""
    score_col = "nota_ponderada" if use_weighted else "nota_bruta"
    trace_name = "Nota Ponderada (GFR)" if use_weighted else "Nota na Liga (Bruta)"
    if history_df.empty or score_col not in history_df.columns:
        return go.Figure()

    ordered = history_df.sort_values("temporada")
    x_vals = ordered["temporada"].astype(str).tolist()
    y_vals = ordered[score_col].astype(float).tolist()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=y_vals,
            mode="lines+markers+text",
            name=trace_name,
            text=[f"{v:.2f}" for v in y_vals],
            textposition="top center",
            textfont=dict(size=11, color="#0f1f17"),
            line=dict(color=BRASCOUT_GREEN, width=2.8),
            marker=dict(size=8, color="#ffffff", line=dict(color=BRASCOUT_GREEN, width=2.5)),
            fill="tozeroy",
            fillcolor="rgba(0, 151, 57, 0.14)",
            hovertemplate="Temporada %{x}: <b>%{y:.2f}</b><extra></extra>",
        )
    )

    y_min = max(4.5, min(y_vals) - 0.8)
    y_max = min(10.0, max(y_vals) + 0.8)

    fig.update_layout(
        margin=dict(l=36, r=20, t=28, b=28),
        height=155,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, tickfont=dict(size=11, color="#5b6e63")),
        yaxis=dict(
            range=[y_min, y_max],
            gridcolor="#eef3ef",
            tickfont=dict(size=10, color="#5b6e63"),
            nticks=4,
        ),
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=10.5, color="#374151"),
        ),
    )
    return fig
