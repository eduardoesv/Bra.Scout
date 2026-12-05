from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import httpx

from db.database import Database


ESPN_LEAGUE_SLUGS: dict[str, str] = {
    "ENG_1": "eng.1",
    "GER_1": "ger.1",
    "ESP_1": "esp.1",
    "ITA_1": "ita.1",
    "FRA_1": "fra.1",
    "BRA_1": "bra.1",
    "BEL_1": "bel.1",
    "POR_1": "por.1",
    "ARG_1": "arg.1",
    "ENG_2": "eng.2",
    "NED_1": "ned.1",
    "BRA_2": "bra.2",
}


def _stat_val(stats: list[dict[str, Any]], names: tuple[str, ...], default: int = 0) -> int:
    for s in stats:
        if s.get("name") in names or s.get("abbreviation") in names:
            try:
                return int(round(float(s.get("value", default))))
            except (TypeError, ValueError):
                return default
    return default


def _map_espn_position(pos_obj: dict[str, Any]) -> str:
    abbr = str(pos_obj.get("abbreviation") or "").upper()
    name = str(pos_obj.get("displayName") or pos_obj.get("name") or "").lower()
    if abbr == "G" or "goalkeeper" in name:
        return "GL"
    if "left back" in name or "right back" in name or "wing back" in name or abbr in ("LB", "RB", "WB"):
        return "LT"
    if abbr == "D" or "defender" in name or "center back" in name:
        return "ZG"
    if "defensive mid" in name or abbr == "DM":
        return "VOL"
    if "winger" in name or "left mid" in name or "right mid" in name or abbr in ("LW", "RW"):
        return "PT"
    if abbr == "M" or "midfield" in name:
        return "MEI"
    if abbr == "F" or "forward" in name or "striker" in name:
        return "CT"
    return "MEI"


def sync_espn_league_standings_and_logos(db: Database, liga_id: str, timeout: float = 15.0) -> int:
    """Coleta classificação atualizada (2026) e escudos oficiais dos clubes via ESPN pública."""
    slug = ESPN_LEAGUE_SLUGS.get(liga_id)
    if not slug:
        return 0

    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"
    resp = httpx.get(url, timeout=timeout, follow_redirects=True)
    if resp.status_code != 200:
        return 0

    data = resp.json()
    children = data.get("children", [])
    if not children:
        return 0

    child = children[0]
    season_name = str(child.get("name") or "2026")[:4]
    entries = (child.get("standings") or {}).get("entries", [])
    if not entries:
        return 0

    standings_rows: list[dict[str, Any]] = []
    club_rows: list[dict[str, Any]] = []

    for idx, entry in enumerate(entries, start=1):
        team = entry.get("team", {}) or {}
        clube = str(team.get("displayName") or team.get("name") or "").strip()
        if not clube:
            continue
        logos = team.get("logos") or []
        logo_url = logos[0].get("href") if logos else None
        stats = entry.get("stats") or []

        rank = _stat_val(stats, ("rank",), default=idx)
        jogos = _stat_val(stats, ("gamesPlayed", "GP"))
        vitorias = _stat_val(stats, ("wins", "W"))
        empates = _stat_val(stats, ("ties", "D"))
        derrotas = _stat_val(stats, ("losses", "L"))
        gp = _stat_val(stats, ("pointsFor", "F"))
        gc = _stat_val(stats, ("pointsAgainst", "A"))
        sg = _stat_val(stats, ("pointDifferential", "GD"), default=gp - gc)
        pts = _stat_val(stats, ("points", "P"))

        standings_rows.append(
            {
                "rank": rank,
                "clube": clube,
                "logo_url": logo_url,
                "jogos": jogos,
                "vitorias": vitorias,
                "empates": empates,
                "derrotas": derrotas,
                "gols_pro": gp,
                "gols_contra": gc,
                "saldo_gols": sg,
                "pontos": pts,
            }
        )
        club_rows.append(
            {
                "clube": clube,
                "liga_id": liga_id,
                "logo_url": logo_url,
                "short_name": team.get("shortDisplayName") or clube,
            }
        )

    db.upsert_clubs(club_rows)
    return db.upsert_standings(liga_id, season_name, standings_rows)


