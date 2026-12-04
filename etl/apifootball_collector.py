from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx

from config.loader import ROOT_DIR
from db.database import Database


API_FOOTBALL_BASE = "https://v3.football.api-sports.io"

# IDs oficiais das 9 ligas prioritárias na API-Football (v3)
APIFOOTBALL_LEAGUE_IDS: dict[str, int] = {
    "ENG_1": 39,   # Premier League
    "GER_1": 78,   # Bundesliga
    "ESP_1": 140,  # LaLiga
    "ITA_1": 135,  # Serie A
    "FRA_1": 61,   # Ligue 1
    "BRA_1": 71,   # Brasileirão Série A
    "POR_1": 94,   # Liga Portugal
    "ARG_1": 128,  # Liga Profesional Argentina
    "BRA_2": 72,   # Brasileirão Série B
}


def get_apifootball_key() -> str | None:
    """Lê API_FOOTBALL_KEY do ambiente ou do arquivo .env na raiz do projeto."""
    key = os.getenv("API_FOOTBALL_KEY", "").strip()
    if key:
        return key

    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "API_FOOTBALL_KEY":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return None


def _map_apifootball_position(pos_name: str | None) -> str:
    p = str(pos_name or "").strip().lower()
    if "goal" in p:
        return "GL"
    if "defend" in p:
        return "ZG"
    if "midfield" in p:
        return "MEI"
    if "attack" in p or "forward" in p:
        return "CT"
    return "MEI"


def _parse_height_cm(height_str: Any) -> int | None:
    if not height_str:
        return None
    digits = "".join(ch for ch in str(height_str) if ch.isdigit())
    return int(digits) if digits else None


def sync_apifootball_league(
    db: Database,
    liga_id: str,
    season: str = "2026",
    max_pages: int = 10,
    timeout: float = 20.0,
) -> int:
    """
    Coleta estatísticas reais da API-Football v3 para uma liga/temporada.
    Respeita max_pages para proteger a cota do plano gratuito (100 req/dia).
    """
    api_key = get_apifootball_key()
    if not api_key:
        raise RuntimeError(
            "Chave API_FOOTBALL_KEY não encontrada. Crie um arquivo .env na raiz com API_FOOTBALL_KEY=sua_chave."
        )

    league_num = APIFOOTBALL_LEAGUE_IDS.get(liga_id)
    if not league_num:
        raise ValueError(f"Liga '{liga_id}' não mapeada para API-Football.")

    headers = {"x-apisports-key": api_key}
    records: list[dict[str, Any]] = []
    page = 1

    while page <= max_pages:
        resp = httpx.get(
            f"{API_FOOTBALL_BASE}/players",
            headers=headers,
            params={"league": league_num, "season": int(season), "page": page},
            timeout=timeout,
        )
        resp.raise_for_status()
        payload = resp.json()

        errors = payload.get("errors")
        if errors:
            raise RuntimeError(f"Erro API-Football: {errors}")

        for entry in payload.get("response", []):
            p_info = entry.get("player", {})
            stats_list = entry.get("statistics", [])
            if not stats_list:
                continue
            st = stats_list[0]

            games = st.get("games", {}) or {}
            shots = st.get("shots", {}) or {}
            goals = st.get("goals", {}) or {}
            passes = st.get("passes", {}) or {}
            tackles = st.get("tackles", {}) or {}
            duels = st.get("duels", {}) or {}
            dribbles = st.get("dribbles", {}) or {}
            fouls = st.get("fouls", {}) or {}
            cards = st.get("cards", {}) or {}
            penalty = st.get("penalty", {}) or {}

            jogos = int(games.get("appearences") or 0)
            if jogos == 0:
                continue
            minutos = int(games.get("minutes") or 0)
            gols = int(goals.get("total") or 0)
            finalizacoes = int(shots.get("total") or 0)
            chutes_certos = int(shots.get("on") or 0)
            duels_total = int(duels.get("total") or 0)
            duels_won = int(duels.get("won") or 0)
            saves = goals.get("saves")
            conceded = goals.get("conceded")

            defesas_pct = None
            if saves is not None and conceded is not None and (int(saves) + int(conceded)) > 0:
                defesas_pct = round((int(saves) / (int(saves) + int(conceded))) * 100.0, 1)

            records.append(
                {
                    "player_id": f"af_{p_info.get('id')}",
                    "temporada": str(season),
                    "liga_id": liga_id,
                    "foto_url": p_info.get("photo"),
                    "source": "api_football",
                    # 1. DADOS
                    "nome": str(p_info.get("name", "")).strip(),
                    "nacionalidade": str(p_info.get("nationality") or ""),
                    "idade": p_info.get("age"),
                    "altura_cm": _parse_height_cm(p_info.get("height")),
                    "posicao": _map_apifootball_position(games.get("position")),
                    "clube": str((st.get("team") or {}).get("name") or "Sem Clube"),
                    # 2. PARTIDAS
                    "jogos": jogos,
                    "jogos_titular": int(games.get("lineups") or 0),
                    "minutos_por_jogo": round(minutos / jogos, 1),
                    "minutos_totais": minutos,
                    # 4. ATACANDO
                    "gols": gols,
                    "frequencia_gols_min": round(minutos / gols, 1) if gols > 0 else None,
                    "gols_por_jogo": round(gols / jogos, 2),
                    "finalizacoes": finalizacoes,
                    "chutes_certos_por_jogo": round(chutes_certos / jogos, 2),
                    "conversao_gols_pct": round((gols / finalizacoes) * 100.0, 1) if finalizacoes > 0 else 0.0,
                    "penaltis_sofridos": int(penalty.get("won") or 0),
                    # 5. PASSE
                    "assistencias": int(goals.get("assists") or 0),
                    "passes_decisivos": round(float(passes.get("key") or 0) / jogos, 2),
                    "passes_certos_pct": float(passes.get("accuracy") or 0.0),
                    # 6. DEFENDENDO
                    "interceptacoes": round(float(tackles.get("interceptions") or 0) / jogos, 2),
                    "desarmes_por_jogo": round(float(tackles.get("total") or 0) / jogos, 2),
                    "chutes_bloqueados_por_jogo": round(float(tackles.get("blocks") or 0) / jogos, 2),
                    "penaltis_cometidos": int(penalty.get("commited") or 0),
                    "defesas_pct": defesas_pct,
                    "gols_sofridos": int(conceded) if conceded is not None else None,
                    # 7. OUTROS
                    "dribles_certos_jogo": round(float(dribbles.get("success") or 0) / jogos, 2),
                    "disputas_vencidas_pct": round((duels_won / duels_total) * 100.0, 1) if duels_total > 0 else 0.0,
                    "faltas_por_jogo": round(float(fouls.get("committed") or 0) / jogos, 2),
                    "faltas_sofridas_jogo": round(float(fouls.get("drawn") or 0) / jogos, 2),
                    # 8. CARTÕES
                    "cartoes_amarelos": int(cards.get("yellow") or 0),
                    "cartoes_vermelhos_2am": int(cards.get("yellowred") or 0),
                    "cartoes_vermelhos": int(cards.get("red") or 0),
                }
            )

        paging = payload.get("paging", {}) or {}
        if page >= int(paging.get("total", 1)):
            break
        page += 1

    return db.upsert_player_seasons(records)
