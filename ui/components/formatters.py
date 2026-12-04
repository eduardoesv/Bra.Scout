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
