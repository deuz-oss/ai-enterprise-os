"""Perhitungan capaian & skor KPI — fungsi murni tanpa DB supaya mudah diuji.

Aturan (angka batas datang dari `KpiSettings`, bukan konstanta):

- Capaian satu KPI = aktual ÷ rencana (arah naik) atau rencana ÷ aktual
  (arah turun). Aktual 0 pada arah turun = capaian penuh (plafon).
- Warna KPI: capaian >= `kpi_green_min`% hijau, >= `kpi_yellow_min`% kuning,
  selain itu merah.
- Skor departemen = Σ(bobot × min(capaian, plafon)) ÷ Σ(bobot KPI yang sudah
  punya angka) × 100. KPI yang belum punya check-in tidak menurunkan skor;
  porsi bobot yang sudah terisi dilaporkan sebagai `coverage`.
- Warna departemen: skor >= `dept_green_min` hijau, >= `dept_yellow_min`
  kuning, selain itu merah.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.modules.kpi.models import KpiAggregation, KpiDirection

Band = Literal["green", "yellow", "red"]
ZERO = Decimal("0")
HUNDRED = Decimal("100")
QUARTER_MONTHS: dict[int, tuple[int, int, int]] = {
    1: (1, 2, 3),
    2: (4, 5, 6),
    3: (7, 8, 9),
    4: (10, 11, 12),
}


@dataclass(frozen=True)
class Thresholds:
    kpi_green_min: Decimal = Decimal("100")
    kpi_yellow_min: Decimal = Decimal("90")
    dept_green_min: Decimal = Decimal("95")
    dept_yellow_min: Decimal = Decimal("85")
    max_achievement_pct: Decimal = Decimal("100")


def parse_monthly_plan(raw: str | None) -> list[Decimal | None]:
    """JSON list 12 nilai -> list Decimal/None (panjang selalu 12)."""
    out: list[Decimal | None] = [None] * 12
    if not raw:
        return out
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return out
    if not isinstance(data, list):
        return out
    for i, v in enumerate(data[:12]):
        if v is None or v == "":
            continue
        try:
            out[i] = Decimal(str(v))
        except ArithmeticError:
            continue
    return out


def dump_monthly_plan(values: Sequence[Decimal | None] | None) -> str | None:
    if values is None:
        return None
    vals = list(values)[:12] + [None] * max(0, 12 - len(values))
    if all(v is None for v in vals):
        return None
    return json.dumps([None if v is None else str(v) for v in vals])


def plan_for_month(
    target: Decimal, aggregation: KpiAggregation, monthly_plan: Sequence[Decimal | None], month: int
) -> Decimal:
    """Rencana bulan `month` (1-12). Default: target tahunan ÷ 12 untuk KPI
    jumlahan, target itu sendiri untuk rata-rata/posisi akhir."""
    explicit = monthly_plan[month - 1] if 1 <= month <= len(monthly_plan) else None
    if explicit is not None:
        return explicit
    if aggregation == KpiAggregation.sum:
        return (target / Decimal(12)).quantize(Decimal("0.0001"))
    return target


def achievement(plan: Decimal, actual: Decimal, direction: KpiDirection) -> Decimal:
    """Rasio capaian (1 = tepat target). Tidak dibatasi; plafon di skor."""
    if direction == KpiDirection.up:
        if plan <= ZERO:
            return Decimal("1") if actual >= plan else ZERO
        return actual / plan
    # Arah turun: makin kecil makin baik.
    if actual <= ZERO:
        return Decimal("1") if plan >= ZERO else ZERO
    if plan <= ZERO:
        return ZERO
    return plan / actual


def kpi_band(ratio: Decimal | None, th: Thresholds) -> Band | None:
    if ratio is None:
        return None
    pct = ratio * HUNDRED
    if pct >= th.kpi_green_min:
        return "green"
    if pct >= th.kpi_yellow_min:
        return "yellow"
    return "red"


def dept_band(score: Decimal | None, th: Thresholds) -> Band | None:
    if score is None:
        return None
    if score >= th.dept_green_min:
        return "green"
    if score >= th.dept_yellow_min:
        return "yellow"
    return "red"


@dataclass(frozen=True)
class Aggregate:
    plan: Decimal
    actual: Decimal
    ratio: Decimal


def aggregate(
    values: Iterable[tuple[int, Decimal, Decimal]],
    aggregation: KpiAggregation,
    direction: KpiDirection,
) -> Aggregate | None:
    """Gabungkan (bulan, rencana, aktual) beberapa bulan jadi satu angka."""
    rows = sorted(values, key=lambda r: r[0])
    if not rows:
        return None
    if aggregation == KpiAggregation.sum:
        plan = sum((r[1] for r in rows), ZERO)
        actual = sum((r[2] for r in rows), ZERO)
    elif aggregation == KpiAggregation.last:
        plan, actual = rows[-1][1], rows[-1][2]
    else:
        n = Decimal(len(rows))
        plan = sum((r[1] for r in rows), ZERO) / n
        actual = sum((r[2] for r in rows), ZERO) / n
    return Aggregate(plan=plan, actual=actual, ratio=achievement(plan, actual, direction))


@dataclass(frozen=True)
class DeptScore:
    score: Decimal | None
    coverage: Decimal  # porsi bobot (0-100) yang sudah punya angka


def dept_score(items: Iterable[tuple[Decimal, Decimal | None]], th: Thresholds) -> DeptScore:
    """`items` = (bobot, rasio capaian atau None bila belum ada angka)."""
    cap = th.max_achievement_pct / HUNDRED
    total_weight = ZERO
    covered = ZERO
    weighted = ZERO
    for weight, ratio in items:
        total_weight += weight
        if ratio is None:
            continue
        covered += weight
        weighted += weight * min(ratio, cap)
    if covered <= ZERO:
        return DeptScore(score=None, coverage=ZERO)
    score = (weighted / covered * HUNDRED).quantize(Decimal("0.1"))
    coverage = (covered / total_weight * HUNDRED).quantize(Decimal("0.1")) if total_weight else ZERO
    return DeptScore(score=score, coverage=coverage)
