import { describe, expect, it } from "vitest";
import { nextTabParams, parseTab } from "./tabParam";

const TABS = ["ringkasan", "kontrak", "riwayat"] as const;

describe("parseTab", () => {
  it("menerima tab yang dikenal", () => {
    expect(parseTab("kontrak", TABS, "ringkasan")).toBe("kontrak");
  });
  it("nilai kosong atau tidak dikenal jatuh ke default", () => {
    expect(parseTab(null, TABS, "ringkasan")).toBe("ringkasan");
    expect(parseTab("", TABS, "ringkasan")).toBe("ringkasan");
    expect(parseTab("gaji", TABS, "ringkasan")).toBe("ringkasan");
  });
});

describe("nextTabParams", () => {
  it("menulis tab non-default dan mempertahankan parameter lain", () => {
    const next = nextTabParams(new URLSearchParams("lead=7"), "riwayat", "ringkasan");
    expect(next.get("tab")).toBe("riwayat");
    expect(next.get("lead")).toBe("7");
  });
  it("tab default menghapus parameter", () => {
    const next = nextTabParams(new URLSearchParams("tab=riwayat&x=1"), "ringkasan", "ringkasan");
    expect(next.has("tab")).toBe(false);
    expect(next.get("x")).toBe("1");
  });
});
