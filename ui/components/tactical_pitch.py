from __future__ import annotations

from typing import Any

import pandas as pd
from dash import dcc, html

from ui.components.formatters import player_initials


# Formações com 11 slots: (slot_id, label, pos_pref, x_pct, y_pct)
FORMATIONS: dict[str, list[tuple[str, str, str, int, int]]] = {
    "4-3-3": [
        ("GL", "GL", "GL", 50, 89),
        ("LE", "LE", "LT", 16, 70),
        ("ZGE", "ZG", "ZG", 38, 72),
        ("ZGD", "ZG", "ZG", 62, 72),
        ("LD", "LD", "LT", 84, 70),
        ("VOL", "VOL", "VOL", 50, 52),
        ("ME1", "MEI", "MEI", 24, 46),
        ("ME2", "MEI", "MEI", 76, 46),
        ("PE", "PE", "PT", 18, 20),
        ("CA", "CA", "CT", 50, 15),
        ("PD", "PD", "PT", 82, 20),
    ],
    "4-2-3-1": [
        ("GL", "GL", "GL", 50, 89),
        ("LE", "LE", "LT", 16, 71),
        ("ZGE", "ZG", "ZG", 38, 73),
        ("ZGD", "ZG", "ZG", 62, 73),
        ("LD", "LD", "LT", 84, 71),
        ("VOL1", "VOL", "VOL", 36, 54),
        ("VOL2", "VOL", "VOL", 64, 54),
        ("PE", "PE", "PT", 18, 34),
        ("MEI", "MEI", "MEI", 50, 34),
        ("PD", "PD", "PT", 82, 34),
        ("CA", "CA", "CT", 50, 14),
    ],
    "4-4-2": [
        ("GL", "GL", "GL", 50, 89),
        ("LE", "LE", "LT", 16, 71),
        ("ZGE", "ZG", "ZG", 38, 73),
        ("ZGD", "ZG", "ZG", 62, 73),
        ("LD", "LD", "LT", 84, 71),
        ("ME", "ME", "PT", 16, 46),
        ("VOL", "VOL", "VOL", 39, 49),
        ("MC", "MEI", "MEI", 61, 49),
        ("MD", "MD", "PT", 84, 46),
        ("CA1", "CA", "CT", 37, 18),
        ("CA2", "CA", "CT", 63, 18),
    ],
    "3-5-2": [
        ("GL", "GL", "GL", 50, 89),
        ("ZGE", "ZG", "ZG", 25, 73),
        ("ZGC", "ZG", "ZG", 50, 75),
        ("ZGD", "ZG", "ZG", 75, 73),
        ("AE", "AL-E", "LT", 14, 48),
        ("VOL", "VOL", "VOL", 36, 52),
        ("MEI1", "MEI", "MEI", 50, 39),
        ("MEI2", "MEI", "MEI", 64, 52),
        ("AD", "AL-D", "LT", 86, 48),
        ("CA1", "CA", "CT", 37, 18),
        ("CA2", "CA", "CT", 63, 18),
    ],
    "4-1-4-1": [
        ("GL", "GL", "GL", 50, 89),
        ("LE", "LE", "LT", 16, 71),
        ("ZGE", "ZG", "ZG", 38, 73),
        ("ZGD", "ZG", "ZG", 62, 73),
        ("LD", "LD", "LT", 84, 71),
        ("VOL", "VOL", "VOL", 50, 56),
        ("PE", "PE", "PT", 15, 36),
        ("ME1", "MEI", "MEI", 38, 39),
        ("ME2", "MEI", "MEI", 62, 39),
        ("PD", "PD", "PT", 85, 36),
        ("CA", "CA", "CT", 50, 15),
    ],
    "3-4-3": [
        ("GL", "GL", "GL", 50, 89),
        ("ZGE", "ZG", "ZG", 25, 73),
        ("ZGC", "ZG", "ZG", 50, 75),
        ("ZGD", "ZG", "ZG", 75, 73),
        ("AE", "AL-E", "LT", 16, 49),
        ("VOL", "VOL", "VOL", 39, 51),
        ("MC", "MEI", "MEI", 61, 51),
        ("AD", "AL-D", "LT", 84, 49),
        ("PE", "PE", "PT", 20, 20),
        ("CA", "CA", "CT", 50, 15),
        ("PD", "PD", "PT", 80, 20),
    ],
}