def sync_espn_league_fixtures(db: Database, liga_id: str, timeout: float = 15.0) -> int:
    """Coleta logo oficial da liga + resultados das últimas rodadas via ESPN Scoreboard."""
    slug = ESPN_LEAGUE_SLUGS.get(liga_id)
    if not slug:
        return 0

    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
    resp = httpx.get(url, timeout=timeout, follow_redirects=True)
    if resp.status_code != 200:
        return 0

    data = resp.json()
    leagues_meta = data.get("leagues") or []
    if leagues_meta:
        logos = leagues_meta[0].get("logos") or []
        if logos and logos[0].get("href"):
            db.update_league_logo(liga_id, str(logos[0]["href"]))

    events = data.get("events", [])
    fixtures: list[dict[str, Any]] = []
    club_rows: list[dict[str, Any]] = []

    for ev in events:
        comp = (ev.get("competitions") or [{}])[0]
        competitors = comp.get("competitors") or []
        if len(competitors) < 2:
            continue
        home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])

        h_team = home.get("team", {}) or {}
        a_team = away.get("team", {}) or {}
        h_name = str(h_team.get("displayName") or h_team.get("name") or "")
        a_name = str(a_team.get("displayName") or a_team.get("name") or "")
        h_logo = h_team.get("logo")
        a_logo = a_team.get("logo")

        status_type = ((comp.get("status") or {}).get("type") or {})
        status_desc = str(status_type.get("shortDetail") or status_type.get("description") or "")

        def _parse_score(val: Any) -> int | None:
            try:
                return int(val)
            except (TypeError, ValueError):
                return None

        match_date = str(ev.get("date") or "")[:16].replace("T", " ")
        temporada = match_date[:4] if len(match_date) >= 4 else "2026"

        fixtures.append(
            {
                "fixture_id": f"espn_{ev.get('id')}",
                "liga_id": liga_id,
                "temporada": temporada,
                "match_date": match_date,
                "home_team": h_name,
                "home_logo": h_logo,
                "away_team": a_name,
                "away_logo": a_logo,
                "home_score": _parse_score(home.get("score")),
                "away_score": _parse_score(away.get("score")),
                "status": status_desc,
            }
        )
        if h_name and h_logo:
            club_rows.append({"clube": h_name, "liga_id": liga_id, "logo_url": h_logo, "short_name": h_team.get("shortDisplayName")})
        if a_name and a_logo:
            club_rows.append({"clube": a_name, "liga_id": liga_id, "logo_url": a_logo, "short_name": a_team.get("shortDisplayName")})

    db.upsert_clubs(club_rows)
    return db.upsert_fixtures(fixtures)


