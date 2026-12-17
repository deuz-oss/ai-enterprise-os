import { describe, expect, it } from "vitest";
import { notificationLink } from "./notificationLink";

describe("notificationLink", () => {
  it("pengajuan cuti: HR/admin ke antrean persetujuan, karyawan ke Portal Saya", () => {
    expect(notificationLink("leave_request", "hr")).toBe("/employees#pengajuan-cuti");
    expect(notificationLink("leave_request", "admin")).toBe("/employees#pengajuan-cuti");
    expect(notificationLink("leave_request", "karyawan")).toBe("/portal-saya");
  });

  it("digest kepatuhan & jenis lain", () => {
    expect(notificationLink("compliance_digest:2026-W49", "hr")).toBe("/employees#kepatuhan");
    expect(notificationLink("payroll_run", "hr")).toBe("/payroll");
    expect(notificationLink("kpi_objective", "operations")).toBe("/kpi#persetujuan");
    expect(notificationLink("tidak_dikenal", "hr")).toBeNull();
    expect(notificationLink(null, "hr")).toBeNull();
  });
});
