from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

import httpx
from bs4 import BeautifulSoup

from db.database import Database


FOOTBALLDATABASE_URL = "https://footballdatabase.com/ranking/world/{page}"

# Mapeamento liga_id -> país esperado na tabela do FootballDatabase
LIGA_TO_COUNTRY: dict[str, str] = {
    "ENG_1": "england",
    "ESP_1": "spain",
    "ITA_1": "italy",
    "GER_1": "germany",
    "FRA_1": "france",
    "POR_1": "portugal",
    "NED_1": "netherlands",
    "BRA_1": "brazil",
    "BRA_2": "brazil",
    "ARG_1": "argentina",
    "BEL_1": "belgium",
    "ENG_2": "england",
}

# Aliases conhecidos entre ESPN e FootballDatabase
CLUB_ALIASES: dict[str, str] = {
    "psg": "paris saint germain",
    "paris saint germain": "paris saint germain",
    "bayern munich": "bayern munchen",
    "bayern munchen": "bayern munchen",
    "inter": "inter milan",
    "internazionale": "inter milan",
    "ac milan": "milan",
    "atletico madrid": "atletico madrid",
    "atletico de madrid": "atletico madrid",
    "athletic bilbao": "athletic bilbao",
    "athletic club": "athletic bilbao",
    "man city": "manchester city",
    "man united": "manchester united",
    "man utd": "manchester united",
    "wolves": "wolverhampton",
    "wolverhampton wanderers": "wolverhampton",
    "nottingham forest": "nottingham forest",
    "brighton hove albion": "brighton",
    "tottenham hotspur": "tottenham",
    "west ham united": "west ham",
    "newcastle united": "newcastle",
    "leicester city": "leicester",
    "ipswich town": "ipswich",
    "leeds united": "leeds",
    "bayer leverkusen": "bayer leverkusen",
    "borussia monchengladbach": "borussia m gladbach",
    "rb leipzig": "leipzig",
    "eintracht frankfurt": "eintracht frankfurt",
    "stuttgart": "stuttgart",
    "mainz": "mainz 05",
    "st pauli": "st pauli",
    "sporting cp": "sporting lisbon",
    "sporting": "sporting lisbon",
    "porto": "porto",
    "benfica": "benfica",
    "braga": "braga",
    "vitoria guimaraes": "vitoria guimaraes",
    "vitoria de guimaraes": "vitoria guimaraes",
    "psv eindhoven": "psv eindhoven",
    "psv": "psv eindhoven",
    "az alkmaar": "az alkmaar",
    "az": "az alkmaar",
    "atletico mg": "atletico mineiro",
    "atletico mineiro": "atletico mineiro",
    "athletico pr": "athletico paranaense",
    "athletico paranaense": "athletico paranaense",
    "red bull bragantino": "bragantino",
    "rb bragantino": "bragantino",
    "vasco da gama": "vasco da gama",
    "botafogo": "botafogo",
    "flamengo": "flamengo",
    "palmeiras": "palmeiras",
    "sao paulo": "sao paulo",
    "corinthians": "corinthians",
    "fluminense": "fluminense",
    "gremio": "gremio",
    "internacional": "internacional",
    "cruzeiro": "cruzeiro",
    "bahia": "bahia",
    "fortaleza": "fortaleza",
    "vitoria": "vitoria",
    "juventude": "juventude",
    "criciuma": "criciuma",
    "cuiaba": "cuiaba",
    "goias": "goias",
    "sport recife": "sport recife",
    "ceara": "ceara",
    "mirassol": "mirassol",
    "santos": "santos",
    "coritiba": "coritiba",
    "america mg": "america mineiro",
    "america mineiro": "america mineiro",
    "atletico go": "atletico goianiense",
    "atletico goianiense": "atletico goianiense",
    "avai": "avai",
    "chapecoense": "chapecoense",
    "crb": "crb",
    "vila nova": "vila nova",
    "operario pr": "operario",
    "novorizontino": "novorizontino",
    "ponte preta": "ponte preta",
    "guarani": "guarani",
    "botafogo sp": "botafogo sp",
    "paysandu": "paysandu",
    "amazonas": "amazonas",
    "remo": "remo",
    "boca juniors": "boca juniors",
    "river plate": "river plate",
    "racing club": "racing club",
    "independiente": "independiente",
    "san lorenzo": "san lorenzo",
    "velez sarsfield": "velez sarsfield",
    "estudiantes": "estudiantes",
    "estudiantes de la plata": "estudiantes",
    "talleres": "talleres cordoba",
    "talleres de cordoba": "talleres cordoba",
    "lanus": "lanus",
    "huracan": "huracan",
    "rosario central": "rosario central",
    "newell s old boys": "newells old boys",
    "newells old boys": "newells old boys",
    "argentinos juniors": "argentinos juniors",
    "defensa y justicia": "defensa y justicia",
    "belgrano": "belgrano",
    "godoy cruz": "godoy cruz",
    "gimnasia la plata": "gimnasia la plata",
    "union santa fe": "union santa fe",
    "union": "union santa fe",
    "banfield": "banfield",
    "platense": "platense",
    "tigre": "tigre",
    "barracas central": "barracas central",
    "central cordoba": "central cordoba sde",
    "instituto": "instituto cordoba",
    "sarmiento": "sarmiento",
    "atletico tucuman": "atletico tucuman",
    "deportivo riestra": "deportivo riestra",
    "independiente rivadavia": "independiente rivadavia",
    "aldosivi": "aldosivi",
    "san martin san juan": "san martin san juan",
    "union st gilloise": "union saint gilloise",
    "royale union saint gilloise": "union saint gilloise",
    "club brugge": "club brugge",
    "anderlecht": "anderlecht",
    "genk": "genk",
    "racing genk": "genk",
    "krc genk": "genk",
    "oh leuven": "oud heverlee leuven",
    "fc cologne": "koln",
    "1 fc koln": "koln",
    "como": "como 1907",
    "gimnasia la plata": "gimnasia y esgrima la plata",
    "instituto cordoba": "instituto",
    "gent": "gent",
    "antwerp": "royal antwerp",
    "royal antwerp": "royal antwerp",
    "standard liege": "standard liege",
    "olympique lyonnais": "lyon",
    "lyon": "lyon",
    "olympique de marseille": "marseille",
    "marseille": "marseille",
    "as monaco": "monaco",
    "monaco": "monaco",
    "lille": "lille",
    "losc lille": "lille",
    "nice": "nice",
    "ogc nice": "nice",
    "lens": "lens",
    "rc lens": "lens",
    "rennes": "rennes",
    "stade rennais": "rennes",
    "strasbourg": "strasbourg",
    "rc strasbourg": "strasbourg",
    "brest": "brest",
    "stade brestois": "brest",
    "reims": "reims",
    "stade de reims": "reims",
    "toulouse": "toulouse",
    "nantes": "nantes",
    "montpellier": "montpellier",
    "auxerre": "auxerre",
    "angers": "angers",
    "le havre": "le havre",
    "saint etienne": "saint etienne",
    "as saint etienne": "saint etienne",
}

