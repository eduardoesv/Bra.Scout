from __future__ import annotations

from typing import Any

from db.database import Database
from etl.league_rankings import sync_league_rankings
from etl.seed_data import seed_initial_players


def run_initial_pipeline(db: Database | None = None, try_live_gfr: bool = True) -> dict[str, Any]:
    """
    Executa a carga inicial do Vascout:
    1. Sincroniza ranking de ligas via GFR (com fallback offline).
    2. Popula a base inicial de jogadores (2 temporadas) se ainda estiver vazia.
    """
    database = db or Database()
    leagues, gfr_source = sync_league_rankings(database, try_live=try_live_gfr)

    existing = database.get_players_df()
    inserted = 0
    if existing.empty or "2026" not in set(existing["temporada"].astype(str).unique()):
        inserted = seed_initial_players(database)

    return {
        "leagues_count": len(leagues),
        "gfr_source": gfr_source,
        "players_inserted": inserted,
        "total_player_seasons": len(database.get_players_df()),
    }


if __name__ == "__main__":
    summary = run_initial_pipeline()
    print("Pipeline Vascout concluído:", summary)
