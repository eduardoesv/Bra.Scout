from __future__ import annotations

import base64
from typing import Any

import pandas as pd
from dash import dcc, html

from ui.components.formatters import (
    fmt_int,
    format_currency_eur,
    is_contract_expiring_soon,
    is_youth_player,
    player_initials,
)
from ui.components.links import player_link_btn


# Mapeamento nacionalidade -> código ISO-2 (flagcdn.com) para exibir bandeira real em qualquer SO
COUNTRY_ISO2: dict[str, str] = {
    "brazil": "br", "bra": "br", "brasil": "br",
    "argentina": "ar", "arg": "ar",
    "uruguay": "uy", "uru": "uy", "uruguai": "uy",
    "colombia": "co", "col": "co", "colômbia": "co",
    "paraguay": "py", "par": "py", "paraguai": "py",
    "chile": "cl", "chi": "cl",
    "ecuador": "ec", "ecu": "ec", "equador": "ec",
    "peru": "pe", "venezuela": "ve", "bolivia": "bo", "bolívia": "bo",
    "portugal": "pt", "por": "pt",
    "spain": "es", "esp": "es", "espanha": "es",
    "france": "fr", "fra": "fr", "frança": "fr",
    "england": "gb-eng", "eng": "gb-eng", "inglaterra": "gb-eng",
    "scotland": "gb-sct", "wales": "gb-wls", "northern ireland": "gb-nir",
    "united kingdom": "gb", "ireland": "ie", "republic of ireland": "ie",
    "germany": "de", "ger": "de", "alemanha": "de",
    "italy": "it", "ita": "it", "itália": "it",
    "netherlands": "nl", "ned": "nl", "holanda": "nl",
    "belgium": "be", "bel": "be", "bélgica": "be",
    "croatia": "hr", "cro": "hr", "croácia": "hr",
    "morocco": "ma", "mar": "ma", "marrocos": "ma",
    "sweden": "se", "swe": "se", "suécia": "se",
    "norway": "no", "nor": "no", "noruega": "no",
    "turkey": "tr", "tur": "tr", "türkiye": "tr", "turquia": "tr",
    "ukraine": "ua", "ucrânia": "ua",
    "austria": "at", "áustria": "at",
    "switzerland": "ch", "suíça": "ch",
    "denmark": "dk", "dinamarca": "dk",
    "poland": "pl", "polônia": "pl",
    "serbia": "rs", "sérvia": "rs",
    "mexico": "mx", "méxico": "mx",
    "united states": "us", "usa": "us", "estados unidos": "us",
    "canada": "ca", "canadá": "ca",
    "japan": "jp", "japão": "jp",
    "south korea": "kr", "korea republic": "kr", "coreia do sul": "kr",
    "australia": "au", "austrália": "au",
    "senegal": "sn", "nigeria": "ng", "nigéria": "ng",
    "ivory coast": "ci", "cote d'ivoire": "ci", "côte d'ivoire": "ci",
    "ghana": "gh", "gana": "gh",
    "cameroon": "cm", "camarões": "cm",
    "egypt": "eg", "egito": "eg",
    "algeria": "dz", "argélia": "dz",
    "tunisia": "tn", "tunísia": "tn",
    "mali": "ml", "guinea": "gn", "burkina faso": "bf",
    "dr congo": "cd", "congo dr": "cd", "angola": "ao",
    "cape verde": "cv", "cabo verde": "cv", "mozambique": "mz",
    "czech republic": "cz", "czechia": "cz",
    "slovakia": "sk", "slovenia": "si", "hungary": "hu",
    "romania": "ro", "greece": "gr", "russia": "ru",
    "bosnia and herzegovina": "ba", "bosnia-herzegovina": "ba",
    "albania": "al", "kosovo": "xk", "georgia": "ge", "armenia": "am",
    "israel": "il", "iran": "ir", "jamaica": "jm", "suriname": "sr",
    "costa rica": "cr", "panama": "pa", "honduras": "hn",
    "montenegro": "me", "north macedonia": "mk", "bulgaria": "bg",
    "finland": "fi", "iceland": "is", "new zealand": "nz",
    "south africa": "za", "gabon": "ga", "gambia": "gm", "zambia": "zm",
}