# Regras estritas de compatibilidade posicional para o preenchimento automático
# (nunca coloca jogador de linha no gol, nem atacante na zaga/volância)
POSITION_COMPATIBILITY: dict[str, list[str]] = {
    "GL": ["GL"],
    "ZG": ["ZG", "VOL", "LT"],
    "LT": ["LT", "ZG", "PT"],
    "VOL": ["VOL", "MEI", "ZG"],
    "MEI": ["MEI", "VOL", "PT"],
    "PT": ["PT", "CT", "MEI"],
    "CT": ["CT", "PT", "MEI"],
}


def auto_fill_lineup(
    planned_df: pd.DataFrame,
    formation: str,
    score_col: str = "nota_ponderada",
    existing_lineup: dict[str, list[str]] | None = None,
) -> dict[str, list[str]]:
    """
    Preenche automaticamente APENAS as vagas em aberto, respeitando rigorosamente
    a posição de origem (e compatibilidade secundária segura) + melhor desempenho e minutagem.
    Se não houver jogador compatível, deixa a vaga vazia em vez de improvisar absurdos.
    """
    slots = FORMATIONS.get(formation, FORMATIONS["4-3-3"])
    valid_pids = set(planned_df["player_id"].astype(str).tolist()) if not planned_df.empty else set()
    lineup: dict[str, list[str]] = {}
    used_players: set[str] = set()

    for slot_id, _lbl, _pos_pref, _x, _y in slots:
        cur = [pid for pid in ((existing_lineup or {}).get(slot_id) or []) if pid in valid_pids]
        lineup[slot_id] = list(cur)
        used_players.update(cur)

    if planned_df.empty:
        return lineup

    # Ordena por nota (desempenho) + minutagem (regularidade)
    pool = planned_df.sort_values(by=[score_col, "minutos_totais"], ascending=[False, False]).copy()

    def _pick_by_pos_list(allowed: list[str], exclude: set[str], limit: int = 1) -> list[str]:
        picked: list[str] = []
        for tier_pos in allowed:
            if len(picked) >= limit:
                break
            cands = pool[(pool["effective_pos"] == tier_pos) & (~pool["player_id"].astype(str).isin(exclude | set(picked)))]
            for pid in cands["player_id"].astype(str).head(limit - len(picked)).tolist():
                picked.append(pid)
        return picked

    # Passada 1A: titulares na POSIÇÃO EXATA primeiro (garante CT no CA, ZG na zaga, etc.)
    for slot_id, _lbl, pos_pref, _x, _y in slots:
        if len(lineup[slot_id]) >= 1:
            continue
        chosen = _pick_by_pos_list([pos_pref], used_players, limit=1)
        if chosen:
            lineup[slot_id].append(chosen[0])
            used_players.add(chosen[0])

    # Passada 1B: titulares em vagas ainda vazias usando compatibilidade secundária segura
    for slot_id, _lbl, pos_pref, _x, _y in slots:
        if len(lineup[slot_id]) >= 1:
            continue
        secondary = POSITION_COMPATIBILITY.get(pos_pref, [pos_pref])[1:]
        chosen = _pick_by_pos_list(secondary, used_players, limit=1)
        if chosen:
            lineup[slot_id].append(chosen[0])
            used_players.add(chosen[0])

    # Passada 2A: reservas na POSIÇÃO EXATA primeiro
    for slot_id, _lbl, pos_pref, _x, _y in slots:
        needed = max(0, 3 - len(lineup[slot_id]))
        if needed == 0:
            continue
        chosen = _pick_by_pos_list([pos_pref], used_players, limit=needed)
        for pid in chosen:
            lineup[slot_id].append(pid)
            used_players.add(pid)

    # Passada 2B: completa reservas restantes apenas com posições compatíveis
    for slot_id, _lbl, pos_pref, _x, _y in slots:
        needed = max(0, 3 - len(lineup[slot_id]))
        if needed == 0:
            continue
        secondary = POSITION_COMPATIBILITY.get(pos_pref, [pos_pref])[1:]
        chosen = _pick_by_pos_list(secondary, used_players, limit=needed)
        for pid in chosen:
            lineup[slot_id].append(pid)
            used_players.add(pid)

    return lineup


