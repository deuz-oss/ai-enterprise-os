"""Perhitungan PPh 21 bulanan.

Parameter tarif dipisah dari logika kode sesuai prinsip roadmap:
semua angka regulasi hidup di konstanta tabel di bawah dan bisa diganti
tanpa menyentuh fungsi perhitungan.

Dua metode yang didukung (PMK 168/2023):
- **TER** (Tarif Efektif Rata-rata): metode default untuk pegawai tetap,
  berdasarkan penghasilan bruto bulanan dan kategori TER (A/B/C) dari
  status PTKP.
- **Pasal 17**: progresif atas PKP setahun. Untuk pegawai tetap dipakai di
  masa pajak terakhir (Desember): PPh 21 setahun dihitung dari bruto setahun
  dikurangi biaya jabatan (5%, maks Rp500.000 sebulan / Rp6.000.000 setahun),
  iuran JHT & JP yang dibayar karyawan, dan PTKP; hasilnya dikurangi PPh 21
  TER yang sudah dipotong Januari-November (`compute_pph21_masa_terakhir`).

Penghasilan bruto untuk TER maupun setahun termasuk premi JKK, JKM, dan BPJS
Kesehatan yang dibayar pemberi kerja (PMK 168/2023); iuran JHT & JP bagian
pemberi kerja tidak termasuk.

Tabel TER dicocokkan dengan Lampiran PP 58/2023 (Desember 2026).
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from app.core.money import ZERO, round_rupiah, to_decimal

Brackets = list[tuple[Decimal, Decimal]]

# ---------- Parameter regulasi (fallback jika DB kosong) ----------

PTKP_DIRI_SENDIRI = 54_000_000
PTKP_KAWIN = 4_500_000
PTKP_TANGGUNGAN = 4_500_000
MAX_TANGGUNGAN = 3

# Biaya jabatan (PMK 250/PMK.03/2008 jo. PMK 168/2023): 5% bruto,
# maks Rp500.000 sebulan (Rp6.000.000 setahun).
BIAYA_JABATAN_RATE = Decimal("0.05")
BIAYA_JABATAN_MAKS_BULANAN = Decimal(500_000)

# Pasal 17: lapisan (batas atas PKP setahun, tarif).
PASAL_17_BRACKETS: list[tuple[float, float]] = [
    (60_000_000, 0.05),
    (250_000_000, 0.15),
    (500_000_000, 0.25),
    (5_000_000_000, 0.30),
    (float("inf"), 0.35),
]

# Kategori TER menurut status PTKP.
TER_CATEGORY_A = {"tk_0", "tk_1", "k_0"}
TER_CATEGORY_B = {"tk_2", "tk_3", "k_1", "k_2"}
TER_CATEGORY_C = {"k_3"}

# Tabel TER per kategori: daftar (batas atas bruto bulanan, tarif), sesuai
# Lampiran PP 58/2023 (A: 44 lapis, B: 40 lapis, C: 41 lapis; tarif
# puncak 34%). Batas atas inklusif ("di atas X s.d. Y").
TER_A: list[tuple[float, float]] = [
    (5_400_000, 0.0),
    (5_650_000, 0.0025),
    (5_950_000, 0.005),
    (6_300_000, 0.0075),
    (6_750_000, 0.01),
    (7_500_000, 0.0125),
    (8_550_000, 0.015),
    (9_650_000, 0.0175),
    (10_050_000, 0.02),
    (10_350_000, 0.0225),
    (10_700_000, 0.025),
    (11_050_000, 0.03),
    (11_600_000, 0.035),
    (12_500_000, 0.04),
    (13_750_000, 0.05),
    (15_100_000, 0.06),
    (16_950_000, 0.07),
    (19_750_000, 0.08),
    (24_150_000, 0.09),
    (26_450_000, 0.1),
    (28_000_000, 0.11),
    (30_050_000, 0.12),
    (32_400_000, 0.13),
    (35_400_000, 0.14),
    (39_100_000, 0.15),
    (43_850_000, 0.16),
    (47_800_000, 0.17),
    (51_400_000, 0.18),
    (56_300_000, 0.19),
    (62_200_000, 0.2),
    (68_600_000, 0.21),
    (77_500_000, 0.22),
    (89_000_000, 0.23),
    (103_000_000, 0.24),
    (125_000_000, 0.25),
    (157_000_000, 0.26),
    (206_000_000, 0.27),
    (337_000_000, 0.28),
    (454_000_000, 0.29),
    (550_000_000, 0.3),
    (695_000_000, 0.31),
    (910_000_000, 0.32),
    (1_400_000_000, 0.33),
    (float("inf"), 0.34),
]

TER_B: list[tuple[float, float]] = [
    (6_200_000, 0.0),
    (6_500_000, 0.0025),
    (6_850_000, 0.005),
    (7_300_000, 0.0075),
    (9_200_000, 0.01),
    (10_750_000, 0.015),
    (11_250_000, 0.02),
    (11_600_000, 0.025),
    (12_600_000, 0.03),
    (13_600_000, 0.04),
    (14_950_000, 0.05),
    (16_400_000, 0.06),
    (18_450_000, 0.07),
    (21_850_000, 0.08),
    (26_000_000, 0.09),
    (27_700_000, 0.1),
    (29_350_000, 0.11),
    (31_450_000, 0.12),
    (33_950_000, 0.13),
    (37_100_000, 0.14),
    (41_100_000, 0.15),
    (45_800_000, 0.16),
    (49_500_000, 0.17),
    (53_800_000, 0.18),
    (58_500_000, 0.19),
    (64_000_000, 0.2),
    (71_000_000, 0.21),
    (80_000_000, 0.22),
    (93_000_000, 0.23),
    (109_000_000, 0.24),
    (129_000_000, 0.25),
    (163_000_000, 0.26),
    (211_000_000, 0.27),
    (374_000_000, 0.28),
    (459_000_000, 0.29),
    (555_000_000, 0.3),
    (704_000_000, 0.31),
    (957_000_000, 0.32),
    (1_405_000_000, 0.33),
    (float("inf"), 0.34),
]

TER_C: list[tuple[float, float]] = [
    (6_600_000, 0.0),
    (6_950_000, 0.0025),
    (7_350_000, 0.005),
    (7_800_000, 0.0075),
    (8_850_000, 0.01),
    (9_800_000, 0.0125),
    (10_950_000, 0.015),
    (11_200_000, 0.0175),
    (12_050_000, 0.02),
    (12_950_000, 0.03),
    (14_150_000, 0.04),
    (15_550_000, 0.05),
    (17_050_000, 0.06),
    (19_500_000, 0.07),
    (22_700_000, 0.08),
    (26_600_000, 0.09),
    (28_100_000, 0.1),
    (30_100_000, 0.11),
    (32_600_000, 0.12),
    (35_400_000, 0.13),
    (38_900_000, 0.14),
    (43_000_000, 0.15),
    (47_400_000, 0.16),
    (51_200_000, 0.17),
    (55_800_000, 0.18),
    (60_400_000, 0.19),
    (66_700_000, 0.2),
    (74_500_000, 0.21),
    (83_200_000, 0.22),
    (95_600_000, 0.23),
    (110_000_000, 0.24),
    (134_000_000, 0.25),
    (169_000_000, 0.26),
    (221_000_000, 0.27),
    (390_000_000, 0.28),
    (463_000_000, 0.29),
    (561_000_000, 0.3),
    (709_000_000, 0.31),
    (965_000_000, 0.32),
    (1_419_000_000, 0.33),
    (float("inf"), 0.34),
]


def _dec_brackets(raw: list[tuple[float, float]]) -> Brackets:
    """Tabel konstanta (float literal) -> Decimal eksak lewat `to_decimal`."""
    return [(to_decimal(upper), to_decimal(rate)) for upper, rate in raw]


def _deser_brackets(raw: Any) -> Brackets:
    """Deserialisasi JSON brackets: [upper|null, rate] -> [(upper|inf, rate)]."""
    result: Brackets = []
    for upper, rate in raw:
        result.append(
            (Decimal("Infinity") if upper is None else to_decimal(upper), to_decimal(rate))
        )
    return result


def _get_pph21_config(db, effective_date: date | None):
    # Sengaja tanpa try/except: dulu error DB ditelan -> diam-diam jatuh ke
    # konstanta kode (tarif bisa usang) dan slip terbit dgn pajak salah.
    if db is None or effective_date is None:
        return None
    from sqlalchemy import select

    from app.modules.rates.models import Pph21Config
    from app.modules.rates.scope import tenant_first, visible_clause

    return (
        db.execute(
            select(Pph21Config)
            .where(Pph21Config.effective_from <= effective_date, visible_clause(Pph21Config))
            .order_by(Pph21Config.effective_from.desc(), tenant_first(Pph21Config))
        )
        .scalars()
        .first()
    )


@dataclass(frozen=True)
class TaxProfile:
    """Status PTKP karyawan, mis. `k_2` = kawin, 2 tanggungan."""

    marital_status: str  # "tk" atau "k"
    dependents: int = 0
    _config: Any | None = None  # Pph21Config DB row atau None (fallback konstanta)

    @property
    def ptkp_key(self) -> str:
        max_dep = int(self._config.max_tanggungan) if self._config else MAX_TANGGUNGAN
        deps = min(max(self.dependents, 0), max_dep)
        return f"{self.marital_status}_{deps}"

    @property
    def ptkp_annual(self) -> Decimal:
        if self._config:
            base = to_decimal(self._config.ptkp_diri)
            if self.marital_status == "k":
                base += to_decimal(self._config.ptkp_kawin)
            deps = min(max(self.dependents, 0), int(self._config.max_tanggungan))
            return base + deps * to_decimal(self._config.ptkp_tanggungan)
        base = Decimal(PTKP_DIRI_SENDIRI)
        if self.marital_status == "k":
            base += PTKP_KAWIN
        deps = min(max(self.dependents, 0), MAX_TANGGUNGAN)
        return base + deps * PTKP_TANGGUNGAN

    @property
    def ter_table(self) -> Brackets:
        key = self.ptkp_key
        if self._config:
            # kategori masih hardcoded, tapi tabel dari DB
            if key in TER_CATEGORY_A:
                return _deser_brackets(self._config.ter_a)
            if key in TER_CATEGORY_B:
                return _deser_brackets(self._config.ter_b)
            return _deser_brackets(self._config.ter_c)
        if key in TER_CATEGORY_A:
            return _dec_brackets(TER_A)
        if key in TER_CATEGORY_B:
            return _dec_brackets(TER_B)
        return _dec_brackets(TER_C)

    @property
    def pasal17_brackets(self) -> Brackets:
        if self._config:
            return _deser_brackets(self._config.pasal17_brackets)
        return _dec_brackets(PASAL_17_BRACKETS)

    @classmethod
    def from_db(
        cls, db, effective_date: date | None, marital_status: str, dependents: int = 0
    ) -> "TaxProfile":
        cfg = _get_pph21_config(db, effective_date)
        return cls(marital_status=marital_status, dependents=dependents, _config=cfg)


def ter_category(profile: TaxProfile) -> str:
    key = profile.ptkp_key
    if key in TER_CATEGORY_A:
        return "A"
    if key in TER_CATEGORY_B:
        return "B"
    return "C"


def compute_ter(gross_monthly: Any, profile: TaxProfile) -> Decimal:
    """PPh 21 bulanan metode TER atas penghasilan bruto (rupiah penuh)."""
    gross = to_decimal(gross_monthly)
    for upper_bound, rate in profile.ter_table:
        if gross <= upper_bound:
            return round_rupiah(gross * rate)
    return ZERO


def _pasal17_atas_pkp(taxable: Decimal, profile: TaxProfile) -> Decimal:
    """Tarif progresif pasal 17 atas PKP setahun.

    PKP dibulatkan ke bawah ke ribuan rupiah penuh sebelum tarif diterapkan
    (ketentuan UU PPh).
    """
    taxable = max(taxable, ZERO)
    taxable = (taxable / 1000).to_integral_value(rounding=ROUND_FLOOR) * 1000
    tax = ZERO
    previous_bound = ZERO
    for upper_bound, rate in profile.pasal17_brackets:
        layer = min(taxable, upper_bound) - previous_bound
        if layer > 0:
            tax += layer * rate
        previous_bound = upper_bound
        if taxable <= upper_bound:
            break
    return round_rupiah(tax)


def compute_pasal17_annual(annual_gross: Any, profile: TaxProfile) -> Decimal:
    """PPh 21 setahun metode pasal 17 progresif atas PKP = bruto - PTKP.

    Dipakai preview rata-rata bulanan (pegawai tidak tetap). Pegawai tetap
    memakai `compute_pph21_setahun` yang memperhitungkan biaya jabatan dan
    iuran pensiun.
    """
    return _pasal17_atas_pkp(to_decimal(annual_gross) - profile.ptkp_annual, profile)


def biaya_jabatan(bruto_setahun: Any, bulan_bekerja: int) -> Decimal:
    """Biaya jabatan: 5% bruto, maks Rp500.000 x jumlah bulan bekerja."""
    bulan = min(max(bulan_bekerja, 1), 12)
    return round_rupiah(
        min(to_decimal(bruto_setahun) * BIAYA_JABATAN_RATE, BIAYA_JABATAN_MAKS_BULANAN * bulan)
    )


def compute_pph21_setahun(
    bruto_setahun: Any, iuran_pensiun_setahun: Any, bulan_bekerja: int, profile: TaxProfile
) -> Decimal:
    """PPh 21 terutang setahun pegawai tetap (pasal 17).

    PKP = bruto - biaya jabatan - iuran JHT & JP dibayar karyawan - PTKP.
    """
    bruto = to_decimal(bruto_setahun)
    neto = bruto - biaya_jabatan(bruto, bulan_bekerja) - to_decimal(iuran_pensiun_setahun)
    return _pasal17_atas_pkp(neto - profile.ptkp_annual, profile)


def compute_pph21_masa_terakhir(
    bruto_setahun: Any,
    iuran_pensiun_setahun: Any,
    bulan_bekerja: int,
    sudah_dipotong: Any,
    profile: TaxProfile,
) -> Decimal:
    """PPh 21 masa pajak terakhir (Desember) = PPh 21 setahun dikurangi PPh 21
    yang sudah dipotong di masa sebelumnya. Hasil negatif = kelebihan potong
    yang dikembalikan ke karyawan."""
    setahun = compute_pph21_setahun(bruto_setahun, iuran_pensiun_setahun, bulan_bekerja, profile)
    return round_rupiah(setahun - to_decimal(sudah_dipotong))


def compute_pasal17_monthly_average(
    monthly_gross: Any, months: int, profile: TaxProfile
) -> Decimal:
    """Prorata rata-rata bulanan dari hitungan pasal 17 setahun."""
    if months <= 0:
        return ZERO
    annual_tax = compute_pasal17_annual(to_decimal(monthly_gross) * months, profile)
    return round_rupiah(annual_tax / months)
