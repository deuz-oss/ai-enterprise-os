import { describe, expect, it } from "vitest";
import { closeSteps } from "./closeChecklist";

describe("closeSteps", () => {
  it("blocker dulu, lalu urutan kerja; tiap langkah punya tujuan", () => {
    const steps = closeSteps([
      { code: "depreciation_pending", severity: "warning", detail: "", items: ["Server"] },
      { code: "bank_lines_unreconciled", severity: "warning", detail: "", items: ["x"] },
      { code: "memorial_unposted", severity: "error", detail: "", items: ["a"] },
    ]);
    expect(steps.map((s) => s.code)).toEqual([
      "memorial_unposted",
      "bank_lines_unreconciled",
      "depreciation_pending",
    ]);
    expect(steps[0].to).toBe("/accounting?tab=jurnal");
  });
  it("kode tidak dikenal tetap tampil dengan detail sebagai aksi", () => {
    const [step] = closeSteps([{ code: "baru", severity: "warning", detail: "Sesuatu", items: [] }]);
    expect(step.action).toBe("Sesuatu");
    expect(step.to).toBeUndefined();
  });
});
