import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

/** Tipe & query modul KPI & Sasaran (backend `app/modules/kpi`). Angka
 * desimal dikirim backend sebagai string; ubah dengan `num()` sebelum
 * dihitung atau ditampilkan. */

export type Band = "green" | "yellow" | "red";
export type ObjectiveStatus = "draft" | "submitted" | "reviewed" | "locked" | "returned";
export type Direction = "up" | "down";
export type Aggregation = "average" | "sum" | "last";
export type ItemReviewStatus = "pending" | "approved" | "revise";
type Dec = string | number;

export interface KpiSettings {
  coordinator_user_id: string | null;
  coordinator_name: string | null;
  director_user_ids: string[];
  director_names: string[];
  checkin_deadline_day: number;
  kpi_green_min: Dec;
  kpi_yellow_min: Dec;
  dept_green_min: Dec;
  dept_yellow_min: Dec;
  max_achievement_pct: Dec;
  min_kpis: number;
  max_kpis: number;
  visibility: "all" | "own";
}

export interface KpiMe {
  user_id: string;
  full_name: string;
  is_admin: boolean;
  is_coordinator: boolean;
  is_director: boolean;
  head_department_ids: string[];
  settings: KpiSettings;
}

export interface Person {
  id: string;
  full_name: string;
}

export interface Department {
  id: string;
  name: string;
  head_user_id: string | null;
  head_name: string | null;
  sort_order: number;
  is_active: boolean;
}

export interface Period {
  id: string;
  year: number;
  name: string;
  company_goal: string | null;
  submission_deadline: string | null;
  is_closed: boolean;
}

export interface Checkin {
  month: number;
  plan_value: Dec;
  actual_value: Dec;
  ratio: Dec;
  band: Band | null;
  note: string | null;
  evidence_url: string | null;
  is_late: boolean;
  submitted_by_name: string | null;
  submitted_at: string;
  updated_at: string | null;
}

export interface KpiItem {
  id: string;
  objective_id: string;
  name: string;
  how_measured: string | null;
  unit: string;
  direction: Direction;
  aggregation: Aggregation;
  weight: Dec;
  target: Dec;
  monthly_plan: (Dec | null)[];
  plans: Dec[];
  pic_user_id: string | null;
  pic_label: string | null;
  pic_name: string | null;
  sort_order: number;
  review_status: ItemReviewStatus;
  review_note: string | null;
  checkins: Checkin[];
  ytd_ratio: Dec | null;
  ytd_band: Band | null;
  ytd_actual: Dec | null;
  ytd_plan: Dec | null;
  can_checkin: boolean;
}

export interface Activity {
  id: string;
  action: string;
  detail: string | null;
  actor_name: string | null;
  item_name: string | null;
  department_name: string | null;
  created_at: string;
}

export interface CheckRow {
  key: string;
  label: string;
  ok: boolean;
}

export interface Objective {
  id: string;
  period_id: string;
  department_id: string;
  department_name: string;
  head_user_id: string | null;
  head_name: string | null;
  title: string;
  status: ObjectiveStatus;
  return_note: string | null;
  submitted_at: string | null;
  submitted_by_name: string | null;
  reviewed_at: string | null;
  reviewed_by_name: string | null;
  locked_at: string | null;
  locked_by_name: string | null;
  total_weight: Dec;
  items: KpiItem[];
  checks: CheckRow[];
  can_edit: boolean;
  can_submit: boolean;
  can_review: boolean;
  can_lock: boolean;
  can_unlock: boolean;
  monthly_scores: (Dec | null)[];
  ytd_score: Dec | null;
  ytd_band: Band | null;
  ytd_coverage: Dec;
  activities: Activity[];
}

export interface BoardDept {
  department_id: string;
  department_name: string;
  head_user_id: string | null;
  head_name: string | null;
  objective_id: string | null;
  objective_title: string | null;
  status: ObjectiveStatus | null;
  kpi_count: number;
  total_weight: Dec;
  monthly_scores: (Dec | null)[];
  ytd_score: Dec | null;
  ytd_band: Band | null;
  ytd_coverage: Dec;
  band_counts: Record<"green" | "yellow" | "red" | "none", number>;
  missing_checkins: number;
  is_mine: boolean;
}

export interface BoardItem {
  item_id: string;
  name: string;
  department_name: string;
  pic_name: string | null;
  ratio: Dec | null;
  band: Band | null;
  month: number | null;
  note: string | null;
}

export interface Board {
  period: Period;
  company_score: Dec | null;
  company_band: Band | null;
  company_monthly: (Dec | null)[];
  band_counts: Record<"green" | "yellow" | "red" | "none", number>;
  last_month: number;
  checkin_deadline: string | null;
  departments: BoardDept[];
  red_items: BoardItem[];
  activities: Activity[];
}

export interface ReviewRow {
  item_id: string;
  name: string;
  unit: string;
  direction: Direction;
  weight: Dec;
  plan: Dec | null;
  actual: Dec | null;
  ratio: Dec | null;
  capped: Dec | null;
  band: Band | null;
  score: Dec | null;
}

export interface ReviewAction {
  id: string;
  title: string;
  pic_label: string | null;
  due_date: string | null;
  is_done: boolean;
}

