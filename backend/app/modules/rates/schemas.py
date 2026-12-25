from datetime import date
from typing import Annotated, Any

from pydantic import AfterValidator, BaseModel, Field

from app.core.validation import Money, Rate

# [batas_atas | null, tarif]; null = tanpa batas (baris terakhir).
Bracket = tuple[Money | None, Rate]


def _valid_brackets(rows: list[Bracket]) -> list[Bracket]:
    """Tabel tarif yang salah bentuk dulu tersimpan dan merusak SEMUA
    perhitungan payroll & PPh 21 sesudahnya, jadi ditolak di pintu masuk."""
    *head, last = rows
    if last[0] is not None:
        raise ValueError("Baris terakhir harus tanpa batas atas (null)")
    uppers = [upper for upper, _ in head]
    if any(u is None for u in uppers):
        raise ValueError("Hanya baris terakhir yang boleh tanpa batas atas")
    if any(a >= b for a, b in zip(uppers, uppers[1:], strict=False)):  # type: ignore[operator]
        raise ValueError("Batas atas harus berurutan naik")
    return rows


Brackets = Annotated[
    list[Bracket], Field(min_length=1, max_length=200), AfterValidator(_valid_brackets)
]
JkkRates = Annotated[dict[Annotated[int, Field(ge=1, le=5)], Rate], Field(min_length=1)]


class Pph21ConfigCreate(BaseModel):
    effective_from: date
    ptkp_diri: Money = 54_000_000
    ptkp_kawin: Money = 4_500_000
    ptkp_tanggungan: Money = 4_500_000
    max_tanggungan: int = Field(default=3, ge=0, le=20)
    pasal17_brackets: Brackets  # list of [upper, rate], null for inf
    ter_a: Brackets
    ter_b: Brackets
    ter_c: Brackets


class Pph21ConfigOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    effective_from: date
    ptkp_diri: float
    ptkp_kawin: float
    ptkp_tanggungan: float
    max_tanggungan: int
    pasal17_brackets: Any
    ter_a: Any
    ter_b: Any
    ter_c: Any


class BpjsConfigCreate(BaseModel):
    effective_from: date
    kesehatan_employer: Rate = 0.04
    kesehatan_employee: Rate = 0.01
    kesehatan_cap: Money = 12_000_000
    jht_employer: Rate = 0.037
    jht_employee: Rate = 0.02
    jp_employer: Rate = 0.02
    jp_employee: Rate = 0.01
    jp_cap: Money = 10_547_400
    jkm_rate: Rate = 0.003
    jkk_rates: JkkRates
    default_jkk_category: int = Field(default=2, ge=1, le=5)


class BpjsConfigOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    effective_from: date
    kesehatan_employer: float
    kesehatan_employee: float
    kesehatan_cap: float
    jht_employer: float
    jht_employee: float
    jp_employer: float
    jp_employee: float
    jp_cap: float
    jkm_rate: float
    jkk_rates: Any
    default_jkk_category: int


class BillingTaxConfigCreate(BaseModel):
    effective_from: date
    ppn_rate: Rate = 0.11
    pph23_rate: Rate = 0.02
    due_days: int = Field(default=30, ge=0, le=365)


class BillingTaxConfigOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    effective_from: date
    ppn_rate: float
    pph23_rate: float
    due_days: int


class BankFeeCreate(BaseModel):
    bank_name: str = Field(min_length=1, max_length=100)
    fee: Money = 3500
    is_mandiri_group: bool = False


class BankFeeOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    bank_name: str
    fee: float
    is_mandiri_group: bool
