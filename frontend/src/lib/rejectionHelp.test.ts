import { describe, expect, it } from "vitest";
import { nextStepFor, rejectionHelp } from "./rejectionHelp";

describe("rejectionHelp", () => {
  it("memetakan kode yang dikenal", () => {
    expect(rejectionHelp("invoice_no_payroll")?.next?.to).toBe("/payroll");
    expect(rejectionHelp("payroll_run_exists")?.why).toMatch(/satu run/);
  });
  it("kode tidak dikenal atau kosong -> null", () => {
    expect(rejectionHelp("metered_blocked")).toBeNull();
    expect(rejectionHelp(null)).toBeNull();
  });
  it("tombol disembunyikan bila sudah di halaman tujuan", () => {
    const help = rejectionHelp("invoice_no_payroll")!;
    expect(nextStepFor(help, "/payroll")).toBeUndefined();
    expect(nextStepFor(help, "/finance")?.label).toBe("Buka Payroll");
    // Tujuan dengan ?tab= tetap ditampilkan walau path sama (pindah tab).
    expect(nextStepFor(rejectionHelp("accounting_period_closed")!, "/accounting")?.to).toBe(
      "/accounting?tab=periode"
    );
  });
});