export interface QuarterReview {
  review_id: string | null;
  department_id: string;
  department_name: string;
  head_name: string | null;
  objective_title: string | null;
  quarter: number;
  live_score: Dec | null;
  score: Dec | null;
  band: Band | null;
  coverage: Dec;
  previous_score: Dec | null;
  status: "draft" | "approved";
  went_well: string | null;
  obstacles: string | null;
  decisions: string | null;
  approved_by_name: string | null;
  approved_at: string | null;
  rows: ReviewRow[];
  actions: ReviewAction[];
  can_edit: boolean;
  can_approve: boolean;
}

export const kpiKeys = {
  all: ["kpi"] as const,
  me: ["kpi", "me"] as const,
  people: ["kpi", "people"] as const,
  departments: ["kpi", "departments"] as const,
  periods: ["kpi", "periods"] as const,
  board: (periodId: string) => ["kpi", "board", periodId] as const,
  objective: (id: string) => ["kpi", "objective", id] as const,
  reviews: (periodId: string, quarter: number) => ["kpi", "reviews", periodId, quarter] as const,
};

export function useKpiMe() {
  return useQuery({ queryKey: kpiKeys.me, queryFn: () => api.get<KpiMe>("/kpi/me") });
}

export function useKpiPeople(enabled = true) {
  return useQuery({
    queryKey: kpiKeys.people,
    queryFn: () => api.get<Person[]>("/kpi/people"),
    enabled,
    staleTime: 5 * 60 * 1000,
  });
}

export function useKpiDepartments() {
  return useQuery({
    queryKey: kpiKeys.departments,
    queryFn: () => api.get<Department[]>("/kpi/departments"),
  });
}

export function useKpiPeriods() {
  return useQuery({ queryKey: kpiKeys.periods, queryFn: () => api.get<Period[]>("/kpi/periods") });
}

export function useKpiBoard(periodId: string | null) {
  return useQuery({
    queryKey: kpiKeys.board(periodId ?? "-"),
    queryFn: () => api.get<Board>(`/kpi/periods/${periodId}/board`),
    enabled: !!periodId,
  });
}

export function useKpiObjective(id: string | null) {
  return useQuery({
    queryKey: kpiKeys.objective(id ?? "-"),
    queryFn: () => api.get<Objective>(`/kpi/objectives/${id}`),
    enabled: !!id,
  });
}

export function useKpiReviews(periodId: string | null, quarter: number) {
  return useQuery({
    queryKey: kpiKeys.reviews(periodId ?? "-", quarter),
    queryFn: () => api.get<QuarterReview[]>(`/kpi/periods/${periodId}/reviews?quarter=${quarter}`),
    enabled: !!periodId,
  });
}

// ------------------------------------------------------------------ format

export function num(value: Dec | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

const NUM = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });
const ONE = new Intl.NumberFormat("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function fmtNum(value: Dec | null | undefined): string {
  const n = num(value);
  return n === null ? "–" : NUM.format(n);
}

export function fmtScore(value: Dec | null | undefined): string {
  const n = num(value);
  return n === null ? "–" : ONE.format(n);
}

/** Rasio capaian (1 = 100%) → "96%". */
export function fmtRatio(value: Dec | null | undefined): string {
  const n = num(value);
  return n === null ? "–" : `${Math.round(n * 100)}%`;
}

export const MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

export const STATUS_LABEL: Record<ObjectiveStatus, string> = {
  draft: "Draf",
  submitted: "Menunggu review",
  reviewed: "Menunggu kunci direksi",
  locked: "Terkunci",
  returned: "Perlu diperbaiki",
};

export const STATUS_TONE: Record<ObjectiveStatus, "neutral" | "info" | "success" | "warning" | "danger" | "accent"> = {
  draft: "neutral",
  submitted: "info",
  reviewed: "accent",
  locked: "success",
  returned: "warning",
};

export const BAND_LABEL: Record<Band, string> = {
  green: "Sesuai target",
  yellow: "Perlu perhatian",
  red: "Di bawah target",
};

export const BAND_TONE: Record<Band, "success" | "warning" | "danger"> = {
  green: "success",
  yellow: "warning",
  red: "danger",
};

export function bandColor(band: Band | null | undefined): string {
  if (band === "green") return "var(--success)";
  if (band === "yellow") return "var(--warning)";
  if (band === "red") return "var(--danger)";
  return "var(--border)";
}

export const ACTION_LABEL: Record<string, string> = {
  created: "membuat sasaran",
  item_added: "menambah KPI",
  item_deleted: "menghapus KPI",
  submitted: "mengajukan KPI",
  reviewed: "selesai mereview",
  returned: "mengembalikan untuk diperbaiki",
  locked: "mengunci KPI",
  unlocked: "membuka kunci KPI",
  checkin: "check-in",
  checkin_updated: "mengubah check-in",
  review_approved: "menyetujui skor kuartal",
};

export const AGGREGATION_LABEL: Record<Aggregation, string> = {
  average: "Rata-rata bulanan",
  sum: "Dijumlah (kumulatif)",
  last: "Angka bulan terakhir",
};