def render_tactical_pitch_panel(
    planned_df: pd.DataFrame,
    formation: str,
    lineup: dict[str, list[str]],
    selected_slot: str | None = None,
    show_backups: bool = True,
) -> html.Div:
    """Renderiza o painel lateral retrátil do Campo Tático (Foto circular no titular + nomes nos reservas)."""
    slots = FORMATIONS.get(formation, FORMATIONS["4-3-3"])
    if not selected_slot or selected_slot not in {s[0] for s in slots}:
        selected_slot = slots[0][0]

    players_by_id = {str(r["player_id"]): r for _, r in planned_df.iterrows()} if not planned_df.empty else {}

    # Botões de esquema tático
    formation_btns = [
        html.Button(
            f,
            id={"type": "pitch-formation-btn", "fmt": f},
            n_clicks=0,
            className="formation-pill active" if f == formation else "formation-pill",
        )
        for f in FORMATIONS
    ]

    # Nós dos 11 jogadores no campo
    slot_nodes = []
    for slot_id, lbl, _pos_pref, x_pct, y_pct in slots:
        assigned = [pid for pid in (lineup.get(slot_id) or []) if pid in players_by_id]
        starter = players_by_id.get(assigned[0]) if assigned else None
        backups = [players_by_id[pid] for pid in assigned[1:3]] if show_backups and len(assigned) > 1 else []

        if starter is not None:
            foto = starter.get("foto_url")
            s_name = str(starter["nome"])
            short_name = s_name.split()[-1] if len(s_name) > 14 else s_name
            circle_content = (
                html.Img(src=str(foto), alt=s_name, className="pitch-starter-img")
                if foto and pd.notna(foto) and str(foto).strip()
                else player_initials(s_name)
            )
            starter_label = short_name
        else:
            circle_content = lbl
            starter_label = f"+ {lbl}"

        backup_els = [
            html.Div(
                str(b["nome"]).split()[-1] if len(str(b["nome"])) > 14 else str(b["nome"]),
                className="pitch-backup-name",
                title=f"Reserva: {b['nome']}",
            )
            for b in backups
        ]

        slot_nodes.append(
            html.Button(
                [
                    html.Div(
                        circle_content,
                        className="pitch-starter-circle",
                        style={"width": "44px", "height": "44px", "fontSize": "11px"},
                    ),
                    html.Div(
                        starter_label,
                        className="pitch-starter-name",
                        style={"fontSize": "9.5px", "padding": "1px 5px"},
                    ),
                    *backup_els,
                ],
                id={"type": "pitch-slot-btn", "slot": slot_id},
                n_clicks=0,
                className="pitch-slot-node selected" if slot_id == selected_slot else "pitch-slot-node",
                style={"left": f"{x_pct}%", "top": f"{y_pct}%"},
                title=f"Clique para definir titular e reservas de {lbl}",
            )
        )

    # Editor compacto empilhado (uma vaga acima da outra, com nome completo legível)
    slot_label = next((s[1] for s in slots if s[0] == selected_slot), selected_slot)
    cur_assigned = lineup.get(selected_slot) or []
    player_opts = [
        {"label": f"{r['nome']} ({r['effective_pos']})", "value": str(r["player_id"])}
        for _, r in planned_df.sort_values("nome").iterrows()
    ]

    def _slot_row(label: str, dd_id: str, val: str | None, placeholder: str) -> html.Div:
        return html.Div(
            [
                html.Span(
                    label,
                    style={"fontSize": "10.5px", "color": "#cbd5e1", "fontWeight": "700", "width": "72px", "flexShrink": 0},
                ),
                html.Div(
                    dcc.Dropdown(
                        id=dd_id,
                        options=player_opts,
                        value=val,
                        placeholder=placeholder,
                        style={"color": "#0f1f17", "fontSize": "11.5px"},
                    ),
                    style={"flex": "1", "minWidth": 0},
                ),
            ],
            style={"display": "flex", "alignItems": "center", "gap": "8px"},
        )

    slot_editor = html.Div(
        [
            html.Div(
                f"Vaga selecionada: {slot_label} ({selected_slot})",
                style={"fontSize": "11px", "fontWeight": "800", "color": "#ffdf00", "marginBottom": "6px"},
            ),
            html.Div(
                [
                    _slot_row("Titular", "pitch-slot-starter-dd", cur_assigned[0] if len(cur_assigned) >= 1 else None, "Escolher titular..."),
                    _slot_row("1º Reserva", "pitch-slot-sub1-dd", cur_assigned[1] if len(cur_assigned) >= 2 else None, "Escolher 1º reserva..."),
                    _slot_row("2º Reserva", "pitch-slot-sub2-dd", cur_assigned[2] if len(cur_assigned) >= 3 else None, "Escolher 2º reserva..."),
                ],
                style={"display": "flex", "flexDirection": "column", "gap": "5px"},
            ),
        ],
        style={"background": "#12291e", "border": "1px solid #1e3b2c", "borderRadius": "9px", "padding": "8px 10px", "flexShrink": 0},
    )

    return html.Div(
        [
            html.Div(
                [
                    html.Div("Campo Tático", style={"fontWeight": "800", "fontSize": "13.5px", "color": "#f8fafc"}),
                    html.Div(
                        [
                            html.Button(
                                "⚡ Auto",
                                id="btn-pitch-autofill",
                                n_clicks=0,
                                className="btn-primary",
                                style={"padding": "4px 9px", "fontSize": "11px"},
                                title="Preenche apenas as vagas em aberto com as melhores notas do planejamento",
                            ),
                            html.Button(
                                "🗑 Limpar",
                                id="btn-pitch-clear",
                                n_clicks=0,
                                className="btn-secondary",
                                style={"padding": "4px 9px", "fontSize": "11px", "border": "1px solid #264836"},
                                title="Limpa todas as posições da escalação no campo",
                            ),
                        ],
                        style={"display": "flex", "gap": "6px"},
                    ),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "flexShrink": 0},
            ),
            html.Div(formation_btns, style={"display": "flex", "flexWrap": "wrap", "gap": "4px", "flexShrink": 0}),
            html.Div(
                dcc.Checklist(
                    id="pitch-show-backups-chk",
                    options=[{"label": " Mostrar reservas abaixo do titular", "value": "show"}],
                    value=["show"] if show_backups else [],
                    labelStyle={
                        "color": "#f8fafc",
                        "fontSize": "11.5px",
                        "fontWeight": "600",
                        "display": "inline-flex",
                        "alignItems": "center",
                        "gap": "6px",
                        "cursor": "pointer",
                    },
                    inputStyle={"accentColor": "#00c44f", "cursor": "pointer"},
                ),
                className="pitch-checkbox-wrap",
                style={"flexShrink": 0},
            ),
            html.Div(
                [
                    html.Div(className="pitch-midline"),
                    html.Div(className="pitch-center-circle"),
                    html.Div(className="pitch-box-top"),
                    html.Div(className="pitch-box-bottom"),
                    *slot_nodes,
                ],
                className="pitch-field",
                style={"flex": "1", "minHeight": "430px", "height": "auto", "margin": "2px 0"},
            ),
            slot_editor,
        ],
        className="tactical-pitch-panel",
        style={
            "position": "fixed",
            "top": "62px",
            "right": "0px",
            "bottom": "0px",
            "width": "410px",
            "zIndex": 1350,
            "borderRadius": "0",
            "borderTop": "none",
            "borderRight": "none",
            "borderBottom": "none",
            "overflowY": "auto",
            "display": "flex",
            "flexDirection": "column",
            "justifyContent": "flex-start",
            "gap": "8px",
            "padding": "10px 12px 12px",
        },
    )
