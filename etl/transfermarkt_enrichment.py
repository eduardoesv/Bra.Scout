from __future__ import annotations

import io
import os
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from config.loader import DATA_DIR, ROOT_DIR
from db.database import Database


KAGGLE_TM_DATASET = "davidcariboo/player-scores"
KAGGLE_TM_FILE = "players.csv"


def get_kaggle_token() -> str | None:
    """Lê KAGGLE_API_TOKEN do ambiente ou do arquivo .env na raiz do projeto."""
    token = os.getenv("KAGGLE_API_TOKEN", "").strip()
    if token:
        return token

    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "KAGGLE_API_TOKEN":
                val = v.strip().strip('"').strip("'")
                if val:
                    return val
    return None


def _norm_text(text: Any) -> str:
    norm = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", norm.lower()).strip()


def _extract_birth_year(dob: Any) -> int | None:
    s = str(dob or "").strip()
    if len(s) >= 4 and s[:4].isdigit():
        return int(s[:4])
    return None


def download_transfermarkt_players_from_kaggle(
    dest_path: Path | None = None,
    timeout: float = 60.0,
) -> Path:
    """
    Baixa o arquivo oficial `players.csv` do dataset Transfermarkt (davidcariboo/player-scores)
    via API oficial do Kaggle usando KAGGLE_API_TOKEN (Bearer).
    """
    token = get_kaggle_token()
    if not token:
        raise RuntimeError("Token KAGGLE_API_TOKEN não encontrado no arquivo .env.")

    out_path = dest_path or (DATA_DIR / "raw" / "transfermarkt_players.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    url = f"https://www.kaggle.com/api/v1/datasets/download/{KAGGLE_TM_DATASET}/{KAGGLE_TM_FILE}"
    headers = {"Authorization": f"Bearer {token}"}

    resp = httpx.get(url, headers=headers, timeout=timeout, follow_redirects=True)
    resp.raise_for_status()

    content = resp.content
    if content[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if not csv_names:
                raise RuntimeError("ZIP baixado do Kaggle não contém arquivo CSV.")
            out_path.write_bytes(zf.read(csv_names[0]))
    else:
        out_path.write_bytes(content)

    return out_path


def enrich_from_transfermarkt_csv(db: Database, csv_path: Path | str) -> int:
    """
    Enriquece os jogadores cadastrados usando matching RIGOROSO para evitar fotos/valores
    de homônimos (ex.: 'Pedro', 'David', 'Jair'):
      1º: Nome + Ano de nascimento (ou idade ±1)
      2º: Nome + Clube (substring compatível)
      3º: Nome completo (>= 2 palavras) APENAS se for único no dataset do Transfermarkt
    """
    df_tm = pd.read_csv(csv_path)
    name_col = next((c for c in ("name", "player_name", "nome") if c in df_tm.columns), None)
    if not name_col:
        raise ValueError("Arquivo CSV do Transfermarkt precisa conter a coluna 'name' (ou 'nome').")

    df_tm["_name_key"] = df_tm[name_col].apply(_norm_text)
    df_tm["_club_key"] = df_tm.get("current_club_name", pd.Series("", index=df_tm.index)).apply(_norm_text)
    df_tm["_birth_year"] = df_tm.get("date_of_birth", pd.Series(None, index=df_tm.index)).apply(_extract_birth_year)

    # Agrupa candidatos por nome normalizado
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in df_tm.to_dict(orient="records"):
        k = rec["_name_key"]
        if k:
            grouped.setdefault(k, []).append(rec)

    foot_map = {"right": "Direito", "left": "Esquerdo", "both": "Ambidestro"}
    sub_pos_map = {
        "goalkeeper": "GL",
        "centre-back": "ZG",
        "center-back": "ZG",
        "left-back": "LT",
        "right-back": "LT",
        "defensive midfield": "VOL",
        "central midfield": "MEI",
        "attacking midfield": "MEI",
        "left midfield": "PT",
        "right midfield": "PT",
        "left winger": "PT",
        "right winger": "PT",
        "second striker": "CT",
        "centre-forward": "CT",
        "center-forward": "CT",
    }

    def _pick_match(nome: str, clube: str, birth_year: int | None, idade: int | None) -> dict[str, Any] | None:
        key = _norm_text(nome)
        cands = grouped.get(key)
        if not cands:
            return None

        # Estima birth_year pela idade caso não esteja preenchido
        est_by = birth_year or ((2026 - int(idade)) if idade else None)
        club_norm = _norm_text(clube)
        club_tokens = [w for w in club_norm.split() if len(w) >= 4]

        # 1. Match por Clube + Ano de nascimento
        if est_by and club_tokens:
            for c in cands:
                c_by = c.get("_birth_year")
                c_club = c.get("_club_key", "")
                if c_by and abs(c_by - est_by) <= 1 and any(tok in c_club for tok in club_tokens):
                    return c

        # 2. Match por Ano de nascimento exato (ou ±1 se único)
        if est_by:
            by_matches = [c for c in cands if c.get("_birth_year") and abs(c["_birth_year"] - est_by) <= 1]
            if len(by_matches) == 1:
                return by_matches[0]
            if len(by_matches) > 1 and club_tokens:
                for c in by_matches:
                    if any(tok in c.get("_club_key", "") for tok in club_tokens):
                        return c

        # 3. Match por Clube compatível
        if club_tokens:
            club_matches = [c for c in cands if any(tok in c.get("_club_key", "") for tok in club_tokens)]
            if len(club_matches) == 1:
                return club_matches[0]

        # 4. Último recurso: SOMENTE se nome tiver >= 2 palavras E existir apenas 1 jogador com esse nome
        if len(key.split()) >= 2 and len(cands) == 1:
            return cands[0]

        return None

    updated = 0
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT DISTINCT player_id, nome, clube, birth_year, idade FROM player_seasons"
        ).fetchall()
        for row in rows:
            tm = _pick_match(row["nome"], row["clube"], row["birth_year"], row["idade"])
            if not tm:
                continue

            val = tm.get("market_value_in_eur", tm.get("valor_mercado_eur"))
            contract = tm.get("contract_expiration_date", tm.get("fim_contrato"))
            height = tm.get("height_in_cm", tm.get("altura_cm"))
            foot_raw = str(tm.get("foot", tm.get("pe_dominante", "")) or "").strip().lower()
            foot = foot_map.get(foot_raw, tm.get("pe_dominante"))
            nat = tm.get("country_of_citizenship", tm.get("nacionalidade"))
            photo = tm.get("image_url", tm.get("foto_url"))
            sub_pos_raw = str(tm.get("sub_position", "") or "").strip().lower()
            mapped_pos = sub_pos_map.get(sub_pos_raw)

            conn.execute(
                """
                UPDATE player_seasons
                SET valor_mercado_eur = COALESCE(?, valor_mercado_eur),
                    fim_contrato = COALESCE(?, fim_contrato),
                    altura_cm = COALESCE(?, altura_cm),
                    pe_dominante = COALESCE(?, pe_dominante),
                    nacionalidade = COALESCE(?, nacionalidade),
                    foto_url = CASE
                        WHEN foto_url LIKE '%api-sports.io%' THEN foto_url
                        ELSE COALESCE(?, foto_url)
                    END,
                    posicao = COALESCE(?, posicao)
                WHERE player_id = ?
                """,
                (
                    None if pd.isna(val) else float(val),
                    None if pd.isna(contract) else str(contract)[:10],
                    None if pd.isna(height) else int(float(height)),
                    None if (foot is None or pd.isna(foot)) else str(foot),
                    None if (nat is None or pd.isna(nat)) else str(nat),
                    None if (photo is None or pd.isna(photo)) else str(photo),
                    mapped_pos,
                    row["player_id"],
                ),
            )
            updated += 1

    return updated


def sync_transfermarkt_from_kaggle(db: Database) -> tuple[int, Path]:
    """Baixa o players.csv do Kaggle e enriquece os jogadores do banco local com matching rigoroso."""
    csv_path = download_transfermarkt_players_from_kaggle()
    updated = enrich_from_transfermarkt_csv(db, csv_path)
    return updated, csv_path
