from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd


def format_currency_eur(value: Any) -> str:
    if value is None or pd.isna(value):
        return "—"
    val = float(value)
    if val >= 1_000_000:
        return f"€ {val / 1_000_000:.1f}M"
    if val >= 1_000:
        return f"€ {val / 1_000:.0f}k"
    return f"€ {val:.0f}"


def format_stat_value(value: Any, meta: dict[str, Any] | None = None) -> str:
    if value is None or pd.isna(value):
        return "—"
    ftype = (meta or {}).get("type", "float")
    unit = (meta or {}).get("unit", "")

    if ftype == "currency":
        return format_currency_eur(value)
    if ftype == "int":
        return f"{int(round(float(value)))}" + (f" {unit}" if unit else "")
    if ftype == "pct":
        return f"{float(value):.1f}%"
    if ftype == "float":
        txt = f"{float(value):.2f}".rstrip("0").rstrip(".")
        return f"{txt}" + (f" {unit}" if unit else "")
    return str(value)


def fmt_int(value: Any, suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "—"
    try:
        return f"{int(round(float(value)))}{suffix}"
    except (TypeError, ValueError):
        return "—"


def player_initials(name: str) -> str:
    parts = [p for p in str(name).strip().split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def is_contract_expiring_soon(fim_contrato: Any, months_threshold: int = 8) -> bool:
    if not fim_contrato or pd.isna(fim_contrato):
        return False
    try:
        exp = date.fromisoformat(str(fim_contrato)[:10])
        today = date(2026, 12, 3)
        delta_days = (exp - today).days
        return delta_days <= months_threshold * 30
    except ValueError:
        return False


def is_youth_player(player: Any) -> bool:
    """
    Classifica um atleta como da Base (Sub-20) apenas quando tem idade <= 20
    E ainda NÃO está consolidado no elenco profissional:
      - menos de 5 jogos na temporada
      - menos de 3 jogos como titular
      - menos de 300 minutos jogados
      - valor de mercado < €3M (ou sem valor registrado)
    Assim evita marcar titulares/estrelas jovens (ex.: Yamal, Cubarsí, Endrick) como Base.
    """
    if player is None:
        return False
    if isinstance(player, (dict, pd.Series)):
        idade = player.get("idade")
        jogos = player.get("jogos", 0)
        titular = player.get("jogos_titular", 0)
        minutos = player.get("minutos_totais", 0)
        valor = player.get("valor_mercado_eur", 0)
    else:
        idade = player
        jogos = titular = minutos = valor = 0

    if idade is None or pd.isna(idade):
        return False
    try:
        if int(round(float(idade))) > 20:
            return False
    except (TypeError, ValueError):
        return False

    def _num(v: Any) -> float:
        if v is None or pd.isna(v):
            return 0.0
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    if _num(jogos) >= 5 or _num(titular) >= 3 or _num(minutos) >= 300 or _num(valor) >= 3_000_000:
        return False
    return True


def is_youth_series(df: pd.DataFrame) -> pd.Series:
    """Versão vetorizada de `is_youth_player` para um DataFrame de jogadores."""
    if df.empty:
        return pd.Series(dtype=bool, index=df.index)
    age = pd.to_numeric(df["idade"], errors="coerce") if "idade" in df.columns else pd.Series(float("nan"), index=df.index)
    jogos = pd.to_numeric(df["jogos"], errors="coerce").fillna(0) if "jogos" in df.columns else pd.Series(0, index=df.index)
    titular = pd.to_numeric(df["jogos_titular"], errors="coerce").fillna(0) if "jogos_titular" in df.columns else pd.Series(0, index=df.index)
    minutos = pd.to_numeric(df["minutos_totais"], errors="coerce").fillna(0) if "minutos_totais" in df.columns else pd.Series(0, index=df.index)
    valor = pd.to_numeric(df["valor_mercado_eur"], errors="coerce").fillna(0) if "valor_mercado_eur" in df.columns else pd.Series(0, index=df.index)
    return (age <= 20) & (jogos < 5) & (titular < 3) & (minutos < 300) & (valor < 3_000_000)
