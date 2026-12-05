from __future__ import annotations

import base64
from typing import Any

import pandas as pd
from dash import dcc, html

from ui.components.formatters import fmt_int, format_currency_eur, is_contract_expiring_soon, player_initials
from ui.components.links import player_link_btn


COUNTRY_FLAGS: dict[str, str] = {
    "brazil": "🇧🇷", "bra": "🇧🇷", "brasil": "🇧🇷",
    "argentina": "🇦🇷", "arg": "🇦🇷",
    "uruguay": "🇺🇾", "uru": "🇺🇾",
    "colombia": "🇨🇴", "col": "🇨🇴",
    "paraguay": "🇵🇾", "par": "🇵🇾",
    "chile": "🇨🇱", "chi": "🇨🇱",
    "ecuador": "🇪🇨", "ecu": "🇪🇨",
    "peru": "🇵🇪", "venezuela": "🇻🇪",
    "portugal": "🇵🇹", "por": "🇵🇹",
    "spain": "🇪🇸", "esp": "🇪🇸",
    "france": "🇫🇷", "fra": "🇫🇷",
    "england": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "eng": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "united kingdom": "🇬🇧",
    "germany": "🇩🇪", "ger": "🇩🇪",
    "italy": "🇮🇹", "ita": "🇮🇹",
    "netherlands": "🇳🇱", "ned": "🇳🇱",
    "belgium": "🇧🇪", "bel": "🇧🇪",
    "croatia": "🇭🇷", "morocco": "🇲🇦", "mar": "🇲🇦",
    "sweden": "🇸🇪", "swe": "🇸🇪",
    "norway": "🇳🇴", "nor": "🇳🇴",
    "turkey": "🇹🇷", "tur": "🇹🇷",
    "ukraine": "🇺🇦", "austria": "🇦🇹",
    "switzerland": "🇨🇭", "denmark": "🇩🇰",
    "poland": "🇵🇱", "serbia": "🇷🇸",
    "mexico": "🇲🇽", "united states": "🇺🇸", "usa": "🇺🇸",
    "japan": "🇯🇵", "south korea": "🇰🇷", "senegal": "🇸🇳",
    "nigeria": "🇳🇬", "ivory coast": "🇨🇮", "ghana": "🇬🇭", "cameroon": "🇨🇲",
}


def country_flag(nat: Any) -> str:
    if nat is None or pd.isna(nat):
        return "🏳"
    key = str(nat).strip().lower()
    return COUNTRY_FLAGS.get(key, "🏳")


def get_card_tier(nota: float) -> tuple[str, dict[str, str]]:
    """Retorna (tier_name, inline_style_dict) para a cartinha: Bronze, Prata, Ouro ou Diamante."""
    if nota >= 8.20:
        return "diamond", {
            "background": "linear-gradient(145deg, #e0f7ff 0%, #bae6fd 45%, #7dd3fc 100%)",
            "border": "2px solid #0284c7",
            "color": "#0c2438",
            "boxShadow": "0 6px 18px rgba(2, 132, 199, 0.25)",
        }
    if nota >= 7.30:
        return "gold", {
            "background": "linear-gradient(145deg, #fff6cc 0%, #f7d774 52%, #e0ab2d 100%)",
            "border": "2px solid #b8860b",
            "color": "#2b1f05",
            "boxShadow": "0 5px 14px rgba(184, 134, 11, 0.22)",
        }
    if nota >= 6.60:
        return "silver", {
            "background": "linear-gradient(145deg, #f8fafc 0%, #e2e8f0 55%, #cbd5e1 100%)",
            "border": "2px solid #64748b",
            "color": "#1e293b",
            "boxShadow": "0 4px 12px rgba(100, 116, 139, 0.18)",
        }
    return "bronze", {
        "background": "linear-gradient(145deg, #f7e1cc 0%, #dfa878 55%, #b87333 100%)",
        "border": "2px solid #8c5220",
        "color": "#2b1605",
        "boxShadow": "0 4px 12px rgba(140, 82, 32, 0.20)",
    }


