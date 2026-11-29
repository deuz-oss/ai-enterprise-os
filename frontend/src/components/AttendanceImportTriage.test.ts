import { describe, expect, it } from "vitest";
import { worstSeverity } from "./AttendanceImportTriage";

describe("worstSeverity", () => {
  it("error > warning > info", () => {
    const i = (severity: "error" | "warning" | "info") => ({ code: "x", severity, message: "m" });
    expect(worstSeverity([i("info"), i("warning")])).toBe("warning");
    expect(worstSeverity([i("warning"), i("error")])).toBe("error");
    expect(worstSeverity([i("info")])).toBe("info");
  });
});
