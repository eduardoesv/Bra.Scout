from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import threading
from typing import Any

import httpx
import pandas as pd

from db.database import Database
from etl.espn_collector import ESPN_LEAGUE_SLUGS


_inflight_leagues: set[str] = set()
_inflight_lock = threading.Lock()


def _parse_float(val: Any) -> float:
    if val is None:
        return 0.0
    try:
        return float(str(val).replace("%", "").replace(",", ".").strip())
    except (TypeError, ValueError):
        return 0.0


def _estimate_xg_and_big_chances(
    shots: float,
    shots_on_target: float,
    blocked_shots: float,
    pen_shots: float,
) -> tuple[float, float]:
    """
    Estimativa calibrada de xG e Chances Claras por partida a partir do boxscore oficial da ESPN
    (chutes no alvo, chutes fora, bloqueados e pênaltis batidos).
    """
    off_target = max(0.0, shots - shots_on_target - blocked_shots)
    xg = (
        shots_on_target * 0.27
        + off_target * 0.045
        + blocked_shots * 0.025
        + pen_shots * 0.76
    )
    big_chances = shots_on_target * 0.38 + pen_shots * 1.0
    return xg, big_chances


def sync_league_club_stats(
    db: Database,
    liga_id: str,
    max_matches: int = 160,
    timeout: float = 12.0,
) -> pd.DataFrame:
    """
    Coleta boxscores das partidas encerradas da temporada atual de uma liga via ESPN
    e calcula a média por partida de todos os clubes da liga (salva em `club_league_stats`).
    """
    slug = ESPN_LEAGUE_SLUGS.get(liga_id)
    if not slug:
        return pd.DataFrame()

    # 1. Busca todos os team IDs oficiais da liga na ESPN (1 única chamada)
    team_ids: list[str] = []
    try:
        tr = httpx.get(
            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams?limit=50",
            timeout=timeout,
            follow_redirects=True,
        )
        if tr.status_code == 200:
            for sp in tr.json().get("sports", []):
                for lg in sp.get("leagues", []):
                    for item in lg.get("teams", []):
                        tid = str(item.get("team", {}).get("id") or "")
                        if tid:
                            team_ids.append(tid)
    except Exception:
        pass

    if not team_ids:
        with db.connect() as conn:
            team_rows = conn.execute(
                "SELECT espn_team_id FROM clubs WHERE liga_id = ? AND espn_team_id IS NOT NULL",
                (liga_id,),
            ).fetchall()
            team_ids = [str(r["espn_team_id"]) for r in team_rows]

    if not team_ids:
        return pd.DataFrame()

    # 2. Coleta todos os event_ids encerrados da temporada consultando o schedule de cada clube em paralelo
    event_ids: set[str] = set()
    event_dates: dict[str, str] = {}

    def _fetch_team_schedule(tid: str) -> list[tuple[str, str]]:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{tid}/schedule"
        try:
            r = httpx.get(url, timeout=timeout, follow_redirects=True)
            if r.status_code != 200:
                return []
            out: list[tuple[str, str]] = []
            for ev in r.json().get("events", []):
                comps = ev.get("competitions") or []
                if not comps:
                    continue
                if comps[0].get("status", {}).get("type", {}).get("completed"):
                    eid = str(ev.get("id") or "")
                    dt = str(ev.get("date") or "")
                    if eid:
                        out.append((eid, dt))
            return out
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=12) as pool:
        futs = [pool.submit(_fetch_team_schedule, tid) for tid in team_ids]
        for f in as_completed(futs):
            for eid, dt in f.result():
                event_ids.add(eid)
                event_dates[eid] = dt

    if not event_ids:
        return pd.DataFrame()

    # Ordena do mais recente para o mais antigo e limita a max_matches para manter resposta rápida
    ordered_eids = sorted(event_ids, key=lambda e: event_dates.get(e, ""), reverse=True)[:max_matches]

    # 2. Busca o boxscore de cada partida em paralelo
    def _fetch_boxscore(eid: str) -> list[dict[str, Any]]:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={eid}"
        try:
            r = httpx.get(url, timeout=timeout, follow_redirects=True)
            if r.status_code != 200:
                return []
            data = r.json()
        except Exception:
            return []

        # Placar da partida (para gols pró e gols contra exatos)
        scores_by_team: dict[str, int] = {}
        header_comps = data.get("header", {}).get("competitions") or []
        if header_comps:
            for c in header_comps[0].get("competitors", []):
                tname = str(c.get("team", {}).get("displayName") or "").strip()
                if tname and c.get("score") is not None:
                    try:
                        scores_by_team[tname] = int(float(str(c["score"])))
                    except (TypeError, ValueError):
                        pass

        teams_box = data.get("boxscore", {}).get("teams") or []
        if len(teams_box) != 2:
            return []

        parsed_pair: list[dict[str, Any]] = []
        for t in teams_box:
            tname = str(t.get("team", {}).get("displayName") or "").strip()
            if not tname:
                continue
            smap = {str(s.get("name")): _parse_float(s.get("displayValue")) for s in t.get("statistics", [])}
            shots = smap.get("totalShots", 0.0)
            sot = smap.get("shotsOnTarget", 0.0)
            blk = smap.get("blockedShots", 0.0)
            pen = smap.get("penaltyKickShots", 0.0)
            xg, big_ch = _estimate_xg_and_big_chances(shots, sot, blk, pen)
            parsed_pair.append(
                {
                    "clube": tname,
                    "goals": float(scores_by_team.get(tname, 0)),
                    "possession": smap.get("possessionPct", 0.0),
                    "shots": shots,
                    "shots_on_target": sot,
                    "passes_acc": smap.get("accuratePasses", 0.0),
                    "passes_att": smap.get("totalPasses", 0.0),
                    "fouls": smap.get("foulsCommitted", 0.0),
                    "yellow": smap.get("yellowCards", 0.0),
                    "red": smap.get("redCards", 0.0),
                    "corners": smap.get("wonCorners", 0.0),
                    "xg": xg,
                    "big_chances": big_ch,
                }
            )

        if len(parsed_pair) != 2:
            return []

        # Cruza gols sofridos e xG contra entre os 2 times da partida
        parsed_pair[0]["goals_against"] = parsed_pair[1]["goals"]
        parsed_pair[1]["goals_against"] = parsed_pair[0]["goals"]
        parsed_pair[0]["xga"] = parsed_pair[1]["xg"]
        parsed_pair[1]["xga"] = parsed_pair[0]["xg"]
        return parsed_pair

    team_acc: dict[str, dict[str, float]] = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        futs = [pool.submit(_fetch_boxscore, eid) for eid in ordered_eids]
        for f in as_completed(futs):
            for rec in f.result():
                cname = rec["clube"]
                bucket = team_acc.setdefault(
                    cname,
                    {
                        "n": 0.0,
                        "goals": 0.0,
                        "goals_against": 0.0,
                        "possession": 0.0,
                        "big_chances": 0.0,
                        "xg": 0.0,
                        "xga": 0.0,
                        "shots": 0.0,
                        "shots_on_target": 0.0,
                        "passes_acc": 0.0,
                        "passes_att": 0.0,
                        "fouls": 0.0,
                        "yellow": 0.0,
                        "red": 0.0,
                        "corners": 0.0,
                    },
                )
                bucket["n"] += 1.0
                for k in (
                    "goals", "goals_against", "possession", "big_chances",
                    "xg", "xga", "shots", "shots_on_target",
                    "passes_acc", "passes_att", "fouls", "yellow", "red", "corners",
                ):
                    bucket[k] += float(rec[k])

    if not team_acc:
        return pd.DataFrame()

    # Usa gols/jogos oficiais da tabela de classificação quando disponíveis (100% exato na temporada inteira)
    st_df = db.get_standings_df(liga_id)
    st_map: dict[str, dict[str, Any]] = {}
    if not st_df.empty:
        for _, r in st_df.iterrows():
            st_map[str(r["clube"])] = r.to_dict()

    out_rows: list[dict[str, Any]] = []
    for cname, b in team_acc.items():
        n = max(1.0, b["n"])
        st = st_map.get(cname)
        if st and int(st.get("jogos") or 0) > 0:
            j = float(st["jogos"])
            goals_pg = float(st["gols_pro"]) / j
            ga_pg = float(st["gols_contra"]) / j
        else:
            goals_pg = b["goals"] / n
            ga_pg = b["goals_against"] / n

        p_acc = b["passes_acc"] / n
        p_att = b["passes_att"] / n
        p_pct = (p_acc / p_att * 100.0) if p_att > 0 else 0.0

        out_rows.append(
            {
                "clube": cname,
                "matches_sampled": int(b["n"]),
                "goals_pg": round(goals_pg, 2),
                "goals_against_pg": round(ga_pg, 2),
                "possession_pct": round(b["possession"] / n, 1),
                "big_chances_pg": round(b["big_chances"] / n, 2),
                "xg_pg": round(b["xg"] / n, 2),
                "xga_pg": round(b["xga"] / n, 2),
                "shots_pg": round(b["shots"] / n, 2),
                "shots_on_target_pg": round(b["shots_on_target"] / n, 2),
                "passes_acc_pg": round(p_acc, 0),
                "passes_att_pg": round(p_att, 0),
                "pass_pct": round(p_pct, 1),
                "fouls_pg": round(b["fouls"] / n, 2),
                "yellow_pg": round(b["yellow"] / n, 2),
                "red_pg": round(b["red"] / n, 2),
                "corners_pg": round(b["corners"] / n, 2),
            }
        )

    db.upsert_club_league_stats(liga_id, out_rows)
    return db.get_club_league_stats_df(liga_id)