def _fetch_team_roster_records(slug: str, liga_id: str, team_id: str, club_name: str, season: str = "2026") -> list[dict[str, Any]]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{team_id}/roster"
    try:
        resp = httpx.get(url, timeout=12.0, follow_redirects=True)
        if resp.status_code != 200:
            return []
        data = resp.json()
    except Exception:
        return []

    records: list[dict[str, Any]] = []
    for ath in data.get("athletes", []):
        ath_id = str(ath.get("id") or "").strip()
        nome = str(ath.get("displayName") or ath.get("fullName") or "").strip()
        if not ath_id or not nome:
            continue

        # Extrai estatísticas reais
        stat_map: dict[str, float] = {}
        stats_root = ath.get("statistics") or {}
        if isinstance(stats_root, dict):
            for cat in (stats_root.get("splits") or {}).get("categories") or []:
                for st in cat.get("stats") or []:
                    st_name = st.get("name")
                    if st_name is not None:
                        try:
                            stat_map[str(st_name)] = float(st.get("value", 0.0) or 0.0)
                        except (TypeError, ValueError):
                            pass

        jogos = int(round(stat_map.get("appearances", 0.0)))
        sub_ins = int(round(stat_map.get("subIns", 0.0)))
        titular = max(0, jogos - sub_ins)
        # Estimativa realista de minutagem quando a ESPN não envia minutos exatos no roster
        min_totais = int(round(stat_map.get("minutes", titular * 82 + sub_ins * 24)))
        min_jogo = round(min_totais / jogos, 1) if jogos > 0 else 0.0

        gols = int(round(stat_map.get("totalGoals", 0.0)))
        assistencias = int(round(stat_map.get("goalAssists", 0.0)))
        finalizacoes = int(round(stat_map.get("totalShots", 0.0)))
        chutes_certos = int(round(stat_map.get("shotsOnTarget", 0.0)))
        impedimentos = stat_map.get("offsides", 0.0)
        faltas_com = stat_map.get("foulsCommitted", 0.0)
        faltas_sof = stat_map.get("foulsSuffered", 0.0)
        amarelos = int(round(stat_map.get("yellowCards", 0.0)))
        vermelhos = int(round(stat_map.get("redCards", 0.0)))

        pos = _map_espn_position(ath.get("position") or {})
        saves = stat_map.get("saves", 0.0)
        shots_faced = stat_map.get("shotsFaced", 0.0)
        conceded = int(round(stat_map.get("goalsConceded", 0.0)))
        defesas_pct = round((saves / shots_faced) * 100.0, 1) if (pos == "GL" and shots_faced > 0) else None

        height_in = ath.get("height")
        altura_cm = int(round(float(height_in) * 2.54)) if height_in else None
        dob = str(ath.get("dateOfBirth") or "")
        birth_year = int(dob[:4]) if len(dob) >= 4 and dob[:4].isdigit() else None
        idade = ath.get("age")
        if idade is None and birth_year:
            idade = 2026 - birth_year

        headshot = (ath.get("headshot") or {}).get("href") if isinstance(ath.get("headshot"), dict) else None
        nat = str(ath.get("citizenship") or "")

        records.append(
            {
                "player_id": f"espn_{ath_id}",
                "temporada": season,
                "liga_id": liga_id,
                "foto_url": headshot,
                "source": "espn_2026",
                "birth_year": birth_year,
                # 1. DADOS
                "nome": nome,
                "nacionalidade": nat,
                "idade": int(idade) if idade is not None else None,
                "altura_cm": altura_cm,
                "posicao": pos,
                "clube": club_name,
                # 2. PARTIDAS
                "jogos": jogos,
                "jogos_titular": titular,
                "minutos_por_jogo": min_jogo,
                "minutos_totais": min_totais,
                # 4. ATACANDO
                "gols": gols,
                "frequencia_gols_min": round(min_totais / gols, 1) if gols > 0 else None,
                "gols_por_jogo": round(gols / jogos, 2) if jogos > 0 else 0.0,
                "finalizacoes": finalizacoes,
                "chutes_certos_por_jogo": round(chutes_certos / jogos, 2) if jogos > 0 else 0.0,
                "conversao_gols_pct": round((gols / finalizacoes) * 100.0, 1) if finalizacoes > 0 else 0.0,
                # 5. PASSE
                "assistencias": assistencias,
                # 6. DEFENDENDO
                "defesas_pct": defesas_pct,
                "gols_sofridos": conceded if pos == "GL" else None,
                # 7. OUTROS
                "faltas_por_jogo": round(faltas_com / jogos, 2) if jogos > 0 else 0.0,
                "faltas_sofridas_jogo": round(faltas_sof / jogos, 2) if jogos > 0 else 0.0,
                "impedimentos_jogo": round(impedimentos / jogos, 2) if jogos > 0 else 0.0,
                # 8. CARTÕES
                "cartoes_amarelos": amarelos,
                "cartoes_vermelhos": vermelhos,
            }
        )
    return records


