from __future__ import annotations

from dash import html


def player_link_btn(pid: str, pos: str, ctx_key: str, dark: bool = False) -> html.Button:
    """Botão compacto '↗' que direciona diretamente para o Perfil do Jogador."""
    cls = "ext-link-btn ext-link-btn-dark" if dark else "ext-link-btn"
    return html.Button(
        "↗",
        id={"type": "go-player-btn", "pid": str(pid), "pos": str(pos), "ctx": ctx_key},
        n_clicks=0,
        className=cls,
        title="Abrir perfil completo deste jogador",
        **{"data-tooltip": "Abrir Perfil do Jogador"},
    )


def club_link_btn(club: str, ctx_key: str, dark: bool = False) -> html.Button:
    """Botão compacto '↗' que direciona para o Planejador de Elenco deste clube."""
    cls = "ext-link-btn ext-link-btn-dark" if dark else "ext-link-btn"
    return html.Button(
        "↗",
        id={"type": "go-club-btn", "club": str(club), "ctx": ctx_key},
        n_clicks=0,
        className=cls,
        title=f"Abrir elenco do {club} no Planejador",
        **{"data-tooltip": f"Abrir elenco: {club}"},
    )


def league_link_btn(liga_id: str, ctx_key: str, dark: bool = False) -> html.Button:
    """Botão compacto '↗' que abre a Planilha filtrada por esta liga."""
    cls = "ext-link-btn ext-link-btn-dark" if dark else "ext-link-btn"
    return html.Button(
        "↗",
        id={"type": "go-league-btn", "liga": str(liga_id), "ctx": ctx_key},
        n_clicks=0,
        className=cls,
        title="Abrir Planilha filtrada por esta liga",
        **{"data-tooltip": "Ver jogadores desta liga na Planilha"},
    )