def dominant_foot_icon(pe_dominante: Any) -> html.Img:
    """Ícone SVG com 2 silhuetas de pés: contorno limpo, preenchido de verde o pé dominante (ou ambos)."""
    raw = str(pe_dominante or "").strip().lower()
    left_fill = "#009739" if ("esqu" in raw or "left" in raw or "ambi" in raw or "both" in raw) else "none"
    right_fill = "#009739" if ("dire" in raw or "right" in raw or "ambi" in raw or "both" in raw) else "none"
    title_txt = f"Pé dominante: {pe_dominante}" if (pe_dominante and pd.notna(pe_dominante)) else "Pé dominante: não informado"

    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 36 28' width='26' height='20'>"
        # Pé esquerdo
        f"<path d='M11 4 C7 4 5 8 6 13 C6.5 16 7.5 19 8.5 22 C9.2 24 12.5 24 13 21.5 "
        f"C13.5 19 13 15 13.5 12 C14 8 14 4 11 4 Z' fill='{left_fill}' stroke='#1e293b' stroke-width='1.8'/>"
        # Pé direito
        f"<path d='M25 4 C29 4 31 8 30 13 C29.5 16 28.5 19 27.5 22 C26.8 24 23.5 24 23 21.5 "
        f"C22.5 19 23 15 22.5 12 C22 8 22 4 25 4 Z' fill='{right_fill}' stroke='#1e293b' stroke-width='1.8'/>"
        "</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return html.Img(
        src=f"data:image/svg+xml;base64,{b64}",
        alt=title_txt,
        title=title_txt,
        style={"width": "26px", "height": "20px", "display": "block"},
    )


def render_eafc_planner_card(
    p: pd.Series,
    pos_code: str,
    idx_p: int,
    score_col: str,
    status_options: list[dict[str, str]],
) -> html.Div:
    """Cartinha estilo EAFC simplificada (Bronze/Prata/Ouro/Diamante) arrastável para o Planejador."""
    pid = str(p["player_id"])
    st = str(p["plan_status"])
    nota = float(p.get(score_col, 6.5))
    is_ext = bool(p.get("is_external", False))
    exp_soon = is_contract_expiring_soon(p.get("fim_contrato"))
    idade = p.get("idade")
    is_youth = (idade is not None and pd.notna(idade) and int(round(float(idade))) <= 20)

    tier_name, tier_style = get_card_tier(nota)

    ct_val = p.get("fim_contrato")
    ct_txt = str(ct_val)[:7] if (ct_val is not None and pd.notna(ct_val) and str(ct_val).strip()) else "—"

    foto = p.get("foto_url")
    photo_el = (
        html.Img(
            src=str(foto),
            alt=str(p["nome"]),
            style={
                "width": "66px",
                "height": "66px",
                "borderRadius": "50%",
                "objectFit": "cover",
                "border": "2px solid rgba(255,255,255,0.85)",
                "background": "#0f1f17",
            },
        )
        if foto and pd.notna(foto) and str(foto).strip()
        else html.Div(
            player_initials(str(p["nome"])),
            style={
                "width": "66px",
                "height": "66px",
                "borderRadius": "50%",
                "background": "#12291e",
                "color": "#ffffff",
                "fontSize": "20px",
                "fontWeight": "800",
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "center",
                "border": "2px solid rgba(255,255,255,0.7)",
            },
        )
    )

    status_border_colors = {
        "Fica": "#16a34a",
        "Renova": "#0d9488",
        "Vende": "#2563eb",
        "Empresta": "#ca8a04",
        "Libera": "#dc2626",
        "Alvo": "#009739",
    }

    return html.Div(
        [
            # Faixa de status no topo da cartinha
            html.Div(
                [
                    html.Span(
                        f"{st.upper()}" + (" · BASE" if is_youth else ""),
                        style={"fontSize": "9.5px", "fontWeight": "900", "letterSpacing": "0.05em", "color": "#ffffff"},
                    ),
                    player_link_btn(pid, pos_code, f"card_{pos_code}_{idx_p}", dark=True),
                ],
                style={
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "space-between",
                    "background": status_border_colors.get(st, "#0f1f17"),
                    "padding": "3px 8px",
                    "borderRadius": "10px 10px 0 0",
                    "margin": "-10px -10px 8px -10px",
                },
            ),
            # Cabeçalho estilo EAFC: Nota + Pos + Bandeira + 2 Pés à esquerda | Foto à direita
            html.Div(
                [
                    html.Div(
                        [
                            html.Div(f"{nota:.1f}", style={"fontSize": "24px", "fontWeight": "900", "lineHeight": "1"}),
                            html.Div(pos_code, style={"fontSize": "11px", "fontWeight": "800", "opacity": "0.85", "marginBottom": "4px"}),
                            html.Div(
                                [
                                    html.Span(country_flag(p.get("nacionalidade")), style={"fontSize": "15px"}, title=str(p.get("nacionalidade") or "")),
                                    dominant_foot_icon(p.get("pe_dominante")),
                                ],
                                style={"display": "flex", "alignItems": "center", "gap": "4px"},
                            ),
                        ],
                        style={"display": "flex", "flexDirection": "column", "alignItems": "flex-start"},
                    ),
                    photo_el,
                ],
                style={"display": "flex", "alignItems": "center", "justifyContent": "space-between", "gap": "6px", "marginBottom": "6px"},
            ),
            # Nome do jogador
            html.Div(
                str(p["nome"]),
                title=str(p["nome"]),
                style={
                    "fontSize": "13px",
                    "fontWeight": "900",
                    "textAlign": "center",
                    "whiteSpace": "nowrap",
                    "overflow": "hidden",
                    "textOverflow": "ellipsis",
                    "padding": "4px 0",
                    "borderTop": "1px solid rgba(0,0,0,0.12)",
                    "borderBottom": "1px solid rgba(0,0,0,0.12)",
                    "marginBottom": "6px",
                },
            ),
            # Metadados: Idade | Valor | Contrato
            html.Div(
                [
                    html.Div([html.Div("IDADE", style={"fontSize": "8.5px", "opacity": "0.75", "fontWeight": "700"}), html.Div(fmt_int(idade), style={"fontSize": "11.5px", "fontWeight": "800"})]),
                    html.Div([html.Div("VALOR", style={"fontSize": "8.5px", "opacity": "0.75", "fontWeight": "700"}), html.Div(format_currency_eur(p.get("valor_mercado_eur")), style={"fontSize": "11.5px", "fontWeight": "800"})]),
                    html.Div(
                        [
                            html.Div("CONTRATO", style={"fontSize": "8.5px", "opacity": "0.75", "fontWeight": "700"}),
                            html.Div(
                                ct_txt + (" ⚠" if exp_soon else ""),
                                style={"fontSize": "10.5px", "fontWeight": "800", "color": "#b91c1c" if exp_soon else "inherit"},
                            ),
                        ]
                    ),
                ],
                style={"display": "grid", "gridTemplateColumns": "0.7fr 1.1fr 1.2fr", "textAlign": "center", "gap": "2px", "marginBottom": "8px"},
            ),
            # Ação de status (Fica / Renova / Vende / Empresta / Libera)
            html.Div(
                dcc.Dropdown(
                    id={"type": "planner-status-dd", "pid": pid},
                    options=status_options,
                    value=st,
                    clearable=False,
                    style={"fontSize": "11.5px", "color": "#0f1f17"},
                ),
                style={"marginBottom": "6px"},
            ),
            # Botão Procurar Substituto
            html.Button(
                "🔍 Substituto",
                id={"type": "planner-find-sub-btn", "pid": pid},
                n_clicks=0,
                style={
                    "width": "100%",
                    "padding": "5px 6px",
                    "borderRadius": "7px",
                    "border": "1px solid rgba(0,0,0,0.22)",
                    "background": "rgba(255,255,255,0.78)",
                    "color": "#0f1f17",
                    "fontSize": "11px",
                    "fontWeight": "800",
                    "cursor": "pointer",
                },
                title="Procurar jogadores similares para substituir este atleta",
            ),
        ],
        className=f"planner-player-row eafc-card eafc-{tier_name}",
        draggable="true",
        **{"data-pid": pid},
        style={
            **tier_style,
            "width": "176px",
            "borderRadius": "12px",
            "padding": "10px",
            "display": "flex",
            "flexDirection": "column",
            "flexShrink": 0,
            "marginBottom": 0,
        },
    )