def sync_espn_league_players(db: Database, liga_id: str, season: str = "2026") -> int:
    """Coleta todos os elencos e estatísticas reais de 2026 de uma liga via ESPN pública."""
    slug = ESPN_LEAGUE_SLUGS.get(liga_id)
    if not slug:
        return 0

    teams_url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams"
    resp = httpx.get(teams_url, timeout=15.0, follow_redirects=True)
    if resp.status_code != 200:
        return 0

    data = resp.json()
    try:
        team_entries = data["sports"][0]["leagues"][0]["teams"]
    except (KeyError, IndexError):
        return 0

    teams_meta: list[tuple[str, str]] = []
    club_rows: list[dict[str, Any]] = []
    for entry in team_entries:
        t = entry.get("team") or {}
        tid = str(t.get("id") or "")
        name = str(t.get("displayName") or t.get("name") or "").strip()
        logos = t.get("logos") or []
        logo_url = logos[0].get("href") if logos else None
        if tid and name:
            teams_meta.append((tid, name))
            club_rows.append(
                {
                    "clube": name,
                    "liga_id": liga_id,
                    "logo_url": logo_url,
                    "short_name": t.get("shortDisplayName") or name,
                    "espn_team_id": tid,
                }
            )

    db.upsert_clubs(club_rows)

    all_records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [
            pool.submit(_fetch_team_roster_records, slug, liga_id, tid, name, season)
            for tid, name in teams_meta
        ]
        for fut in as_completed(futures):
            all_records.extend(fut.result())

    return db.upsert_player_seasons(all_records)