def country_flag_icon(nat: Any) -> html.Img | html.Span:
    """Retorna ícone real da bandeira do país (PNG via flagcdn.com) com tooltip."""
    label = str(nat).strip() if (nat is not None and pd.notna(nat) and str(nat).strip()) else ""
    code = COUNTRY_ISO2.get(label.lower())
    if code:
        return html.Img(
            src=f"https://flagcdn.com/w40/{code}.png",
            alt=label,
            title=label,
            style={
                "width": "22px",
                "height": "15px",
                "objectFit": "cover",
                "borderRadius": "2.5px",
                "boxShadow": "0 1px 3px rgba(0,0,0,0.22)",
                "display": "block",
                "flexShrink": "0",
            },
        )
    return html.Span(
        "🏳",
        title=label or "Nacionalidade não informada",
        style={"fontSize": "14px", "lineHeight": "1"},
    )


def get_card_tier(nota: float) -> tuple[str, dict[str, str]]:
    """Retorna (tier_name, fundo suave) para a cartinha: Bronze, Prata, Ouro ou Diamante."""
    if nota >= 8.20:
        return "diamond", {
            "background": "linear-gradient(165deg, #f2fbff 0%, #e0f5ff 52%, #c7ebff 100%)",
            "color": "#0b2235",
        }
    if nota >= 7.30:
        return "gold", {
            "background": "linear-gradient(165deg, #fffdf4 0%, #fdf2cc 54%, #f6e19b 100%)",
            "color": "#1e1a0b",
        }
    if nota >= 6.60:
        return "silver", {
            "background": "linear-gradient(165deg, #ffffff 0%, #f1f5f9 55%, #e2e8f0 100%)",
            "color": "#0f1f2b",
        }
    return "bronze", {
        "background": "linear-gradient(165deg, #fdf8f4 0%, #f5e2d0 55%, #e9c7a6 100%)",
        "color": "#26160a",
    }


STATUS_THEMES: dict[str, dict[str, str]] = {
    "Fica": {"primary": "#009739", "dark": "#005a22", "glow": "rgba(0, 151, 57, 0.20)"},
    "Renova": {"primary": "#0d9488", "dark": "#094e4a", "glow": "rgba(13, 148, 136, 0.22)"},
    "Compra": {"primary": "#0891b2", "dark": "#155e75", "glow": "rgba(8, 145, 178, 0.22)"},
    "Vende": {"primary": "#2563eb", "dark": "#1e3a8a", "glow": "rgba(37, 99, 235, 0.20)"},
    "Empresta": {"primary": "#d97706", "dark": "#92400e", "glow": "rgba(217, 119, 6, 0.22)"},
    "Libera": {"primary": "#dc2626", "dark": "#991b1b", "glow": "rgba(220, 38, 38, 0.22)"},
    "Alvo": {"primary": "#7c3aed", "dark": "#4c1d95", "glow": "rgba(124, 58, 237, 0.22)"},
}


def dominant_foot_icon(pe_dominante: Any) -> html.Img:
    """Ícone SVG com 2 silhuetas de pés: contorno limpo, preenchido de verde o pé dominante (ou ambos)."""
    raw = str(pe_dominante or "").strip().lower()
    left_fill = "#10b981" if ("esqu" in raw or "left" in raw or "ambi" in raw or "both" in raw) else "none"
    right_fill = "#10b981" if ("dire" in raw or "right" in raw or "ambi" in raw or "both" in raw) else "none"
    title_txt = (
        f"Pé dominante: {pe_dominante}"
        if (pe_dominante and pd.notna(pe_dominante))
        else "Pé dominante: não informado"
    )

    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 36 28' width='24' height='19'>"
        f"<path d='M11 4 C7 4 5 8 6 13 C6.5 16 7.5 19 8.5 22 C9.2 24 12.5 24 13 21.5 "
        f"C13.5 19 13 15 13.5 12 C14 8 14 4 11 4 Z' fill='{left_fill}' stroke='#0f1f2b' stroke-width='1.9'/>"
        f"<path d='M25 4 C29 4 31 8 30 13 C29.5 16 28.5 19 27.5 22 C26.8 24 23.5 24 23 21.5 "
        f"C22.5 19 23 15 22.5 12 C22 8 22 4 25 4 Z' fill='{right_fill}' stroke='#0f1f2b' stroke-width='1.9'/>"
        "</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return html.Img(
        src=f"data:image/svg+xml;base64,{b64}",
        alt=title_txt,
        title=title_txt,
        style={"width": "24px", "height": "19px", "display": "block", "flexShrink": "0"},
    )


