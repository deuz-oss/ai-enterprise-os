import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Target } from "lucide-react";
import { api } from "../api/client";
import { kpiKeys, useKpiBoard, useKpiMe, useKpiPeriods, type Period } from "../api/kpi";
import { PageHeader } from "../components/workspace";
import { Button, EmptyState, PillTabs, QueryState, type PillTab } from "../components/ui";
import { ApprovalTab } from "./kpi/ApprovalTab";
import { BoardTab } from "./kpi/BoardTab";
import { CheckinTab } from "./kpi/CheckinTab";
import { errMsg, InlineError } from "./kpi/parts";
import { PlanTab } from "./kpi/PlanTab";
import { ReviewTab } from "./kpi/ReviewTab";
import { SettingsTab } from "./kpi/SettingsTab";

/**
 * KPI & Sasaran — alat pertama SPC untuk menyusun, memantau, dan mereview
 * KPI per departemen (rancangan: mockup "alur KPI 2027", terinspirasi
 * SunFish & ClickUp). Alurnya: head menyusun sasaran + KPI → koordinator
 * mereview → direksi mengunci → check-in bulanan → review kuartal.
 */

type TabKey = "papan" | "susun" | "persetujuan" | "checkin" | "review" | "pengaturan";

function tabFromHash(): TabKey {
  const h = window.location.hash.replace("#", "");
  return (["papan", "susun", "persetujuan", "checkin", "review", "pengaturan"] as const).find((k) => k === h) ?? "papan";
}

export default function Kpi() {
  const me = useKpiMe();
  const periods = useKpiPeriods();
  const [periodId, setPeriodId] = useState<string | null>(null);
  const [tab, setTabState] = useState<TabKey>(tabFromHash);
  const [deptId, setDeptId] = useState<string | null>(null);

  const list = periods.data ?? [];
  const thisYear = new Date().getFullYear();
  const period: Period | null =
    list.find((p) => p.id === periodId) ??
    list.find((p) => p.year === thisYear) ??
    list.find((p) => p.year === thisYear + 1) ??
    list[0] ??
    null;

  const board = useKpiBoard(period?.id ?? null);
  // Default departemen: yang dipimpin pengguna, kalau tidak yang pertama.
  useEffect(() => {
    if (deptId || !board.data || !me.data) return;
    const mine = board.data.departments.find((d) => me.data.head_department_ids.includes(d.department_id));
    const first = mine ?? board.data.departments[0];
    if (first) setDeptId(first.department_id);
  }, [board.data, me.data, deptId]);

  function setTab(key: TabKey) {
    setTabState(key);
    window.history.replaceState(null, "", `#${key}`);
  }

  const m = me.data;
  const depts = board.data?.departments ?? [];
  const waiting = depts.filter(
    (d) => (m?.is_coordinator && d.status === "submitted") || (m?.is_director && d.status === "reviewed")
  ).length;
  const tabs: PillTab[] = [
    { key: "papan", label: "Papan sasaran" },
    { key: "susun", label: "Susun KPI" },
    { key: "persetujuan", label: "Persetujuan", count: waiting || undefined },
    { key: "checkin", label: "Check-in" },
    { key: "review", label: "Review kuartal" },
    { key: "pengaturan", label: "Pengaturan" },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader
          icon={Target}
          title="KPI & Sasaran"
          subtitle="Susun, pantau, dan review KPI tiap departemen"
        />
        {list.length > 1 && period && (
          <label className="flex items-center gap-2 text-sm">
            <span className="text-[var(--text-muted)]">Periode</span>
            <select className="input" value={period.id} onChange={(e) => setPeriodId(e.target.value)}>
              {list.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                  {p.is_closed ? " (ditutup)" : ""}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      <QueryState query={me}>
        <QueryState query={periods}>
          {m &&
            (!period ? (
              m.is_admin ? (
                <CreatePeriod defaultYear={new Date().getMonth() >= 9 ? thisYear + 1 : thisYear} />
              ) : (
                <EmptyState
                  title="Periode KPI belum dibuat"
                  description="Admin atau management perlu membuat periode KPI tahun ini dulu."
                />
              )
            ) : (
              <div className="space-y-4">
                <PillTabs label="Bagian KPI" tabs={tabs} value={tab} onChange={(k) => setTab(k as TabKey)} />
                {tab === "papan" && (
                  <BoardTab
                    periodId={period.id}
                    settings={m.settings}
                    onOpenDept={(id) => {
                      setDeptId(id);
                      const d = depts.find((x) => x.department_id === id);
                      setTab(d?.status === "locked" ? "checkin" : "susun");
                    }}
                  />
                )}
                {tab === "susun" && <PlanTab period={period} me={m} deptId={deptId} onDeptChange={setDeptId} />}
                {tab === "persetujuan" && <ApprovalTab periodId={period.id} me={m} />}
                {tab === "checkin" && (
                  <CheckinTab period={period} settings={m.settings} deptId={deptId} onDeptChange={setDeptId} />
                )}
                {tab === "review" && <ReviewTab periodId={period.id} />}
                {tab === "pengaturan" && <SettingsTab me={m} period={period} />}
              </div>
            ))}
        </QueryState>
      </QueryState>
    </div>
  );
}

function CreatePeriod({ defaultYear }: { defaultYear: number }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: (body: { year: number; company_goal: string | null }) => api.post("/kpi/periods", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: kpiKeys.all }),
    onError: (e) => setError(errMsg(e)),
  });
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    create.mutate({
      year: Number(f.get("year")),
      company_goal: String(f.get("goal") || "").trim() || null,
    });
  }
  return (
    <form onSubmit={submit} className="card max-w-xl space-y-3">
      <p className="text-sm font-medium">Mulai periode KPI</p>
      <p className="text-sm text-[var(--text-muted)]">
        Buat periode tahunan dan tulis sasaran perusahaan. Setelah itu atur departemen dan head-nya di tab Pengaturan.
      </p>
      <label className="block text-sm">
        Tahun
        <input name="year" type="number" min={2000} max={2100} className="input mt-1 w-32" defaultValue={defaultYear} required />
      </label>
      <label className="block text-sm">
        Sasaran perusahaan
        <textarea name="goal" className="input mt-1 w-full" rows={2} placeholder="mis. Tumbuh sehat dengan layanan yang andal" />
      </label>
      <InlineError message={error} />
      <Button type="submit" loading={create.isPending}>
        Buat periode
      </Button>
    </form>
  );
}