def render_add_blank_card(pos_code: str, pos_name: str) -> html.Button:
    """Cartinha em branco com '+' no meio para adicionar um reforço naquela posição."""
    return html.Button(
        [
            html.Div(
                "+",
                style={
                    "width": "44px",
                    "height": "44px",
                    "borderRadius": "50%",
                    "border": "2px dashed #009739",
                    "color": "#009739",
                    "fontSize": "26px",
                    "fontWeight": "700",
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "center",
                    "marginBottom": "8px",
                },
            ),
            html.Div("Adicionar", style={"fontSize": "12.5px", "fontWeight": "800", "color": "#007A2E"}),
            html.Div(pos_name, style={"fontSize": "11px", "color": "#5b6e63", "fontWeight": "600"}),
        ],
        id={"type": "planner-add-blank-card", "pos": pos_code},
        n_clicks=0,
        title=f"Buscar e adicionar reforço para {pos_name} ({pos_code})",
        style={
            "width": "176px",
            "minHeight": "238px",
            "borderRadius": "12px",
            "border": "2px dashed #b8cec0",
            "background": "#f8fbf9",
            "display": "flex",
            "flexDirection": "column",
            "alignItems": "center",
            "justifyContent": "center",
            "cursor": "pointer",
            "flexShrink": 0,
        },
    )