def render_eafc_planner_card(
    p: pd.Series,
    pos_code: str,
    idx_p: int,
    score_col: str,
    status_options: list[dict[str, str]],
) -> html.Div:
    """Card moderno do jogador no Planejador com moldura de status, foto em destaque e link ao lado do nome."""
    pid = str(p["player_id"])
    st = str(p["plan_status"])
    nota = float(p.get(score_col, 6.5))
    exp_soon = is_contract_expiring_soon(p.get("fim_contrato"))
    idade = p.get("idade")
    is_youth = is_youth_player(p)
    is_loaned = bool(p.get("is_loaned", False))

    tier_name, tier_style = get_card_tier(nota)
    theme = STATUS_THEMES.get(st, STATUS_THEMES["Fica"])
    primary = theme["primary"]
    dark = theme["dark"]
    glow = theme["glow"]

    ct_val = p.get("fim_contrato")
    ct_txt = str(ct_val)[:7] if (ct_val is not None and pd.notna(ct_val) and str(ct_val).strip()) else "—"

    foto = p.get("foto_url")
    avatar_inner = (
        html.Img(
            src=str(foto),
            alt=str(p["nome"]),
            style={
                "width": "86px",
                "height": "86px",
                "borderRadius": "50%",
                "objectFit": "cover",
                "objectPosition": "top center",
                "display": "block",
                "background": "#e2e8f0",
            },
        )
        if foto and pd.notna(foto) and str(foto).strip()
        else html.Div(
            player_initials(str(p["nome"])),
            style={
                "width": "86px",
                "height": "86px",
                "borderRadius": "50%",
                "background": f"linear-gradient(145deg, {dark}, {primary})",
                "color": "#ffffff",
                "fontSize": "26px",
                "fontWeight": "900",
                "display": "flex",
                "alignItems": "center",
                "justifyContent": "center",
            },
        )
    )

    photo_section = html.Div(
        [
            html.Div(
                avatar_inner,
                style={
                    "width": "92px",
                    "height": "92px",
                    "borderRadius": "50%",
                    "padding": "3px",
                    "background": f"linear-gradient(135deg, {primary}, {dark})",
                    "boxShadow": f"0 0 0 3px {glow}, 0 6px 14px rgba(15, 23, 42, 0.14)",
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "center",
                },
            ),
            html.Span(
                "🔄 EMPRÉSTIMO" if is_loaned else "🌱 BASE",
                style={
                    "position": "absolute",
                    "bottom": "-6px",
                    "left": "50%",
                    "transform": "translateX(-50%)",
                    "fontSize": "8.5px",
                    "fontWeight": "900",
                    "letterSpacing": "0.04em",
                    "color": "#0e7490" if is_loaned else "#005a22",
                    "background": "#ecfeff" if is_loaned else "#dcfce7",
                    "border": "1px solid rgba(8, 145, 178, 0.4)" if is_loaned else "1px solid rgba(0, 151, 57, 0.35)",
                    "padding": "1px 7px",
                    "borderRadius": "999px",
                    "whiteSpace": "nowrap",
                    "boxShadow": "0 2px 4px rgba(0,0,0,0.10)",
                },
            )
            if (is_loaned or is_youth)
            else None,
        ],
        style={
            "position": "relative",
            "display": "flex",
            "justifyContent": "center",
            "margin": "8px 0 10px 0",
        },
    )

    # Faixa de Nota + Posição | Bandeira + Pé dominante
    stats_ribbon = html.Div(
        [
            html.Div(
                [
                    html.Span(
                        f"{nota:.1f}",
                        style={
                            "display": "inline-block",
                            "transform": "skewX(10deg)",
                            "fontSize": "17px",
                            "fontWeight": "900",
                            "fontStyle": "italic",
                            "color": "#ffffff",
                            "lineHeight": "1",
                        },
                    )
                ],
                style={
                    "background": f"linear-gradient(135deg, {primary} 0%, {dark} 100%)",
                    "padding": "4px 10px",
                    "borderRadius": "5px",
                    "transform": "skewX(-10deg)",
                    "boxShadow": "0 2px 6px rgba(0,0,0,0.16)",
                },
            ),
            html.Div(
                [
                    html.Span(
                        pos_code,
                        style={
                            "display": "inline-block",
                            "transform": "skewX(10deg)",
                            "fontSize": "11.5px",
                            "fontWeight": "900",
                            "fontStyle": "italic",
                            "color": "#0f1f2b",
                            "lineHeight": "1",
                        },
                    )
                ],
                style={
                    "background": "rgba(15, 31, 43, 0.08)",
                    "padding": "4px 8px",
                    "borderRadius": "4px",
                    "transform": "skewX(-10deg)",
                },
            ),
            html.Span(
                "",
                style={"width": "1px", "height": "16px", "background": "rgba(15, 31, 43, 0.18)", "margin": "0 2px"},
            ),
            country_flag_icon(p.get("nacionalidade")),
            dominant_foot_icon(p.get("pe_dominante")),
        ],
        style={
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "center",
            "gap": "6px",
            "marginBottom": "8px",
        },
    )

    # Nome do jogador + botão ↗ de perfil ao lado do nome
    name_row = html.Div(
        [
            html.Span(
                str(p["nome"]),
                title=str(p["nome"]),
                style={
                    "fontSize": "14px",
                    "fontWeight": "900",
                    "fontStyle": "italic",
                    "color": "#0c1b2a",
                    "whiteSpace": "nowrap",
                    "overflow": "hidden",
                    "textOverflow": "ellipsis",
                    "maxWidth": "148px",
                },
            ),
            player_link_btn(pid, pos_code, f"card_{pos_code}_{idx_p}"),
        ],
        style={
            "display": "flex",
            "alignItems": "center",
            "justifyContent": "center",
            "gap": "6px",
            "marginBottom": "6px",
        },
    )

    # Divisória elegante com detalhe central na cor do status
    divider = html.Div(
        html.Div(
            style={
                "width": "30px",
                "height": "3px",
                "borderRadius": "999px",
                "background": primary,
                "margin": "0 auto",
            }
        ),
        style={
            "borderTop": "1px solid rgba(15, 31, 43, 0.12)",
            "margin": "2px 6px 8px 6px",
            "paddingTop": "0",
            "position": "relative",
        },
    )

    # Grid 3 colunas: IDADE | VALOR | CONTRATO
    meta_grid = html.Div(
        [
            html.Div(
                [
                    html.Div("IDADE", style={"fontSize": "8.5px", "fontWeight": "800", "letterSpacing": "0.04em", "color": "#526573", "fontStyle": "italic"}),
                    html.Div(fmt_int(idade), style={"fontSize": "12.5px", "fontWeight": "900", "color": "#0c1b2a", "fontStyle": "italic"}),
                ],
                style={"borderRight": "1px solid rgba(15, 31, 43, 0.12)", "paddingRight": "4px"},
            ),
            html.Div(
                [
                    html.Div("VALOR", style={"fontSize": "8.5px", "fontWeight": "800", "letterSpacing": "0.04em", "color": "#526573", "fontStyle": "italic"}),
                    html.Div(format_currency_eur(p.get("valor_mercado_eur")), style={"fontSize": "12px", "fontWeight": "900", "color": "#0c1b2a", "fontStyle": "italic"}),
                ],
                style={"borderRight": "1px solid rgba(15, 31, 43, 0.12)", "padding": "0 4px"},
            ),
            html.Div(
                [
                    html.Button(
                        "EMPRÉSTIMO" if is_loaned else "CONTRATO",
                        id={"type": "planner-loan-toggle", "pid": pid},
                        n_clicks=0,
                        title="Clique para alternar entre Contrato definitivo e Empréstimo (opções Compra / Libera)",
                        style={
                            "background": "#ecfeff" if is_loaned else "transparent",
                            "border": "1px solid rgba(8, 145, 178, 0.4)" if is_loaned else "none",
                            "borderRadius": "4px",
                            "padding": "0 4px" if is_loaned else "0",
                            "fontSize": "8.5px",
                            "fontWeight": "800",
                            "letterSpacing": "0.04em",
                            "color": "#0e7490" if is_loaned else "#526573",
                            "fontStyle": "italic",
                            "cursor": "pointer",
                        },
                    ),
                    html.Div(
                        ct_txt + (" ⚠" if (exp_soon and not is_loaned) else ""),
                        style={
                            "fontSize": "11px",
                            "fontWeight": "900",
                            "fontStyle": "italic",
                            "color": "#0e7490" if is_loaned else ("#c81e1e" if exp_soon else "#0c1b2a"),
                        },
                    ),
                ],
                style={"paddingLeft": "4px"},
            ),
        ],
        style={
            "display": "grid",
            "gridTemplateColumns": "0.75fr 1.1fr 1.2fr",
            "textAlign": "center",
            "alignItems": "center",
            "marginBottom": "10px",
        },
    )

    return html.Div(
        [
            # Topo da moldura de status (banner full-width sem botão de perfil)
            html.Div(
                [
                    html.Span("///", style={"fontSize": "9px", "opacity": "0.45", "letterSpacing": "1px"}),
                    html.Span(
                        st.upper(),
                        style={
                            "fontSize": "12px",
                            "fontWeight": "900",
                            "fontStyle": "italic",
                            "letterSpacing": "0.08em",
                            "color": "#ffffff",
                        },
                    ),
                    html.Span("///", style={"fontSize": "9px", "opacity": "0.45", "letterSpacing": "1px"}),
                ],
                style={
                    "width": "100%",
                    "boxSizing": "border-box",
                    "alignSelf": "stretch",
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "space-between",
                    "background": f"linear-gradient(90deg, {dark} 0%, {primary} 50%, {dark} 100%)",
                    "padding": "6px 12px",
                    "borderRadius": "11px 11px 0 0",
                    "color": "#ffffff",
                },
            ),
            # Corpo do card
            html.Div(
                [
                    photo_section,
                    stats_ribbon,
                    name_row,
                    divider,
                    meta_grid,
                    # Seletor de status arredondado com borda na cor do status
                    html.Div(
                        dcc.Dropdown(
                            id={"type": "planner-status-dd", "pid": pid},
                            options=status_options,
                            value=st,
                            clearable=False,
                            style={"fontSize": "12px", "color": "#0c1b2a", "fontWeight": "700"},
                        ),
                        style={
                            "marginBottom": "8px",
                            "border": f"1.5px solid {primary}",
                            "borderRadius": "9px",
                            "background": "#ffffff",
                            "padding": "1px",
                        },
                    ),
                    # Botão Procurar Substituto com gradiente do status
                    html.Button(
                        [
                            html.Span("🔍", style={"fontSize": "12px"}),
                            html.Span("|", style={"opacity": "0.45", "margin": "0 7px", "fontWeight": "400"}),
                            html.Span("Substituto", style={"fontStyle": "italic", "fontWeight": "900", "letterSpacing": "0.02em"}),
                        ],
                        id={"type": "planner-find-sub-btn", "pid": pid},
                        n_clicks=0,
                        style={
                            "width": "100%",
                            "padding": "7px 8px",
                            "borderRadius": "9px",
                            "border": "none",
                            "background": f"linear-gradient(90deg, {primary} 0%, {dark} 52%, {primary} 100%)",
                            "color": "#ffffff",
                            "fontSize": "12px",
                            "cursor": "pointer",
                            "display": "flex",
                            "alignItems": "center",
                            "justifyContent": "center",
                            "boxShadow": f"0 3px 8px {glow}",
                        },
                        title="Procurar jogadores similares para substituir este atleta",
                    ),
                ],
                style={
                    "width": "100%",
                    "boxSizing": "border-box",
                    "padding": "6px 10px 10px 10px",
                    "display": "flex",
                    "flexDirection": "column",
                    "flex": "1",
                },
            ),
        ],
        className=f"planner-player-row eafc-card eafc-{tier_name}",
        draggable="true",
        **{"data-pid": pid},
        style={
            **tier_style,
            "width": "204px",
            "borderRadius": "14px",
            "border": f"2.5px solid {primary}",
            "boxShadow": f"0 6px 18px {glow}, 0 2px 6px rgba(15, 23, 42, 0.08)",
            "padding": "0",
            "display": "flex",
            "flexDirection": "column",
            "alignItems": "stretch",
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
                    "width": "48px",
                    "height": "48px",
                    "borderRadius": "50%",
                    "border": "2px dashed #009739",
                    "color": "#009739",
                    "fontSize": "28px",
                    "fontWeight": "700",
                    "display": "flex",
                    "alignItems": "center",
                    "justifyContent": "center",
                    "marginBottom": "10px",
                },
            ),
            html.Div("Adicionar", style={"fontSize": "13px", "fontWeight": "800", "color": "#007A2E"}),
            html.Div(pos_name, style={"fontSize": "11.5px", "color": "#5b6e63", "fontWeight": "600"}),
        ],
        id={"type": "planner-add-blank-card", "pos": pos_code},
        n_clicks=0,
        title=f"Buscar e adicionar reforço para {pos_name} ({pos_code})",
        style={
            "width": "204px",
            "minHeight": "342px",
            "borderRadius": "14px",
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
