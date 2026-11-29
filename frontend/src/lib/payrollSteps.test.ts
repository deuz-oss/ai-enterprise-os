import { describe, expect, it } from "vitest";
import { nextStep, prevStep, stepSectionClass } from "./payrollSteps";
import { nextTabParams } from "./tabParam";

describe("payrollSteps", () => {
  it("langkah aktif selalu tampil, langkah lain hanya disembunyikan di bawah md", () => {
    expect(stepSectionClass("run", "run")).toBe("space-y-4");
    expect(stepSectionClass("slip", "run")).toBe("hidden space-y-4 md:block");
  });

  it("navigasi maju/mundur berhenti di ujung", () => {
    expect(nextStep("siapkan")).toBe("run");
    expect(nextStep("laporan")).toBeNull();
    expect(prevStep("siapkan")).toBeNull();
    expect(prevStep("slip")).toBe("run");
  });

  it("langkah disimpan di ?langkah= tanpa mengganggu ?tab=", () => {
    const next = nextTabParams(new URLSearchParams("tab=x"), "slip", "siapkan", "langkah");
    expect(next.toString()).toBe("tab=x&langkah=slip");
    expect(nextTabParams(next, "siapkan", "siapkan", "langkah").toString()).toBe("tab=x");
  });
});
