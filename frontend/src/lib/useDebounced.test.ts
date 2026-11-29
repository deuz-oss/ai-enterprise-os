import { describe, expect, it } from "vitest";
import { searchParam } from "./useDebounced";

describe("searchParam", () => {
  it("kosong atau spasi saja berarti tanpa filter", () => {
    expect(searchParam("")).toBe("");
    expect(searchParam("   ")).toBe("");
  });
  it("meng-encode karakter khusus dan memotong ke 100 karakter (batas backend)", () => {
    expect(searchParam(" INV/2026 & 50% ")).toBe("q=INV%2F2026%20%26%2050%25");
    expect(searchParam("x".repeat(150))).toBe(`q=${"x".repeat(100)}`);
  });
});
