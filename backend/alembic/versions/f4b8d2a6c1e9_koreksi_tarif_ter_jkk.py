"""koreksi tabel TER PPh 21 (PP 58/2023) dan tarif JKK (PP 44/2015)

Seed awal (g1h2i3j4k5l6) menyalin tabel TER dan tarif JKK yang keliru:
TER A/B/C berhenti di 19-20% (seharusnya sampai 34% dengan 44/40/41
lapis), dan JKK kelas II-V bergeser satu kelas (0,38% bukan tarif resmi,
1,74% hilang). Migrasi ini mengganti nilai lama HANYA di baris yang
isinya persis sama dengan seed lama, jadi tarif yang sudah diubah
pengguna tidak tersentuh. Payroll run yang sudah final aman karena
memakai snapshot tarif (pph21_snapshot / bpjs_snapshot).

Nilai ditulis literal (bukan impor konstanta app) supaya migrasi ini
tetap sama walau kode berubah di kemudian hari.

Revision ID: f4b8d2a6c1e9
Revises: e3a7c1d9b2f4
Create Date: 2026-12-14
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "f4b8d2a6c1e9"
down_revision: str | None = "e3a7c1d9b2f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD_TER_A = [
    [5400000, 0.0],
    [5650000, 0.0025],
    [5950000, 0.005],
    [6300000, 0.0075],
    [6750000, 0.01],
    [7500000, 0.0125],
    [8550000, 0.015],
    [9650000, 0.0175],
    [10750000, 0.02],
    [12050000, 0.0225],
    [13700000, 0.025],
    [15550000, 0.03],
    [17850000, 0.035],
    [20450000, 0.04],
    [23600000, 0.05],
    [27700000, 0.06],
    [33000000, 0.07],
    [39300000, 0.08],
    [47200000, 0.09],
    [57900000, 0.1],
    [74500000, 0.11],
    [104000000, 0.12],
    [178000000, 0.14],
    [350000000, 0.16],
    [500000000, 0.18],
    [None, 0.2],
]
_NEW_TER_A = [
    [5400000, 0.0],
    [5650000, 0.0025],
    [5950000, 0.005],
    [6300000, 0.0075],
    [6750000, 0.01],
    [7500000, 0.0125],
    [8550000, 0.015],
    [9650000, 0.0175],
    [10050000, 0.02],
    [10350000, 0.0225],
    [10700000, 0.025],
    [11050000, 0.03],
    [11600000, 0.035],
    [12500000, 0.04],
    [13750000, 0.05],
    [15100000, 0.06],
    [16950000, 0.07],
    [19750000, 0.08],
    [24150000, 0.09],
    [26450000, 0.1],
    [28000000, 0.11],
    [30050000, 0.12],
    [32400000, 0.13],
    [35400000, 0.14],
    [39100000, 0.15],
    [43850000, 0.16],
    [47800000, 0.17],
    [51400000, 0.18],
    [56300000, 0.19],
    [62200000, 0.2],
    [68600000, 0.21],
    [77500000, 0.22],
    [89000000, 0.23],
    [103000000, 0.24],
    [125000000, 0.25],
    [157000000, 0.26],
    [206000000, 0.27],
    [337000000, 0.28],
    [454000000, 0.29],
    [550000000, 0.3],
    [695000000, 0.31],
    [910000000, 0.32],
    [1400000000, 0.33],
    [None, 0.34],
]
_OLD_TER_B = [
    [6200000, 0.0],
    [6500000, 0.0025],
    [6850000, 0.005],
    [7300000, 0.0075],
    [9200000, 0.01],
    [10750000, 0.015],
    [11250000, 0.02],
    [11600000, 0.0225],
    [12600000, 0.025],
    [13600000, 0.03],
    [14950000, 0.035],
    [17300000, 0.04],
    [19200000, 0.05],
    [21750000, 0.06],
    [25450000, 0.07],
    [29850000, 0.08],
    [35400000, 0.09],
    [43000000, 0.1],
    [55500000, 0.11],
    [73500000, 0.12],
    [103500000, 0.14],
    [177500000, 0.16],
    [349500000, 0.18],
    [499500000, 0.19],
    [None, 0.2],
]
_NEW_TER_B = [
    [6200000, 0.0],
    [6500000, 0.0025],
    [6850000, 0.005],
    [7300000, 0.0075],
    [9200000, 0.01],
    [10750000, 0.015],
    [11250000, 0.02],
    [11600000, 0.025],
    [12600000, 0.03],
    [13600000, 0.04],
    [14950000, 0.05],
    [16400000, 0.06],
    [18450000, 0.07],
    [21850000, 0.08],
    [26000000, 0.09],
    [27700000, 0.1],
    [29350000, 0.11],
    [31450000, 0.12],
    [33950000, 0.13],
    [37100000, 0.14],
    [41100000, 0.15],
    [45800000, 0.16],
    [49500000, 0.17],
    [53800000, 0.18],
    [58500000, 0.19],
    [64000000, 0.2],
    [71000000, 0.21],
    [80000000, 0.22],
    [93000000, 0.23],
    [109000000, 0.24],
    [129000000, 0.25],
    [163000000, 0.26],
    [211000000, 0.27],
    [374000000, 0.28],
    [459000000, 0.29],
    [555000000, 0.3],
    [704000000, 0.31],
    [957000000, 0.32],
    [1405000000, 0.33],
    [None, 0.34],
]
_OLD_TER_C = [
    [6600000, 0.0],
    [6950000, 0.0025],
    [7350000, 0.005],
    [7800000, 0.0075],
    [8850000, 0.01],
    [9800000, 0.0125],
    [10950000, 0.015],
    [11200000, 0.02],
    [12050000, 0.0225],
    [13250000, 0.025],
    [15150000, 0.03],
    [17650000, 0.035],
    [19750000, 0.04],
    [23300000, 0.05],
    [27900000, 0.06],
    [33800000, 0.07],
    [41100000, 0.08],
    [50400000, 0.09],
    [64700000, 0.1],
    [85500000, 0.11],
    [122500000, 0.12],
    [198500000, 0.14],
    [402500000, 0.16],
    [499500000, 0.18],
    [None, 0.19],
]
_NEW_TER_C = [
    [6600000, 0.0],
    [6950000, 0.0025],
    [7350000, 0.005],
    [7800000, 0.0075],
    [8850000, 0.01],
    [9800000, 0.0125],
    [10950000, 0.015],
    [11200000, 0.0175],
    [12050000, 0.02],
    [12950000, 0.03],
    [14150000, 0.04],
    [15550000, 0.05],
    [17050000, 0.06],
    [19500000, 0.07],
    [22700000, 0.08],
    [26600000, 0.09],
    [28100000, 0.1],
    [30100000, 0.11],
    [32600000, 0.12],
    [35400000, 0.13],
    [38900000, 0.14],
    [43000000, 0.15],
    [47400000, 0.16],
    [51200000, 0.17],
    [55800000, 0.18],
    [60400000, 0.19],
    [66700000, 0.2],
    [74500000, 0.21],
    [83200000, 0.22],
    [95600000, 0.23],
    [110000000, 0.24],
    [134000000, 0.25],
    [169000000, 0.26],
    [221000000, 0.27],
    [390000000, 0.28],
    [463000000, 0.29],
    [561000000, 0.3],
    [709000000, 0.31],
    [965000000, 0.32],
    [1419000000, 0.33],
    [None, 0.34],
]

_OLD_JKK = {"1": 0.0024, "2": 0.0038, "3": 0.0054, "4": 0.0089, "5": 0.0127}
_NEW_JKK = {"1": 0.0024, "2": 0.0054, "3": 0.0089, "4": 0.0127, "5": 0.0174}

_TER_PAIRS = {
    "ter_a": (_OLD_TER_A, _NEW_TER_A),
    "ter_b": (_OLD_TER_B, _NEW_TER_B),
    "ter_c": (_OLD_TER_C, _NEW_TER_C),
}

_pph21 = sa.table(
    "pph21_configs",
    sa.column("id", sa.String()),
    sa.column("ter_a", sa.JSON()),
    sa.column("ter_b", sa.JSON()),
    sa.column("ter_c", sa.JSON()),
)
_bpjs = sa.table(
    "bpjs_configs",
    sa.column("id", sa.String()),
    sa.column("jkk_rates", sa.JSON()),
)


def _norm_brackets(raw: Any) -> list[tuple[float | None, float]] | None:
    try:
        return [(None if up is None else float(up), float(rate)) for up, rate in raw]
    except (TypeError, ValueError):
        return None


def _norm_jkk(raw: Any) -> dict[str, float] | None:
    try:
        return {str(k): float(v) for k, v in dict(raw).items()}
    except (TypeError, ValueError):
        return None


def _swap(direction: str) -> None:
    conn = op.get_bind()
    src_i, dst_i = (0, 1) if direction == "up" else (1, 0)

    for row in conn.execute(sa.select(_pph21)).mappings().all():
        values: dict[str, Any] = {}
        for col, pair in _TER_PAIRS.items():
            if _norm_brackets(row[col]) == _norm_brackets(pair[src_i]):
                values[col] = pair[dst_i]
        if values:
            conn.execute(sa.update(_pph21).where(_pph21.c.id == row["id"]).values(**values))

    jkk_pair = (_OLD_JKK, _NEW_JKK)
    for row in conn.execute(sa.select(_bpjs)).mappings().all():
        if _norm_jkk(row["jkk_rates"]) == _norm_jkk(jkk_pair[src_i]):
            conn.execute(
                sa.update(_bpjs).where(_bpjs.c.id == row["id"]).values(jkk_rates=jkk_pair[dst_i])
            )


def upgrade() -> None:
    _swap("up")


def downgrade() -> None:
    _swap("down")
