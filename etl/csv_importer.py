from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from db.database import Database


def import_players_from_csv(db: Database, csv_path: Path | str, source: str = "csv_import") -> int:
    """
    Importa estatísticas de jogadores de um arquivo CSV/Excel no padrão das colunas do Vascout.
    Útil para adicionar ligas extras ou dados físicos de DESEMPENHO DE CORRIDA.
    """
    path = Path(csv_path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    else:
        df = pd.read_csv(path)

    required = {"player_id", "nome", "posicao", "clube", "liga_id", "temporada"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes no arquivo: {sorted(missing)}")

    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        clean = {k: (None if pd.isna(v) else v) for k, v in row.items()}
        clean["source"] = source
        records.append(clean)

    return db.upsert_player_seasons(records)
