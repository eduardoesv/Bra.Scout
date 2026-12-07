from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from config.loader import DB_PATH


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS leagues (
    liga_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    country TEXT,
    region TEXT,
    logo_url TEXT,
    gfr_rank INTEGER,
    gfr_rating REAL NOT NULL,
    indice_liga REAL NOT NULL,
    is_custom_override INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS player_seasons (
    player_id TEXT NOT NULL,
    temporada TEXT NOT NULL,
    liga_id TEXT NOT NULL,
    foto_url TEXT,
    source TEXT DEFAULT 'seed',
    updated_at TEXT NOT NULL,

    -- 1. DADOS
    nome TEXT NOT NULL,
    nacionalidade TEXT,
    idade INTEGER,
    pe_dominante TEXT,
    altura_cm INTEGER,
    posicao TEXT NOT NULL,
    clube TEXT NOT NULL,
    fim_contrato TEXT,
    valor_mercado_eur REAL,

    -- 2. PARTIDAS
    jogos INTEGER DEFAULT 0,
    jogos_titular INTEGER DEFAULT 0,
    minutos_por_jogo REAL DEFAULT 0,
    minutos_totais INTEGER DEFAULT 0,

    -- 3. DESEMPENHO DE CORRIDA (por 90)
    distancia_percorrida_90 REAL,
    sprints_90 REAL,
    velocidade_maxima_kmh REAL,

    -- 4. ATACANDO
    gols INTEGER DEFAULT 0,
    xg REAL DEFAULT 0,
    frequencia_gols_min REAL,
    gols_por_jogo REAL DEFAULT 0,
    finalizacoes INTEGER DEFAULT 0,
    chutes_certos_por_jogo REAL DEFAULT 0,
    grandes_chances_perdidas INTEGER DEFAULT 0,
    conversao_gols_pct REAL DEFAULT 0,
    gols_falta INTEGER DEFAULT 0,
    eficacia_gols_falta_pct REAL DEFAULT 0,
    gols_dentro_area INTEGER DEFAULT 0,
    gols_fora_area INTEGER DEFAULT 0,
    gols_cabeca INTEGER DEFAULT 0,
    gols_perna_esquerda INTEGER DEFAULT 0,
    gols_perna_direita INTEGER DEFAULT 0,
    penaltis_sofridos INTEGER DEFAULT 0,

    -- 5. PASSE
    assistencias INTEGER DEFAULT 0,
    xa REAL DEFAULT 0,
    acoes_com_bola REAL DEFAULT 0,
    grandes_chances_criadas INTEGER DEFAULT 0,
    passes_decisivos REAL DEFAULT 0,
    passes_certos_pct REAL DEFAULT 0,
    passes_proprio_campo_pct REAL DEFAULT 0,
    passes_terco_final_pct REAL DEFAULT 0,
    bolas_longas_certas_pct REAL DEFAULT 0,
    passes_tensos_certos REAL DEFAULT 0,
    cruzamentos_certos_pct REAL DEFAULT 0,

    -- 6. DEFENDENDO
    jogos_sem_sofrer_gols INTEGER DEFAULT 0,
    interceptacoes REAL DEFAULT 0,
    desarmes_por_jogo REAL DEFAULT 0,
    bolas_recuperadas_ataque REAL DEFAULT 0,
    bolas_recuperadas_por_jogo REAL DEFAULT 0,
    driblado_por_jogo REAL DEFAULT 0,
    cortes_por_jogo REAL DEFAULT 0,
    chutes_bloqueados_por_jogo REAL DEFAULT 0,
    erros_finalizacao INTEGER DEFAULT 0,
    erros_gol INTEGER DEFAULT 0,
    penaltis_cometidos INTEGER DEFAULT 0,
    defesas_pct REAL,
    gols_sofridos INTEGER,

    -- 7. OUTROS (por partida)
    dribles_certos_jogo REAL DEFAULT 0,
    disputas_vencidas_pct REAL DEFAULT 0,
    duelos_chao_ganhos_pct REAL DEFAULT 0,
    duelos_aereos_ganhos_pct REAL DEFAULT 0,
    perda_posse_jogo REAL DEFAULT 0,
    faltas_por_jogo REAL DEFAULT 0,
    faltas_sofridas_jogo REAL DEFAULT 0,
    impedimentos_jogo REAL DEFAULT 0,

    -- 8. CARTÕES
    cartoes_amarelos INTEGER DEFAULT 0,
    cartoes_vermelhos_2am INTEGER DEFAULT 0,
    cartoes_vermelhos INTEGER DEFAULT 0,

    PRIMARY KEY (player_id, temporada, liga_id),
    FOREIGN KEY (liga_id) REFERENCES leagues(liga_id)
);

CREATE INDEX IF NOT EXISTS idx_player_seasons_pos ON player_seasons(posicao);
CREATE INDEX IF NOT EXISTS idx_player_seasons_liga ON player_seasons(liga_id);
CREATE INDEX IF NOT EXISTS idx_player_seasons_clube ON player_seasons(clube);
CREATE INDEX IF NOT EXISTS idx_player_seasons_temp ON player_seasons(temporada);

CREATE TABLE IF NOT EXISTS shortlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shortlist_players (
    shortlist_id INTEGER NOT NULL,
    player_id TEXT NOT NULL,
    notes TEXT DEFAULT '',
    added_at TEXT NOT NULL,
    PRIMARY KEY (shortlist_id, player_id),
    FOREIGN KEY (shortlist_id) REFERENCES shortlists(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS squad_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    club TEXT NOT NULL,
    formation TEXT DEFAULT '4-3-3',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS squad_plan_items (
    plan_id INTEGER NOT NULL,
    player_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Fica', 'Renova', 'Vende', 'Empresta', 'Libera', 'Compra', 'Alvo')),
    notes TEXT DEFAULT '',
    custom_pos TEXT,
    is_loaned INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (plan_id, player_id),
    FOREIGN KEY (plan_id) REFERENCES squad_plans(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS clubs (
    clube TEXT PRIMARY KEY,
    liga_id TEXT,
    logo_url TEXT,
    short_name TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS league_standings (
    liga_id TEXT NOT NULL,
    temporada TEXT NOT NULL,
    rank INTEGER NOT NULL,
    clube TEXT NOT NULL,
    logo_url TEXT,
    jogos INTEGER DEFAULT 0,
    vitorias INTEGER DEFAULT 0,
    empates INTEGER DEFAULT 0,
    derrotas INTEGER DEFAULT 0,
    gols_pro INTEGER DEFAULT 0,
    gols_contra INTEGER DEFAULT 0,
    saldo_gols INTEGER DEFAULT 0,
    pontos INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (liga_id, temporada, clube)
);

CREATE TABLE IF NOT EXISTS league_fixtures (
    fixture_id TEXT PRIMARY KEY,
    liga_id TEXT NOT NULL,
    temporada TEXT NOT NULL,
    match_date TEXT,
    home_team TEXT NOT NULL,
    home_logo TEXT,
    away_team TEXT NOT NULL,
    away_logo TEXT,
    home_score INTEGER,
    away_score INTEGER,
    status TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS club_league_stats (
    liga_id TEXT NOT NULL,
    clube TEXT NOT NULL,
    matches_sampled INTEGER DEFAULT 0,
    goals_pg REAL DEFAULT 0,
    goals_against_pg REAL DEFAULT 0,
    possession_pct REAL DEFAULT 0,
    big_chances_pg REAL DEFAULT 0,
    xg_pg REAL DEFAULT 0,
    xga_pg REAL DEFAULT 0,
    shots_pg REAL DEFAULT 0,
    shots_on_target_pg REAL DEFAULT 0,
    passes_acc_pg REAL DEFAULT 0,
    passes_att_pg REAL DEFAULT 0,
    pass_pct REAL DEFAULT 0,
    fouls_pg REAL DEFAULT 0,
    yellow_pg REAL DEFAULT 0,
    red_pg REAL DEFAULT 0,
    corners_pg REAL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (liga_id, clube)
);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Camada de acesso SQLite local do Vascout."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            # Migração segura para bancos já existentes
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(leagues)").fetchall()}
            if "logo_url" not in cols:
                conn.execute("ALTER TABLE leagues ADD COLUMN logo_url TEXT")
            p_cols = {r["name"] for r in conn.execute("PRAGMA table_info(player_seasons)").fetchall()}
            if "birth_year" not in p_cols:
                conn.execute("ALTER TABLE player_seasons ADD COLUMN birth_year INTEGER")
            c_cols = {r["name"] for r in conn.execute("PRAGMA table_info(clubs)").fetchall()}
            if "espn_team_id" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN espn_team_id TEXT")
            if "world_rank" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN world_rank INTEGER")
            if "world_points" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN world_points INTEGER")
            if "fdb_url" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN fdb_url TEXT")
            if "continental_rank" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN continental_rank INTEGER")
            if "continental_label" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN continental_label TEXT")
            if "national_rank" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN national_rank INTEGER")
            if "national_label" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN national_label TEXT")
            if "ranking_history_json" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN ranking_history_json TEXT")
            if "ranking_profile_updated_at" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN ranking_profile_updated_at TEXT")
            if "apifootball_team_id" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN apifootball_team_id INTEGER")
            if "apifootball_photos_synced_at" not in c_cols:
                conn.execute("ALTER TABLE clubs ADD COLUMN apifootball_photos_synced_at TEXT")
            f_cols = {r["name"] for r in conn.execute("PRAGMA table_info(league_fixtures)").fetchall()}
            if "competition_name" not in f_cols:
                conn.execute("ALTER TABLE league_fixtures ADD COLUMN competition_name TEXT")
            sp_cols = {r["name"] for r in conn.execute("PRAGMA table_info(squad_plan_items)").fetchall()}
            if "custom_pos" not in sp_cols:
                conn.execute("ALTER TABLE squad_plan_items ADD COLUMN custom_pos TEXT")
            if "is_loaned" not in sp_cols:
                conn.execute("ALTER TABLE squad_plan_items ADD COLUMN is_loaned INTEGER DEFAULT 0")
            pl_cols = {r["name"] for r in conn.execute("PRAGMA table_info(squad_plans)").fetchall()}
            if "lineup_json" not in pl_cols:
                conn.execute("ALTER TABLE squad_plans ADD COLUMN lineup_json TEXT")
            # Migra CHECK constraint de squad_plan_items para aceitar 'Renova' e 'Compra' em bancos antigos
            tbl_sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='squad_plan_items'"
            ).fetchone()
            if tbl_sql and tbl_sql["sql"] and ("'Renova'" not in tbl_sql["sql"] or "'Compra'" not in tbl_sql["sql"]):
                conn.executescript(
                    """
                    CREATE TABLE squad_plan_items_new (
                        plan_id INTEGER NOT NULL,
                        player_id TEXT NOT NULL,
                        status TEXT NOT NULL CHECK (status IN ('Fica', 'Renova', 'Vende', 'Empresta', 'Libera', 'Compra', 'Alvo')),
                        notes TEXT DEFAULT '',
                        custom_pos TEXT,
                        is_loaned INTEGER DEFAULT 0,
                        updated_at TEXT NOT NULL,
                        PRIMARY KEY (plan_id, player_id),
                        FOREIGN KEY (plan_id) REFERENCES squad_plans(id) ON DELETE CASCADE
                    );
                    INSERT INTO squad_plan_items_new (plan_id, player_id, status, notes, custom_pos, is_loaned, updated_at)
                    SELECT plan_id, player_id, status, notes, custom_pos, COALESCE(is_loaned, 0), updated_at FROM squad_plan_items;
                    DROP TABLE squad_plan_items;
                    ALTER TABLE squad_plan_items_new RENAME TO squad_plan_items;
                    """
                )

    # ---------- LIGAS (GFR) ----------

    def upsert_leagues(self, leagues: list[dict[str, Any]]) -> None:
        now = _now_iso()
        sql = """
        INSERT INTO leagues (liga_id, name, country, region, gfr_rank, gfr_rating, indice_liga, is_custom_override, updated_at)
        VALUES (:liga_id, :name, :country, :region, :gfr_rank, :gfr_rating, :indice_liga, :is_custom_override, :updated_at)
        ON CONFLICT(liga_id) DO UPDATE SET
            name = excluded.name,
            country = excluded.country,
            region = excluded.region,
            gfr_rank = excluded.gfr_rank,
            gfr_rating = CASE WHEN leagues.is_custom_override = 1 AND excluded.is_custom_override = 0
                              THEN leagues.gfr_rating ELSE excluded.gfr_rating END,
            indice_liga = CASE WHEN leagues.is_custom_override = 1 AND excluded.is_custom_override = 0
                               THEN leagues.indice_liga ELSE excluded.indice_liga END,
            is_custom_override = CASE WHEN excluded.is_custom_override = 1 THEN 1 ELSE leagues.is_custom_override END,
            updated_at = excluded.updated_at
        """
        rows = []
        for item in leagues:
            rows.append(
                {
                    "liga_id": item["liga_id"],
                    "name": item["name"],
                    "country": item.get("country"),
                    "region": item.get("region"),
                    "gfr_rank": item.get("gfr_rank"),
                    "gfr_rating": float(item["gfr_rating"]),
                    "indice_liga": float(item["indice_liga"]),
                    "is_custom_override": int(item.get("is_custom_override", 0)),
                    "updated_at": now,
                }
            )
        with self.connect() as conn:
            conn.executemany(sql, rows)

    def get_leagues_df(self) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query("SELECT * FROM leagues ORDER BY gfr_rating DESC", conn)

    def update_league_logo(self, liga_id: str, logo_url: str | None) -> None:
        if not logo_url:
            return
        with self.connect() as conn:
            conn.execute(
                "UPDATE leagues SET logo_url = ?, updated_at = ? WHERE liga_id = ?",
                (logo_url, _now_iso(), liga_id),
            )

    # ---------- JOGADORES ----------

    def upsert_player_seasons(self, records: list[dict[str, Any]]) -> int:
        if not records:
            return 0
        now = _now_iso()
        with self.connect() as conn:
            cur = conn.execute("PRAGMA table_info(player_seasons)")
            valid_cols = {row["name"] for row in cur.fetchall()}

            preserve_if_null = {
                "foto_url",
                "valor_mercado_eur",
                "fim_contrato",
                "pe_dominante",
                "altura_cm",
                "birth_year",
            }
            count = 0
            for rec in records:
                clean = {k: v for k, v in rec.items() if k in valid_cols}
                clean.setdefault("updated_at", now)
                clean.setdefault("source", "seed")
                cols = list(clean.keys())
                placeholders = ", ".join(f":{c}" for c in cols)
                updates = ", ".join(
                    (
                        f"{c} = COALESCE(excluded.{c}, player_seasons.{c})"
                        if c in preserve_if_null
                        else f"{c} = excluded.{c}"
                    )
                    for c in cols
                    if c not in ("player_id", "temporada", "liga_id")
                )
                sql = (
                    f"INSERT INTO player_seasons ({', '.join(cols)}) "
                    f"VALUES ({placeholders}) "
                    f"ON CONFLICT(player_id, temporada, liga_id) DO UPDATE SET {updates}"
                )
                conn.execute(sql, clean)
                count += 1
        return count

    def get_players_df(
        self,
        temporada: str | None = None,
        posicao: str | None = None,
        liga_ids: list[str] | None = None,
        min_minutes: int = 0,
        shortlist_id: int | None = None,
    ) -> pd.DataFrame:
        query = """
        SELECT p.*, l.name AS liga_nome, l.country AS liga_pais,
               l.gfr_rank, l.gfr_rating, l.indice_liga
        FROM player_seasons p
        JOIN leagues l ON p.liga_id = l.liga_id
        """
        params: list[Any] = []
        where: list[str] = []

        if shortlist_id is not None:
            query += " JOIN shortlist_players sp ON p.player_id = sp.player_id "
            where.append("sp.shortlist_id = ?")
            params.append(shortlist_id)

        if temporada:
            where.append("p.temporada = ?")
            params.append(temporada)
        if posicao:
            where.append("p.posicao = ?")
            params.append(posicao)
        if liga_ids:
            marks = ", ".join("?" for _ in liga_ids)
            where.append(f"p.liga_id IN ({marks})")
            params.extend(liga_ids)
        if min_minutes > 0:
            where.append("p.minutos_totais >= ?")
            params.append(min_minutes)

        if where:
            query += " WHERE " + " AND ".join(where)
        query += " ORDER BY p.nome ASC"

        with self.connect() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_source_counts(self) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT source, COUNT(*) AS cnt FROM player_seasons GROUP BY source"
            ).fetchall()
            return {str(r["source"]): int(r["cnt"]) for r in rows}

    def delete_players_by_source(self, source: str = "seed") -> int:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM player_seasons WHERE source = ?", (source,))
            return int(cur.rowcount)

    # ---------- SHORTLISTS ----------

    def create_shortlist(self, name: str, description: str = "") -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO shortlists (name, description, created_at) VALUES (?, ?, ?)",
                (name.strip(), description.strip(), _now_iso()),
            )
            return int(cur.lastrowid)

    def list_shortlists(self) -> list[dict[str, Any]]:
        sql = """
        SELECT s.id, s.name, s.description, s.created_at,
               COUNT(sp.player_id) AS player_count
        FROM shortlists s
        LEFT JOIN shortlist_players sp ON s.id = sp.shortlist_id
        GROUP BY s.id
        ORDER BY s.created_at DESC
        """
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(sql).fetchall()]

    def add_player_to_shortlist(self, shortlist_id: int, player_id: str, notes: str = "") -> None:
        sql = """
        INSERT INTO shortlist_players (shortlist_id, player_id, notes, added_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(shortlist_id, player_id) DO UPDATE SET notes = excluded.notes
        """
        with self.connect() as conn:
            conn.execute(sql, (shortlist_id, player_id, notes, _now_iso()))

    def remove_player_from_shortlist(self, shortlist_id: int, player_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM shortlist_players WHERE shortlist_id = ? AND player_id = ?",
                (shortlist_id, player_id),
            )

    def delete_shortlist(self, shortlist_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM shortlists WHERE id = ?", (shortlist_id,))

    # ---------- PLANEJADOR DE ELENCO ----------

    def create_squad_plan(self, name: str, club: str, formation: str = "4-3-3") -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO squad_plans (name, club, formation, created_at) VALUES (?, ?, ?, ?)",
                (name.strip(), club.strip(), formation, _now_iso()),
            )
            return int(cur.lastrowid)

    def list_squad_plans(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM squad_plans ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def set_squad_plan_item(
        self,
        plan_id: int,
        player_id: str,
        status: str,
        notes: str = "",
        custom_pos: str | None = None,
    ) -> None:
        sql = """
        INSERT INTO squad_plan_items (plan_id, player_id, status, notes, custom_pos, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(plan_id, player_id) DO UPDATE SET
            status = excluded.status,
            notes = CASE WHEN excluded.notes != '' THEN excluded.notes ELSE squad_plan_items.notes END,
            custom_pos = COALESCE(excluded.custom_pos, squad_plan_items.custom_pos),
            updated_at = excluded.updated_at
        """
        with self.connect() as conn:
            conn.execute(sql, (plan_id, player_id, status, notes, custom_pos, _now_iso()))

    def set_squad_plan_custom_pos(self, plan_id: int, player_id: str, custom_pos: str) -> None:
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT status FROM squad_plan_items WHERE plan_id = ? AND player_id = ?",
                (plan_id, player_id),
            ).fetchone()
            status = str(existing["status"]) if existing else "Fica"
            conn.execute(
                """
                INSERT INTO squad_plan_items (plan_id, player_id, status, notes, custom_pos, updated_at)
                VALUES (?, ?, ?, '', ?, ?)
                ON CONFLICT(plan_id, player_id) DO UPDATE SET
                    custom_pos = excluded.custom_pos,
                    updated_at = excluded.updated_at
                """,
                (plan_id, player_id, status, custom_pos, _now_iso()),
            )

    def toggle_squad_plan_item_loan(self, plan_id: int, player_id: str) -> bool:
        """Alterna o indicador de jogador emprestado (is_loaned) e ajusta o status para Compra/Fica."""
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT status, COALESCE(is_loaned, 0) AS is_loaned FROM squad_plan_items WHERE plan_id = ? AND player_id = ?",
                (plan_id, player_id),
            ).fetchone()
            cur_loan = bool(existing["is_loaned"]) if existing else False
            new_loan = not cur_loan
            cur_status = str(existing["status"]) if existing else "Fica"
            if new_loan:
                new_status = cur_status if cur_status in ("Compra", "Libera") else "Compra"
            else:
                new_status = "Fica" if cur_status == "Compra" else cur_status
            conn.execute(
                """
                INSERT INTO squad_plan_items (plan_id, player_id, status, notes, is_loaned, updated_at)
                VALUES (?, ?, ?, '', ?, ?)
                ON CONFLICT(plan_id, player_id) DO UPDATE SET
                    status = excluded.status,
                    is_loaned = excluded.is_loaned,
                    updated_at = excluded.updated_at
                """,
                (plan_id, player_id, new_status, 1 if new_loan else 0, _now_iso()),
            )
            return new_loan

    def reset_squad_plan(self, plan_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM squad_plan_items WHERE plan_id = ?", (plan_id,))
            conn.execute("UPDATE squad_plans SET lineup_json = NULL WHERE id = ?", (plan_id,))

    def save_squad_plan_lineup(self, plan_id: int, formation: str, lineup_json: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE squad_plans SET formation = ?, lineup_json = ? WHERE id = ?",
                (formation, lineup_json, plan_id),
            )

    def get_squad_plan_meta(self, plan_id: int) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM squad_plans WHERE id = ?", (plan_id,)).fetchone()
            return dict(row) if row else None

    def remove_squad_plan_item(self, plan_id: int, player_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM squad_plan_items WHERE plan_id = ? AND player_id = ?",
                (plan_id, player_id),
            )

    def get_squad_plan_items(self, plan_id: int) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM squad_plan_items WHERE plan_id = ?", (plan_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ---------- CLUBES, CLASSIFICAÇÃO, JOGOS E META DE SYNC ----------

    def upsert_clubs(self, clubs: list[dict[str, Any]]) -> None:
        if not clubs:
            return
        now = _now_iso()
        sql = """
        INSERT INTO clubs (clube, liga_id, logo_url, short_name, espn_team_id, updated_at)
        VALUES (:clube, :liga_id, :logo_url, :short_name, :espn_team_id, :updated_at)
        ON CONFLICT(clube) DO UPDATE SET
            liga_id = COALESCE(excluded.liga_id, clubs.liga_id),
            logo_url = COALESCE(excluded.logo_url, clubs.logo_url),
            short_name = COALESCE(excluded.short_name, clubs.short_name),
            espn_team_id = COALESCE(excluded.espn_team_id, clubs.espn_team_id),
            updated_at = excluded.updated_at
        """
        rows = [
            {
                "clube": c["clube"],
                "liga_id": c.get("liga_id"),
                "logo_url": c.get("logo_url"),
                "short_name": c.get("short_name"),
                "espn_team_id": c.get("espn_team_id"),
                "updated_at": now,
            }
            for c in clubs
        ]
        with self.connect() as conn:
            conn.executemany(sql, rows)

    def get_club_espn_id(self, clube: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT espn_team_id FROM clubs WHERE clube = ?", (clube,)).fetchone()
            if row and row["espn_team_id"]:
                return str(row["espn_team_id"])
            row = conn.execute(
                "SELECT espn_team_id FROM clubs WHERE lower(clube) LIKE ? LIMIT 1",
                (f"%{clube.lower()}%",),
            ).fetchone()
            return str(row["espn_team_id"]) if row and row["espn_team_id"] else None

    def get_club_logo(self, clube: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT logo_url FROM clubs WHERE clube = ?", (clube,)).fetchone()
            if row and row["logo_url"]:
                return str(row["logo_url"])
            # Fallback por correspondência parcial (ex.: "Vasco da Gama" vs "CR Vasco da Gama")
            row = conn.execute(
                "SELECT logo_url FROM clubs WHERE lower(clube) LIKE ? OR ? LIKE '%' || lower(clube) || '%' LIMIT 1",
                (f"%{clube.lower()}%", clube.lower()),
            ).fetchone()
            return str(row["logo_url"]) if row and row["logo_url"] else None

    def get_all_club_logos(self) -> dict[str, str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT clube, logo_url FROM clubs WHERE logo_url IS NOT NULL").fetchall()
            return {str(r["clube"]): str(r["logo_url"]) for r in rows}

    def update_club_world_rankings(self, rankings: list[dict[str, Any]]) -> int:
        """Atualiza posição, pontuação mundial e URL do perfil (FootballDatabase) na tabela clubs."""
        if not rankings:
            return 0
        now = _now_iso()
        sql = """
        UPDATE clubs
        SET world_rank = :world_rank,
            world_points = :world_points,
            fdb_url = COALESCE(:fdb_url, fdb_url),
            updated_at = :updated_at
        WHERE clube = :clube
        """
        rows = [
            {
                "clube": str(r["clube"]),
                "world_rank": int(r["world_rank"]) if r.get("world_rank") is not None else None,
                "world_points": int(r["world_points"]) if r.get("world_points") is not None else None,
                "fdb_url": str(r["fdb_url"]) if r.get("fdb_url") else None,
                "updated_at": now,
            }
            for r in rankings
        ]
        with self.connect() as conn:
            cur = conn.executemany(sql, rows)
            return int(cur.rowcount or 0)

    def get_club_ranking_profile(self, clube: str) -> dict[str, Any] | None:
        """Retorna dados de ranking (Mundial/Continental/Nacional + histórico) de um clube."""
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT clube, world_rank, world_points, fdb_url,
                       continental_rank, continental_label,
                       national_rank, national_label,
                       ranking_history_json, ranking_profile_updated_at
                FROM clubs
                WHERE clube = ?
                """,
                (clube,),
            ).fetchone()
            return dict(row) if row else None

    def save_club_ranking_profile(self, clube: str, profile: dict[str, Any]) -> None:
        """Salva cache local de rankings detalhados e histórico mensal do clube."""
        now = _now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE clubs
                SET world_rank = COALESCE(?, world_rank),
                    world_points = COALESCE(?, world_points),
                    continental_rank = ?,
                    continental_label = ?,
                    national_rank = ?,
                    national_label = ?,
                    ranking_history_json = ?,
                    ranking_profile_updated_at = ?,
                    updated_at = ?
                WHERE clube = ?
                """,
                (
                    profile.get("world_rank"),
                    profile.get("world_points"),
                    profile.get("continental_rank"),
                    profile.get("continental_label"),
                    profile.get("national_rank"),
                    profile.get("national_label"),
                    profile.get("ranking_history_json"),
                    now,
                    now,
                    clube,
                ),
            )

    def get_club_world_rankings(self) -> dict[str, dict[str, int | None]]:
        """Retorna {clube: {'world_rank': int|None, 'world_points': int|None}}."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT clube, world_rank, world_points FROM clubs WHERE world_points IS NOT NULL"
            ).fetchall()
            return {
                str(r["clube"]): {
                    "world_rank": int(r["world_rank"]) if r["world_rank"] is not None else None,
                    "world_points": int(r["world_points"]) if r["world_points"] is not None else None,
                }
                for r in rows
            }

    def upsert_club_league_stats(self, liga_id: str, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        now = _now_iso()
        sql = """
        INSERT INTO club_league_stats (
            liga_id, clube, matches_sampled,
            goals_pg, goals_against_pg, possession_pct, big_chances_pg,
            xg_pg, xga_pg, shots_pg, shots_on_target_pg,
            passes_acc_pg, passes_att_pg, pass_pct,
            fouls_pg, yellow_pg, red_pg, corners_pg, updated_at
        ) VALUES (
            :liga_id, :clube, :matches_sampled,
            :goals_pg, :goals_against_pg, :possession_pct, :big_chances_pg,
            :xg_pg, :xga_pg, :shots_pg, :shots_on_target_pg,
            :passes_acc_pg, :passes_att_pg, :pass_pct,
            :fouls_pg, :yellow_pg, :red_pg, :corners_pg, :updated_at
        )
        ON CONFLICT(liga_id, clube) DO UPDATE SET
            matches_sampled = excluded.matches_sampled,
            goals_pg = excluded.goals_pg,
            goals_against_pg = excluded.goals_against_pg,
            possession_pct = excluded.possession_pct,
            big_chances_pg = excluded.big_chances_pg,
            xg_pg = excluded.xg_pg,
            xga_pg = excluded.xga_pg,
            shots_pg = excluded.shots_pg,
            shots_on_target_pg = excluded.shots_on_target_pg,
            passes_acc_pg = excluded.passes_acc_pg,
            passes_att_pg = excluded.passes_att_pg,
            pass_pct = excluded.pass_pct,
            fouls_pg = excluded.fouls_pg,
            yellow_pg = excluded.yellow_pg,
            red_pg = excluded.red_pg,
            corners_pg = excluded.corners_pg,
            updated_at = excluded.updated_at
        """
        payload = [{**r, "liga_id": liga_id, "updated_at": now} for r in rows]
        with self.connect() as conn:
            conn.executemany(sql, payload)
        return len(payload)

    def get_club_league_stats_df(self, liga_id: str) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query(
                "SELECT * FROM club_league_stats WHERE liga_id = ?",
                conn,
                params=[liga_id],
            )

    def get_club_fixtures_df(self, clube: str, limit: int = 8) -> pd.DataFrame:
        token = f"%{clube.lower().split()[0]}%"
        with self.connect() as conn:
            return pd.read_sql_query(
                """
                SELECT * FROM league_fixtures
                WHERE lower(home_team) LIKE ? OR lower(away_team) LIKE ?
                ORDER BY match_date DESC
                LIMIT ?
                """,
                conn,
                params=[token, token, limit],
            )

    def upsert_standings(self, liga_id: str, temporada: str, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        now = _now_iso()
        sql = """
        INSERT INTO league_standings (
            liga_id, temporada, rank, clube, logo_url,
            jogos, vitorias, empates, derrotas, gols_pro, gols_contra, saldo_gols, pontos, updated_at
        ) VALUES (
            :liga_id, :temporada, :rank, :clube, :logo_url,
            :jogos, :vitorias, :empates, :derrotas, :gols_pro, :gols_contra, :saldo_gols, :pontos, :updated_at
        )
        ON CONFLICT(liga_id, temporada, clube) DO UPDATE SET
            rank = excluded.rank,
            logo_url = COALESCE(excluded.logo_url, league_standings.logo_url),
            jogos = excluded.jogos,
            vitorias = excluded.vitorias,
            empates = excluded.empates,
            derrotas = excluded.derrotas,
            gols_pro = excluded.gols_pro,
            gols_contra = excluded.gols_contra,
            saldo_gols = excluded.saldo_gols,
            pontos = excluded.pontos,
            updated_at = excluded.updated_at
        """
        payload = [{**r, "liga_id": liga_id, "temporada": str(temporada), "updated_at": now} for r in rows]
        with self.connect() as conn:
            conn.execute("DELETE FROM league_standings WHERE liga_id = ? AND temporada = ?", (liga_id, str(temporada)))
            conn.executemany(sql, payload)
        return len(payload)

    def get_standings_df(self, liga_id: str, temporada: str | None = None) -> pd.DataFrame:
        with self.connect() as conn:
            if temporada:
                df = pd.read_sql_query(
                    "SELECT * FROM league_standings WHERE liga_id = ? AND temporada = ? ORDER BY rank ASC",
                    conn,
                    params=[liga_id, str(temporada)],
                )
                if not df.empty:
                    return df
            return pd.read_sql_query(
                """
                SELECT * FROM league_standings
                WHERE liga_id = ?
                  AND temporada = (SELECT MAX(temporada) FROM league_standings WHERE liga_id = ?)
                ORDER BY rank ASC
                """,
                conn,
                params=[liga_id, liga_id],
            )

    def upsert_fixtures(self, fixtures: list[dict[str, Any]]) -> int:
        if not fixtures:
            return 0
        now = _now_iso()
        sql = """
        INSERT INTO league_fixtures (
            fixture_id, liga_id, temporada, match_date,
            home_team, home_logo, away_team, away_logo,
            home_score, away_score, status, competition_name, updated_at
        ) VALUES (
            :fixture_id, :liga_id, :temporada, :match_date,
            :home_team, :home_logo, :away_team, :away_logo,
            :home_score, :away_score, :status, :competition_name, :updated_at
        )
        ON CONFLICT(fixture_id) DO UPDATE SET
            match_date = excluded.match_date,
            home_score = excluded.home_score,
            away_score = excluded.away_score,
            status = excluded.status,
            competition_name = COALESCE(excluded.competition_name, league_fixtures.competition_name),
            updated_at = excluded.updated_at
        """
        payload = [{**f, "competition_name": f.get("competition_name"), "updated_at": now} for f in fixtures]
        with self.connect() as conn:
            conn.executemany(sql, payload)
        return len(payload)

    def get_recent_fixtures_df(self, liga_id: str, limit: int = 12) -> pd.DataFrame:
        with self.connect() as conn:
            return pd.read_sql_query(
                """
                SELECT * FROM league_fixtures
                WHERE liga_id = ?
                ORDER BY match_date DESC
                LIMIT ?
                """,
                conn,
                params=[liga_id, limit],
            )

    def set_sync_meta(self, key: str, value: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO sync_meta (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, _now_iso()),
            )

    def get_sync_meta(self, key: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM sync_meta WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row else None