def get_or_fetch_league_club_stats(
    db: Database,
    liga_id: str,
    max_age_hours: int = 24,
    blocking: bool = False,
) -> pd.DataFrame:
    """
    Retorna as estatísticas médias por partida de todos os clubes da liga (cache SQLite de 24h).
    Com blocking=False (padrão na UI), retorna imediatamente do SQLite e dispara atualização em background se necessário.
    """
    df = db.get_club_league_stats_df(liga_id)
    is_fresh = False
    if not df.empty and "updated_at" in df.columns:
        try:
            dt = datetime.fromisoformat(str(df["updated_at"].max()))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            is_fresh = (datetime.now(timezone.utc) - dt) < timedelta(hours=max_age_hours)
        except Exception:
            is_fresh = False

    if is_fresh:
        return df

    if blocking:
        fresh = sync_league_club_stats(db, liga_id)
        return fresh if not fresh.empty else df

    # Não bloqueia a UI: dispara atualização em background (1 thread por liga por vez)
    with _inflight_lock:
        if liga_id not in _inflight_leagues:
            _inflight_leagues.add(liga_id)

            def _bg() -> None:
                try:
                    sync_league_club_stats(Database(db.db_path), liga_id)
                except Exception:
                    pass
                finally:
                    with _inflight_lock:
                        _inflight_leagues.discard(liga_id)

            threading.Thread(target=_bg, name=f"ClubStats-{liga_id}", daemon=True).start()

    return df


def sync_all_leagues_club_stats(db: Database, max_matches: int = 120) -> dict[str, int]:
    """Pré-carrega `club_league_stats` para todas as 12 ligas configuradas."""
    summary: dict[str, int] = {}
    for liga_id in ESPN_LEAGUE_SLUGS:
        try:
            df = sync_league_club_stats(db, liga_id, max_matches=max_matches)
            summary[liga_id] = len(df)
        except Exception:
            summary[liga_id] = 0
    return summary
