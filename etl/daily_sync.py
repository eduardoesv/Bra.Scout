from __future__ import annotations

import threading
import time
from datetime import date, datetime, timezone
from typing import Any

from db.database import Database
from etl.club_league_stats import sync_all_leagues_club_stats
from etl.club_rankings import sync_club_world_rankings
from etl.espn_collector import sync_all_espn_leagues
from etl.league_rankings import sync_league_rankings
from etl.transfermarkt_enrichment import get_kaggle_token, sync_transfermarkt_from_kaggle


_scheduler_started = False
_sync_lock = threading.Lock()


def run_daily_sync(db: Database | None = None, force: bool = False) -> dict[str, Any]:
    """
    Executa a sincronização automática diária (1x por dia, sem ação manual):
    1. Global Football Rankings (GFR ao vivo)
    2. ESPN: Classificação 2026, Resultados das Últimas Rodadas e Escudos dos Clubes (9 ligas)
    3. Kaggle Transfermarkt: Valor de Mercado, Fim de Contrato, Altura, Pé e Fotos (se token no .env)
    """
    database = db or Database()
    today_str = date.today().isoformat()

    with _sync_lock:
        last_date = database.get_sync_meta("last_daily_sync_date")
        if not force and last_date == today_str:
            return {"status": "skipped_already_synced_today", "date": today_str}

        summary: dict[str, Any] = {"status": "completed", "date": today_str}

        try:
            leagues, src = sync_league_rankings(database, try_live=True)
            summary["gfr_leagues"] = len(leagues)
            summary["gfr_source"] = src
        except Exception as exc:
            summary["gfr_error"] = str(exc)

        try:
            espn_res = sync_all_espn_leagues(database, include_players=True)
            summary.update(espn_res)
            # Se coletou jogadores reais com sucesso, remove dados simulados antigos (seed)
            if espn_res.get("espn_players_rows", 0) > 0:
                removed = database.delete_players_by_source("seed")
                summary["seed_removed"] = removed
        except Exception as exc:
            summary["espn_error"] = str(exc)

        try:
            cr_res = sync_club_world_rankings(database)
            summary.update(cr_res)
        except Exception as exc:
            summary["club_rankings_error"] = str(exc)

        try:
            cls_res = sync_all_leagues_club_stats(database, max_matches=120)
            summary["club_league_stats_leagues"] = sum(1 for v in cls_res.values() if v > 0)
        except Exception as exc:
            summary["club_league_stats_error"] = str(exc)

        if get_kaggle_token():
            try:
                updated, _path = sync_transfermarkt_from_kaggle(database)
                summary["transfermarkt_enriched"] = updated
            except Exception as exc:
                summary["kaggle_error"] = str(exc)

        database.set_sync_meta("last_daily_sync_date", today_str)
        database.set_sync_meta("last_daily_sync_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        return summary


def start_daily_sync_background_thread(db: Database) -> None:
    """Inicia thread daemon leve que garante a atualização automática 1x por dia."""
    global _scheduler_started
    if _scheduler_started:
        return
    _scheduler_started = True

    def _worker() -> None:
        while True:
            try:
                run_daily_sync(db=db, force=False)
            except Exception:
                pass
            time.sleep(3600)  # Verifica a cada 1 hora se virou o dia

    t = threading.Thread(target=_worker, name="BraScoutDailySync", daemon=True)
    t.start()


if __name__ == "__main__":
    print("Executando sync diário BraScout:", run_daily_sync(force=True))
