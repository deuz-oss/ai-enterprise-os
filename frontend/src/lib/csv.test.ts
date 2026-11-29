import { describe, expect, it } from "vitest";
import { csvCell, toCsv } from "./csv";

describe("csvCell", () => {
  it("mengutip koma, kutip, dan baris baru", () => {
    expect(csvCell("PT A, Tbk")).toBe('"PT A, Tbk"');
    expect(csvCell('Kata "kutip"')).toBe('"Kata ""kutip"""');
    expect(csvCell("baris\nbaru")).toBe('"baris\nbaru"');
  });
  it("menetralkan awalan rumus tetapi membiarkan angka negatif", () => {
    expect(csvCell("=HYPERLINK(1)")).toBe("'=HYPERLINK(1)");
    expect(csvCell("@cmd")).toBe("'@cmd");
    expect(csvCell("-1500")).toBe("-1500");
    expect(csvCell(-1500)).toBe("-1500");
  });
  it("kosong untuk null/undefined/NaN, Ya/Tidak untuk boolean", () => {
    expect(csvCell(null)).toBe("");
    expect(csvCell(undefined)).toBe("");
    expect(csvCell(Number.NaN)).toBe("");
    expect(csvCell(true)).toBe("Ya");
  });
});

describe("toCsv", () => {
  it("menyusun header dan baris dengan CRLF", () => {
    expect(toCsv(["Nama", "Gaji"], [["Ani", 5000000], ["Budi", null]])).toBe(
      "Nama,Gaji\r\nAni,5000000\r\nBudi,"
    );
  });
});