def fetch_club_last_5_all_competitions(db: Database, clube: str, liga_id: str, timeout: float = 10.0) -> int:
    """
    Busca as últimas 5 partidas encerradas de um clube em TODAS as competições
    (liga nacional + copas nacionais + copas internacionais) via ESPN Team Schedule.
    """
    tid = db.get_club_espn_id(clube)
    if not tid:
        # Tenta descobrir espn_team_id via /teams da liga
        slug = ESPN_LEAGUE_SLUGS.get(liga_id)
        if slug:
            try:
                r = httpx.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams", timeout=timeout)
                if r.status_code == 200:
                    for entry in r.json().get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", []):
                        t = entry.get("team") or {}
                        tname = str(t.get("displayName") or t.get("name") or "")
                        if tname.lower() == clube.lower() or clube.lower().split()[0] in tname.lower():
                            tid = str(t.get("id") or "")
                            db.upsert_clubs([{"clube": clube, "liga_id": liga_id, "espn_team_id": tid}])
                            break
            except Exception:
                pass
    if not tid:
        return 0

    # Consulta a liga do clube + copas nacionais e internacionais da região em paralelo
    region_cups_map: dict[str, list[str]] = {
        "BRA_1": ["bra.1", "bra.copa_do_brazil", "conmebol.libertadores", "conmebol.sudamericana"],
        "BRA_2": ["bra.2", "bra.copa_do_brazil"],
        "ARG_1": ["arg.1", "arg.copa", "conmebol.libertadores", "conmebol.sudamericana"],
    }
    base_slug = ESPN_LEAGUE_SLUGS.get(liga_id, "bra.1")
    comp_slugs = region_cups_map.get(liga_id, [base_slug, "uefa.champions", "uefa.europa", "uefa.europa.conf"])

    friendly_comp_names = {
        "bra.1": "Brasileirão Série A",
        "bra.2": "Brasileirão Série B",
        "bra.copa_do_brazil": "Copa do Brasil",
        "conmebol.libertadores": "Copa Libertadores",
        "conmebol.sudamericana": "Copa Sul-Americana",
        "arg.1": "Liga Profesional",
        "arg.copa": "Copa Argentina",
        "uefa.champions": "Champions League",
        "uefa.europa": "Europa League",
        "uefa.europa.conf": "Conference League",
        "eng.1": "Premier League",
        "esp.1": "LaLiga",
        "ger.1": "Bundesliga",
        "ita.1": "Serie A",
        "fra.1": "Ligue 1",
        "por.1": "Liga Portugal",
        "bel.1": "Pro League",
        "eng.2": "Championship",
        "ned.1": "Eredivisie",
    }

    def _fetch_comp_events(c_slug: str) -> list[dict[str, Any]]:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{c_slug}/teams/{tid}/schedule"
        try:
            r = httpx.get(url, timeout=timeout, follow_redirects=True)
            if r.status_code != 200:
                return []
            d = r.json()
            c_name = friendly_comp_names.get(c_slug, str((d.get("league") or {}).get("name") or c_slug))
            evs = d.get("events") or []
            for e in evs:
                e["_comp_name"] = c_name
            return evs
        except Exception:
            return []

    raw_events: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(comp_slugs)) as pool:
        for res in pool.map(_fetch_comp_events, comp_slugs):
            raw_events.extend(res)

    completed_fixtures: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for ev in raw_events:
        ev_id = str(ev.get("id") or "")
        if not ev_id or ev_id in seen_ids:
            continue
        comp = (ev.get("competitions") or [{}])[0]
        status_type = ((comp.get("status") or {}).get("type") or {})
        if not status_type.get("completed"):
            continue
        competitors = comp.get("competitors") or []
        if len(competitors) < 2:
            continue
        seen_ids.add(ev_id)
        home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
        away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
        h_team = home.get("team") or {}
        a_team = away.get("team") or {}

        def _sc(c: dict[str, Any]) -> int | None:
            sc = c.get("score")
            if isinstance(sc, dict):
                sc = sc.get("value")
            try:
                return int(round(float(sc)))
            except (TypeError, ValueError):
                return None

        match_date = str(ev.get("date") or "")[:16].replace("T", " ")
        comp_name = str(ev.get("_comp_name") or "Liga / Copa")

        h_logos = h_team.get("logos") or []
        a_logos = a_team.get("logos") or []
        completed_fixtures.append(
            {
                "fixture_id": f"espn_{ev_id}",
                "liga_id": liga_id,
                "temporada": match_date[:4] if len(match_date) >= 4 else "2026",
                "match_date": match_date,
                "home_team": str(h_team.get("displayName") or h_team.get("name") or ""),
                "home_logo": h_team.get("logo") or (h_logos[0].get("href") if h_logos else None),
                "away_team": str(a_team.get("displayName") or a_team.get("name") or ""),
                "away_logo": a_team.get("logo") or (a_logos[0].get("href") if a_logos else None),
                "home_score": _sc(home),
                "away_score": _sc(away),
                "status": str(status_type.get("shortDetail") or "Fim"),
                "competition_name": comp_name,
            }
        )

    completed_fixtures.sort(key=lambda x: x["match_date"], reverse=True)
    return db.upsert_fixtures(completed_fixtures[:8])


def sync_all_espn_leagues(db: Database, include_players: bool = True) -> dict[str, int]:
    """Sincroniza logos, classificação, jogos recentes e elencos 2026 de todas as ligas."""
    standings_total = 0
    fixtures_total = 0
    players_total = 0
    for liga_id in ESPN_LEAGUE_SLUGS:
        try:
            standings_total += sync_espn_league_standings_and_logos(db, liga_id)
            fixtures_total += sync_espn_league_fixtures(db, liga_id)
            if include_players:
                players_total += sync_espn_league_players(db, liga_id, season="2026")
        except Exception:
            continue
    return {
        "standings_rows": standings_total,
        "fixtures_rows": fixtures_total,
        "espn_players_rows": players_total,
    }