_STRIP_TOKENS = {
    "fc", "cf", "sc", "ec", "ac", "cr", "ca", "cd", "rc", "as", "sv", "tsg",
    "vfb", "vfl", "fsv", "bsc", "afc", "cfc", "rcd", "ud", "sd", "ad", "gd",
    "kv", "krc", "kaa", "ksc", "rsc", "club", "clube", "sporting", "real",
    "de", "do", "da", "dos", "das", "del", "la", "le", "les", "st", "saint",
    "1", "04", "05", "1899", "1909", "1910", "1913", "fb", "fk", "sk",
}


def _norm_club(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace("&", " ").replace("-", " ").replace(".", " ").replace("'", " ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if s in CLUB_ALIASES:
        return CLUB_ALIASES[s]
    return s


def _core_tokens(norm_name: str) -> str:
    toks = [t for t in norm_name.split() if t not in _STRIP_TOKENS]
    return " ".join(toks) if toks else norm_name


def fetch_footballdatabase_world_rankings(max_pages: int = 24, timeout: float = 15.0) -> list[dict[str, Any]]:
    """
    Coleta ao vivo o Ranking Mundial de Clubes do FootballDatabase
    (50 clubes por página; 24 páginas = Top 1.200 clubes mundiais).
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BraScout/1.0",
        "Accept-Language": "en-US,en;q=0.9",
    }
    results: list[dict[str, Any]] = []
    with httpx.Client(timeout=timeout, follow_redirects=True, headers=headers) as client:
        for page in range(1, max_pages + 1):
            url = FOOTBALLDATABASE_URL.format(page=page)
            try:
                resp = client.get(url)
                if resp.status_code != 200:
                    break
            except Exception:
                break

            soup = BeautifulSoup(resp.text, "lxml")
            table = soup.select_one("table")
            if not table:
                break

            page_count = 0
            for tr in table.select("tr"):
                tds = tr.find_all("td")
                if len(tds) < 3:
                    continue
                rank_txt = tds[0].get_text(strip=True)
                pts_txt = tds[2].get_text(strip=True).replace(",", "").replace(".", "")
                if not rank_txt.isdigit() or not pts_txt.isdigit():
                    continue

                # Extrai nome do clube e país da célula 2
                club_cell = tds[1]
                links = club_cell.find_all("a")
                if len(links) >= 2:
                    club_name = links[0].get_text(" ", strip=True)
                    country = links[-1].get_text(" ", strip=True).lower()
                elif len(links) == 1:
                    club_name = links[0].get_text(" ", strip=True)
                    rest = club_cell.get_text(" ", strip=True).replace(club_name, "").strip()
                    country = rest.lower()
                else:
                    raw_text = club_cell.get_text(" ", strip=True)
                    club_name = raw_text
                    country = ""

                if not club_name:
                    continue

                results.append(
                    {
                        "rank": int(rank_txt),
                        "club": club_name,
                        "country": country,
                        "points": int(pts_txt),
                        "norm": _norm_club(club_name),
                        "core": _core_tokens(_norm_club(club_name)),
                    }
                )
                page_count += 1

            if page_count == 0:
                break

    return results


def sync_club_world_rankings(db: Database, max_pages: int = 24) -> dict[str, Any]:
    """
    Sincroniza o Ranking Mundial de Clubes (FootballDatabase) e grava
    world_rank e world_points na tabela `clubs` do SQLite.
    """
    fdb_rows = fetch_footballdatabase_world_rankings(max_pages=max_pages)
    if not fdb_rows:
        return {"club_rankings_fetched": 0, "club_rankings_matched": 0}

    # Índices para matching rápido e preciso (com país quando disponível)
    by_norm_country: dict[tuple[str, str], dict[str, Any]] = {}
    by_core_country: dict[tuple[str, str], dict[str, Any]] = {}
    by_norm: dict[str, dict[str, Any]] = {}
    by_core: dict[str, dict[str, Any]] = {}
    by_country: dict[str, list[dict[str, Any]]] = {}

    for r in fdb_rows:
        c = r["country"]
        n = r["norm"]
        core = r["core"]
        by_norm_country.setdefault((n, c), r)
        by_core_country.setdefault((core, c), r)
        by_norm.setdefault(n, r)
        by_core.setdefault(core, r)
        by_country.setdefault(c, []).append(r)

    with db.connect() as conn:
        db_clubs = conn.execute("SELECT clube, liga_id FROM clubs").fetchall()

    updates: list[dict[str, Any]] = []
    for row in db_clubs:
        cname = str(row["clube"])
        liga_id = str(row["liga_id"] or "")
        expected_country = LIGA_TO_COUNTRY.get(liga_id, "")
        n = _norm_club(cname)
        core = _core_tokens(n)

        match = None
        if expected_country:
            match = by_norm_country.get((n, expected_country)) or by_core_country.get((core, expected_country))
        if not match:
            match = by_norm.get(n) or by_core.get(core)

        # Fallback fuzzy restrito ao mesmo país (evita falsos positivos entre países)
        if not match and expected_country and expected_country in by_country:
            best_score = 0.0
            best_cand = None
            for cand in by_country[expected_country]:
                # Substring forte (ex.: "vasco" em "vasco da gama")
                if core and cand["core"] and (core == cand["core"] or (len(core) >= 5 and core in cand["core"]) or (len(cand["core"]) >= 5 and cand["core"] in core)):
                    score = 0.92
                else:
                    score = max(
                        SequenceMatcher(None, n, cand["norm"]).ratio(),
                        SequenceMatcher(None, core, cand["core"]).ratio(),
                    )
                if score > best_score:
                    best_score = score
                    best_cand = cand
            if best_score >= 0.78 and best_cand is not None:
                match = best_cand

        if match:
            updates.append(
                {
                    "clube": cname,
                    "world_rank": match["rank"],
                    "world_points": match["points"],
                }
            )

    matched = db.update_club_world_rankings(updates)
    return {
        "club_rankings_fetched": len(fdb_rows),
        "club_rankings_total_clubs": len(db_clubs),
        "club_rankings_matched": matched,
    }


if __name__ == "__main__":
    print(sync_club_world_rankings(Database()))
