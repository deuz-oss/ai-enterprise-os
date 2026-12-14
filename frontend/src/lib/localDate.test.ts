import { describe, expect, it } from "vitest";

import { todayLocalIso } from "./localDate";

describe("todayLocalIso", () => {
  it("memakai tanggal lokal, bukan UTC", () => {
    // 1 Januari 2027 pukul 01.30 waktu lokal
    expect(todayLocalIso(new Date(2027, 0, 1, 1, 30))).toBe("2027-01-01");
  });

  it("menambah nol di depan bulan dan tanggal", () => {
    expect(todayLocalIso(new Date(2026, 2, 5, 23, 59))).toBe("2026-03-05");
  });
});
