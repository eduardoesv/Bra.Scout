from __future__ import annotations

import re
from typing import Any

import httpx
from bs4 import BeautifulSoup

from config.loader import load_leagues_config
from db.database import Database


def fetch_gfr_live_table(url: str, timeout: float = 12.0) -> list[dict[str, Any]]:
    """
    Faz download e parse da tabela pública do Global Football Rankings (GFR).
    Retorna lista de dicts: [{"rank": int, "name": str, "slug": str, "rating": float}, ...].
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    response = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml")
    parsed: list[dict[str, Any]] = []

    for row in soup.select("table tbody tr, table tr"):
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
        if len(cells) < 3:
            continue

        rank_match = re.match(r"^#?(\d+)$", cells[0])
        if not rank_match:
            continue
        rank = int(rank_match.group(1))

        # Extrai o slug único da URL (ex.: /rankings/leagues/men/brazil/serie-a -> brazil/serie-a)
        slug = ""
        link = row.find("a", href=True)
        if link:
            href = str(link["href"]).strip().rstrip("/")
            marker = "/rankings/leagues/men/"
            if marker in href:
                slug = href.split(marker, 1)[1].lower()

        rating: float | None = None
        league_name: str | None = None
        for cell in cells[1:]:
            num_match = re.match(r"^(\d{2,3}(?:\.\d+)?)$", cell)
            if num_match and rating is None:
                val = float(num_match.group(1))
                if 20.0 <= val <= 100.0:
                    rating = val
            elif league_name is None and len(cell) >= 3 and not cell.isdigit():
                league_name = cell

        if league_name and rating is not None:
            parsed.append({"rank": rank, "name": league_name, "slug": slug, "rating": rating})

    return parsed


def _match_gfr_entry(
    live_rows: list[dict[str, Any]],
    gfr_slug: str | None,
    match_names: list[str],
) -> dict[str, Any] | None:
    # 1. Prioridade absoluta: match exato pelo slug da URL (evita colisão entre Serie A Itália/Brasil/Equador)
    if gfr_slug:
        target_slug = gfr_slug.strip().lower()
        for row in live_rows:
            if row.get("slug") == target_slug:
                return row

    # 2. Fallback por nome exato normalizado (sem espaços)
    normalized_targets = [re.sub(r"\s+", "", m.lower()) for m in match_names]
    for row in live_rows:
        norm_name = re.sub(r"\s+", "", row["name"].lower())
        if norm_name in normalized_targets:
            return row
    return None


def sync_league_rankings(db: Database, try_live: bool = True) -> tuple[list[dict[str, Any]], str]:
    """
    Sincroniza a tabela de ligas com o GFR (com fallback automático para config/leagues.yaml).
    Retorna (lista_de_ligas, origem: 'gfr_live' | 'fallback_config').
    """
    cfg = load_leagues_config()
    url = cfg["gfr_source_url"]
    leagues_cfg = cfg["leagues"]

    live_rows: list[dict[str, Any]] = []
    source_used = "fallback_config"

    if try_live:
        try:
            live_rows = fetch_gfr_live_table(url)
            if live_rows:
                source_used = "gfr_live"
        except Exception:
            live_rows = []

    raw_leagues: list[dict[str, Any]] = []
    for liga_id, meta in leagues_cfg.items():
        matched = (
            _match_gfr_entry(
                live_rows,
                meta.get("gfr_slug"),
                meta.get("gfr_match_names", [meta["name"]]),
            )
            if live_rows
            else None
        )
        gfr_rank = matched["rank"] if matched else meta["gfr_rank_fallback"]
        gfr_rating = matched["rating"] if matched else meta["gfr_rating_fallback"]

        raw_leagues.append(
            {
                "liga_id": liga_id,
                "name": meta["name"],
                "country": meta["country"],
                "region": meta["region"],
                "gfr_rank": int(gfr_rank),
                "gfr_rating": float(gfr_rating),
            }
        )

    max_rating = max(item["gfr_rating"] for item in raw_leagues) if raw_leagues else 100.0
    for item in raw_leagues:
        item["indice_liga"] = round(item["gfr_rating"] / max_rating, 4)

    db.upsert_leagues(raw_leagues)
    return raw_leagues, source_used
