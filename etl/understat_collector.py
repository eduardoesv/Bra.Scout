from __future__ import annotations

import json
import re
import unicodedata
from typing import Any

import httpx

from db.database import Database


UNDERSTAT_LEAGUE_MAP: dict[str, str] = {
    "ENG_1": "EPL",
    "ESP_1": "La_liga",
    "GER_1": "Bundesliga",
    "ITA_1": "Serie_A",
    "FRA_1": "Ligue_1",
}


def _slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", norm.lower()).strip("_")


def _map_understat_position(pos_str: str) -> str:
    """Converte códigos de posição do Understat (ex.: 'F M S', 'D', 'GK', 'AMC') para as 7 posições do BraScout."""
    tokens = [t.strip().upper() for t in str(pos_str or "").replace(",", " ").split() if t.strip()]
    primary = tokens[0] if tokens else "M"
    if primary == "GK":
        return "GL"
    if primary in ("DC", "D"):
        return "ZG"
    if primary in ("DL", "DR", "DML", "DMR"):
        return "LT"
    if primary in ("DMC", "DM"):
        return "VOL"
    if primary in ("AMC", "MC", "M"):
        return "MEI"
    if primary in ("AML", "AMR", "ML", "MR", "FWL", "FWR"):
        return "PT"
    if primary in ("FW", "F", "S"):
        return "CT"
    return "MEI"


def fetch_understat_league_players(liga_id: str, season: str = "2026", timeout: float = 20.0) -> list[dict[str, Any]]:
    """
    Coleta estatísticas reais de jogadores de uma liga no Understat.
    Nota: no Understat, season='2026' corresponde à temporada 2026/27.
    """
    league_slug = UNDERSTAT_LEAGUE_MAP.get(liga_id)
    if not league_slug:
        raise ValueError(f"Liga '{liga_id}' não suportada pelo Understat. Disponíveis: {list(UNDERSTAT_LEAGUE_MAP)}")

    url = f"https://understat.com/league/{league_slug}/{season}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    resp = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()

    match = re.search(r"playersData\s*=\s*JSON\.parse\('([^']+)'\)", resp.text)
    if not match:
        # Tenta também o endpoint JSON interno se o HTML mudou
        api_resp = httpx.get(
            f"https://understat.com/getLeagueData/{league_slug}/{season}",
            headers={**headers, "X-Requested-With": "XMLHttpRequest"},
            timeout=timeout,
            follow_redirects=True,
        )
        if api_resp.status_code == 200 and api_resp.text.strip().startswith("{"):
            payload = api_resp.json()
            raw_players = payload.get("players", [])
        else:
            raise RuntimeError(
                "Understat retornou página protegida/indisponível para requisição direta. "
                "Use a API-Football (.env) ou Importação CSV na tela Base / GFR."
            )
    else:
        decoded = match.group(1).encode("utf-8").decode("unicode_escape")
        raw_players = json.loads(decoded)

    records: list[dict[str, Any]] = []
    for item in raw_players:
        nome = str(item.get("player_name", "")).strip()
        if not nome:
            continue

        jogos = int(float(item.get("games", 0) or 0))
        minutos = int(float(item.get("time", 0) or 0))
        gols = int(float(item.get("goals", 0) or 0))
        xg = round(float(item.get("xG", 0.0) or 0.0), 2)
        assistencias = int(float(item.get("assists", 0) or 0))
        xa = round(float(item.get("xA", 0.0) or 0.0), 2)
        finalizacoes = int(float(item.get("shots", 0) or 0))
        key_passes = int(float(item.get("key_passes", 0) or 0))
        yellow = int(float(item.get("yellow_cards", 0) or 0))
        red = int(float(item.get("red_cards", 0) or 0))
        clube = str(item.get("team_title", "")).split(",")[0].strip() or "Sem Clube"
        pos = _map_understat_position(str(item.get("position", "")))

        min_por_jogo = round(minutos / jogos, 1) if jogos > 0 else 0.0
        gols_por_jogo = round(gols / jogos, 2) if jogos > 0 else 0.0
        freq_gols = round(minutos / gols, 1) if gols > 0 else None
        conversao = round((gols / finalizacoes) * 100.0, 1) if finalizacoes > 0 else 0.0
        passes_decisivos_jogo = round(key_passes / jogos, 2) if jogos > 0 else 0.0

        understat_id = str(item.get("id", "")).strip()
        player_id = f"us_{understat_id}" if understat_id else _slugify(f"{nome}_{clube}")

        records.append(
            {
                "player_id": player_id,
                "temporada": str(season),
                "liga_id": liga_id,
                "source": "understat",
                "nome": nome,
                "posicao": pos,
                "clube": clube,
                "jogos": jogos,
                "jogos_titular": jogos,
                "minutos_por_jogo": min_por_jogo,
                "minutos_totais": minutos,
                "gols": gols,
                "xg": xg,
                "frequencia_gols_min": freq_gols,
                "gols_por_jogo": gols_por_jogo,
                "finalizacoes": finalizacoes,
                "conversao_gols_pct": conversao,
                "assistencias": assistencias,
                "xa": xa,
                "passes_decisivos": passes_decisivos_jogo,
                "cartoes_amarelos": yellow,
                "cartoes_vermelhos": red,
            }
        )

    return records


def sync_understat_league(db: Database, liga_id: str, season: str = "2026") -> int:
    """Coleta e salva no banco local os jogadores reais de uma liga do Understat."""
    records = fetch_understat_league_players(liga_id=liga_id, season=season)
    return db.upsert_player_seasons(records)
