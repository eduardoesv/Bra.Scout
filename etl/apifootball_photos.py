from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any

import httpx

from db.database import Database
from etl.apifootball_collector import get_apifootball_key


LIGA_TO_AF_COUNTRY: dict[str, str] = {
    "ENG_1": "England",
    "ENG_2": "England",
    "ESP_1": "Spain",
    "ITA_1": "Italy",
    "GER_1": "Germany",
    "FRA_1": "France",
    "POR_1": "Portugal",
    "NED_1": "Netherlands",
    "BRA_1": "Brazil",
    "BRA_2": "Brazil",
    "ARG_1": "Argentina",
    "BEL_1": "Belgium",
}


def _norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9\s]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def _match_player_in_squad(af_player: dict[str, Any], db_players: list[dict[str, Any]]) -> str | None:
    """Casa jogador retornado por /players/squads da API-Football com um player_id do clube no SQLite."""
    af_name = _norm(str(af_player.get("name") or ""))
    if not af_name:
        return None
    af_tokens = af_name.split()
    af_age = af_player.get("age")

    best_pid: str | None = None
    best_score = 0.0

    for p in db_players:
        db_name = _norm(str(p["nome"]))
        db_tokens = db_name.split()
        if not db_tokens:
            continue

        # 1. Match exato
        if af_name == db_name:
            return str(p["player_id"])

        score = SequenceMatcher(None, af_name, db_name).ratio()

        # 2. Match estilo "C. Cuesta" <-> "Carlos Cuesta" ou "L. Jardim" <-> "Leo Jardim"
        if len(af_tokens) >= 2 and len(db_tokens) >= 2:
            if af_tokens[-1] == db_tokens[-1] and af_tokens[0][0] == db_tokens[0][0]:
                score = max(score, 0.92)

        # 3. Match de apelido único (ex.: "Cuiabano", "Paulinho", "Pablo")
        if len(af_tokens) == 1 and af_tokens[0] in db_tokens and len(af_tokens[0]) >= 4:
            score = max(score, 0.86)
        elif len(db_tokens) == 1 and db_tokens[0] in af_tokens and len(db_tokens[0]) >= 4:
            score = max(score, 0.86)

        # Bônus/penalidade leve pela idade para desempatar homônimos
        if af_age is not None and p.get("idade") is not None:
            try:
                diff = abs(int(af_age) - int(p["idade"]))
                if diff <= 1:
                    score += 0.04
                elif diff >= 4:
                    score -= 0.15
            except (TypeError, ValueError):
                pass

        if score > best_score:
            best_score = score
            best_pid = str(p["player_id"])

    return best_pid if best_score >= 0.78 else None


def _search_apifootball_team_id(clube: str, liga_id: str, api_key: str, timeout: float = 10.0) -> int | None:
    hdr = {"x-apisports-key": api_key}
    expected_country = LIGA_TO_AF_COUNTRY.get(liga_id, "")

    # Tenta busca pelo nome completo; se não achar, tenta a primeira palavra forte
    queries = [clube]
    words = [w for w in re.split(r"[\s\-]+", clube) if len(w) >= 3 and w.lower() not in ("fc", "sc", "cf", "ac", "as", "rc", "cd", "ca", "afc", "real", "club", "clube")]
    if words and words[0].lower() != clube.lower():
        queries.append(words[0])

    norm_target = _norm(clube)
    for q in queries:
        try:
            r = httpx.get(
                "https://v3.football.api-sports.io/teams",
                params={"search": q},
                headers=hdr,
                timeout=timeout,
            )
            if r.status_code != 200:
                continue
            teams = r.json().get("response") or []
        except Exception:
            continue

        # Filtra times femininos/sub-20 quando possível
        candidates = [
            t["team"]
            for t in teams
            if t.get("team") and not str(t["team"].get("name", "")).endswith((" W", " U20", " U19", " II", " B"))
        ]
        if expected_country:
            country_matches = [t for t in candidates if str(t.get("country", "")).lower() == expected_country.lower()]
            if country_matches:
                candidates = country_matches

        if not candidates:
            continue

        best_t = max(candidates, key=lambda t: SequenceMatcher(None, norm_target, _norm(t.get("name", ""))).ratio())
        return int(best_t["id"])

    return None


def sync_club_photos_apifootball(
    db: Database,
    clube: str,
    liga_id: str,
    max_age_days: int = 30,
    force: bool = False,
) -> dict[str, Any]:
    """
    Sincroniza retratos padronizados de frente (media.api-sports.io) para TODOS os jogadores
    de um clube em apenas 1 chamada (/players/squads), com cache SQLite de 30 dias.
    """
    api_key = get_apifootball_key()
    if not api_key:
        return {"status": "no_api_key", "updated": 0}

    with db.connect() as conn:
        club_row = conn.execute(
            "SELECT apifootball_team_id, apifootball_photos_synced_at FROM clubs WHERE clube = ?",
            (clube,),
        ).fetchone()

    af_tid = int(club_row["apifootball_team_id"]) if (club_row and club_row["apifootball_team_id"]) else None
    synced_raw = club_row["apifootball_photos_synced_at"] if club_row else None

    if not force and synced_raw:
        try:
            dt = datetime.fromisoformat(str(synced_raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - dt) < timedelta(days=max_age_days):
                return {"status": "cached", "updated": 0}
        except Exception:
            pass

    if not af_tid:
        af_tid = _search_apifootball_team_id(clube, liga_id, api_key)
        if not af_tid:
            return {"status": "team_not_found", "updated": 0}

    try:
        r = httpx.get(
            "https://v3.football.api-sports.io/players/squads",
            params={"team": af_tid},
            headers={"x-apisports-key": api_key},
            timeout=12.0,
        )
        if r.status_code != 200:
            return {"status": f"http_{r.status_code}", "updated": 0}
        resp = r.json().get("response") or []
        af_players = resp[0].get("players", []) if resp else []
    except Exception as exc:
        return {"status": f"error:{exc}", "updated": 0}

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    updated = 0
    with db.connect() as conn:
        db_players = [
            dict(row)
            for row in conn.execute(
                "SELECT player_id, nome, idade FROM player_seasons WHERE clube = ?",
                (clube,),
            ).fetchall()
        ]
        used_pids: set[str] = set()
        for afp in af_players:
            photo = str(afp.get("photo") or "").strip()
            if not photo:
                continue
            pid = _match_player_in_squad(afp, db_players)
            if pid and pid not in used_pids:
                used_pids.add(pid)
                conn.execute(
                    "UPDATE player_seasons SET foto_url = ?, updated_at = ? WHERE player_id = ?",
                    (photo, now_iso, pid),
                )
                updated += 1

        conn.execute(
            """
            UPDATE clubs
            SET apifootball_team_id = ?,
                apifootball_photos_synced_at = ?,
                updated_at = ?
            WHERE clube = ?
            """,
            (af_tid, now_iso, now_iso, clube),
        )

    return {"status": "ok", "team_id": af_tid, "squad_size": len(af_players), "updated": updated}
