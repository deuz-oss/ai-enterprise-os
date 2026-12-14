import { useMe } from "../api/auth";
import { useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Award, Banknote, Calendar, CreditCard, Gift, Home, IdCard, Mail, Pencil, Percent, Phone, Tag, UserRound } from "lucide-react";
import { api, downloadFile, formatDate, formatDateTime, formatRupiah, formatTime, previewFile } from "../api/client";
import { useClientSiteOptions } from "../api/lookups";
import { SalaryEditForm } from "../components/SalaryEditForm";
import { PropertiesPanel, PropertyRow, initials } from "../components/workspace";
import {
  Badge,
  type Column,
  confirmDialog,
  confirmToast,
  DataTable,
  DetailLoadState,
  Dialog,
  EmptyState,
  PeriodPicker,
  PillTabs,
  QueryState,
} from "../components/ui";
import type { EmployeeRow } from "./Employees";
import { useTabParam } from "../lib/tabParam";
import { todayLocalIso } from "../lib/localDate";

/** Halaman detail karyawan (`/employees/:id`) -- konsolidasi 11 seksi yang
 * dulu jadi satu blok scroll panjang di bawah baris terpilih di
 * `Employees.tsx` jadi tab dalam satu profil, meniru struktur MYOHRIS.
 * 3 antrean admin lintas-karyawan (Tanya Kontrak AI, Koreksi Absensi,
 * Pengajuan Cuti/Izin) SENGAJA tetap di halaman list -- itu inbox org-wide,
 * bukan konten per-karyawan. */

interface EmergencyContactRow {
  id: string;
  employee_id: string;
  name: string;
  relation: string | null;
  phone: string | null;
  is_primary: boolean;
  created_at: string;
}

interface InsuranceRow {
  id: string;
  employee_id: string;
  provider: string;
  policy_no: string;
  status: string;
  start_date: string | null;
  valid_until: string | null;
  card_object_key: string | null;
  policy_object_key: string | null;
}

interface SelfserviceAccount {
  id: string;
  email: string;
  full_name: string;
}

interface LeaveBalanceRow {
  id: string;
  year: number;
  total_days: number;
  used_days: number;
  remaining: number;
}

interface ContractRow {
  id: string;
  contract_no: string;
  start_date: string | null;
  end_date: string | null;
  sign_status: string;
  signed_at: string | null;
  file_name: string | null;
  template_id: string | null;
  previous_contract_id: string | null;
  contract_type: string | null;
}

interface ContractTemplateField {
  key: string;
  label: string;
  type: string;
  list_style?: string;
}

interface ContractTemplateT {
  id: string;
  name: string;
  field_schema: ContractTemplateField[];
  is_active: boolean;
}

interface HrDoc {
  id: string;
  document_type: string;
  title: string;
  version: number;
  file_name: string;
  file_size: number;
}

interface WarningLetterRow {
  id: string;
  letter_type: string;
  reason: string;
  issued_at: string;
  valid_until: string | null;
  is_active: boolean;
  file_name: string | null;
}

interface SalaryHoldRow {
  id: string;
  held_payslip_id: string;
  released_payslip_id: string | null;
  amount: number;
  reason: string;
  status: "held" | "released";
  held_at: string;
  released_at: string | null;
}

interface EmployeeMovementRow {
  id: string;
  movement_type: string;
  previous_grade: string | null;
  new_grade: string | null;
  previous_level: string | null;
  new_level: string | null;
  previous_division: string | null;
  new_division: string | null;
  previous_position: string | null;
  new_position: string | null;
  effective_date: string;
  notes: string | null;
}

interface VaccineRecordRow {
  id: string;
  vaccine_name: string;
  dose_number: number;
  vaccinated_at: string;
  location: string | null;
}

interface EsignConfig {
  provider: string | null;
  webhook_ready: boolean;
}

interface EsignRequestRow {
  id: string;
  contract_id: string;
  provider: string;
  provider_document_id: string;
  signer_name: string;
  signer_email: string;
  sign_url: string | null;
  status: string;
  signed_at: string | null;
  error: string | null;
  created_at: string;
}

interface EmployeePayslipRow {
  id: string;
  run_id: string;
  run_status: string;
  year: number;
  month: number;
  base_salary: number;
  gross: number;
  tax_pph21: number;
  net_pay: number;
}

// Duplikat kecil dari Employees.tsx -- pola sudah dipakai di beberapa
// halaman, bukan disentralkan (lihat komentar aslinya di sana).
const ESIGN_STATUS_BADGES: Record<string, string> = {
  terkirim: "pill p-yellow",
  dilihat: "pill p-blue",
  selesai: "pill p-green",
  ditolak: "pill p-red",
  kedaluwarsa: "pill p-gray",
  gagal: "pill p-red",
};

const DOC_TYPES = ["ktp", "npwp", "bpjs_kesehatan", "bpjs_ketenagakerjaan", "skck", "lainnya"];

const BPJS_STATUS_BADGES: Record<string, string> = {
  aktif: "pill p-green",
  nonaktif: "pill p-gray",
  menunggu: "pill p-yellow",
};

const INSURANCE_STATUS_BADGES: Record<string, string> = {
  aktif: "pill p-green",
  kedaluwarsa: "pill p-red",
  nonaktif: "pill p-gray",
};

const INSURANCE_PROVIDERS = ["prudential", "allianz", "axa", "manulife", "bri_life", "sinarmas", "other"];

const INSURANCE_PROVIDER_LABELS: Record<string, string> = {
  prudential: "Prudential",
  allianz: "Allianz",
  axa: "AXA",
  manulife: "Manulife",
  bri_life: "BRI Life",
  sinarmas: "Sinarmas",
  other: "Lainnya",
};

const TYPE_LABELS: Record<string, string> = {
  ktp: "KTP",
  npwp: "NPWP",
  bpjs_kesehatan: "BPJS Kesehatan",
  bpjs_ketenagakerjaan: "BPJS Ketenagakerjaan",
  skck: "SKCK",
  lainnya: "Lainnya",
};

const WARNING_LETTER_TYPES = ["sp1", "sp2", "sp3"];
const WARNING_LETTER_LABELS: Record<string, string> = {
  sp1: "SP 1",
  sp2: "SP 2",
  sp3: "SP 3",
};

const MOVEMENT_TYPES = ["mutasi", "promosi", "demosi", "lainnya"];

const TAB_KEYS = [
  "ringkasan",
  "kontrak",
  "dokumen",
  "payroll",
  "absensi",
  "riwayat",
  "bpjs-asuransi",
  "cuti-akun",
] as const;
type TabKey = (typeof TAB_KEYS)[number];

/** Baris properti dengan mode lihat/edit terpisah (audit UI/UX 2026-09-12:
 * field ini dulu selalu tampil sebagai form siap-ketik, terasa "selalu
 * dalam mode edit" untuk data sensitif seperti gaji & alamat KTP). Default
 * ke tampilan read-only; klik ikon pensil untuk membuka form yang sama
 * seperti sebelumnya. */
interface SalaryAuditRow {
  id: string;
  created_at: string;
  detail: { old?: number; new?: number } | null;
}

function EditableRow({
  icon,
  label,
  editing,
  onEdit,
  onCancel,
  view,
  children,
}: {
  icon: Parameters<typeof PropertyRow>[0]["icon"];
  label: string;
  editing: boolean;
  onEdit: () => void;
  onCancel: () => void;
  view: ReactNode;
  children: ReactNode;
}) {
  return (
    <PropertyRow icon={icon} label={label}>
      {editing ? (
        <div className="flex flex-1 flex-wrap items-center gap-2">
          {children}
          <button type="button" onClick={onCancel} className="btn-ghost py-1 text-xs">
            Batal
          </button>
        </div>
      ) : (
        <>
          <span className="flex-1">{view}</span>
          <button
            type="button"
            onClick={onEdit}
            className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded hover:bg-[var(--hover)]"
            style={{ color: "var(--text-muted)" }}
            title={`Ubah ${label}`}
            aria-label={`Ubah ${label}`}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </>
      )}
    </PropertyRow>
  );
}

// Nilai backend `MaritalStatus` ("tk"/"k", lihat hrd/models.py) -- juga
// dipakai `TaxProfile.marital_status` (payroll/tax.py) buat hitung PTKP,
// jadi JANGAN diubah tanpa menyesuaikan backend.
const MARITAL_LABELS: Record<string, string> = {
  tk: "Belum Kawin (TK)",
  k: "Kawin (K)",
};

// Tier 2: tab Absensi di Employee Detail -- reuse label status yang sama
// dgn halaman Absensi admin (`Attendance.tsx`), di-scope ke satu karyawan.
const ATTENDANCE_STATUS_LABELS: Record<string, string> = {
  hadir: "Hadir",
  terlambat: "Terlambat",
  izin: "Izin",
  sakit: "Sakit",
  cuti: "Cuti",
  alpa: "Alpa",
  libur: "Libur",
  dinas_luar: "Dinas Luar",
};

interface AttendanceDailyRow {
  id: string;
  date: string;
  status: string;
  clock_in: string | null;
  clock_out: string | null;
  overtime_hours: number;
  source: string;
}

interface AttendanceSummaryRow {
  id: string;
  employee_id: string;
  present_days: number;
  overtime_hours: number;
  client_approved: boolean;
}

export default function EmployeeDetail() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [tab, setTab] = useTabParam<TabKey>(TAB_KEYS, "ringkasan");
  type SummaryEditKey =
    | "email"
    | "salary"
    | "marital"
    | "bank"
    | "grade"
    | "personal"
    | "emergency"
    | "citizen_address"
    | "residential_address"
    | "bpjs_kesehatan"
    | "bpjs_ketenagakerjaan"
    | "cuti_saldo"
    | "phone"
    | "join_date"
    | "ktp_no"
    | "npwp_no"
    | null;
  const [editingField, setEditingField] = useState<SummaryEditKey>(null);

  const [tteContract, setTteContract] = useState<{ id: string; name: string } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const docTypeRef = useRef<HTMLSelectElement>(null);
  const bpjsKesehatanFileRef = useRef<HTMLInputElement>(null);
  const bpjsKetenagakerjaanFileRef = useRef<HTMLInputElement>(null);
  const [extendingContractId, setExtendingContractId] = useState<string | null>(null);
  const [attPeriod, setAttPeriod] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() + 1 };
  });
  const [showEmergencyForm, setShowEmergencyForm] = useState(false);
  const [showInsuranceForm, setShowInsuranceForm] = useState(false);
  const [showWarningLetterForm, setShowWarningLetterForm] = useState(false);
  const warningLetterFileRef = useRef<HTMLInputElement>(null);
  const [generateForContractId, setGenerateForContractId] = useState<string | null>(null);
  const [generateTemplateId, setGenerateTemplateId] = useState("");
  const [showMovementForm, setShowMovementForm] = useState(false);
  const [showVaccineForm, setShowVaccineForm] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  const { data: me } = useMe();
  const isOpsOnly = me?.role === "operations";

  const { data: employee, isLoading, error } = useQuery({
    queryKey: ["employee-detail", id],
    queryFn: () => api.get<EmployeeRow>(`/employees/${id}`),
    enabled: Boolean(id),
  });

  const { data: contracts } = useQuery({
    queryKey: ["employee-contracts", id],
    queryFn: () => api.get<ContractRow[]>(`/employees/${id}/contracts`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const attendanceRecordsQuery = useQuery({
    queryKey: ["employee-attendance-records", id, attPeriod],
    queryFn: () =>
      api.get<AttendanceDailyRow[]>(
        `/attendance/records?year=${attPeriod.year}&month=${attPeriod.month}&employee_id=${id}`
      ),
    enabled: Boolean(id) && !isOpsOnly && tab === "absensi",
  });
  const attendanceRecords = attendanceRecordsQuery.data;
  const { data: attendanceSummaries } = useQuery({
    queryKey: ["employee-attendance-summary", id, attPeriod],
    queryFn: () =>
      api.get<AttendanceSummaryRow[]>(
        `/payroll/attendance?year=${attPeriod.year}&month=${attPeriod.month}`
      ),
    enabled: Boolean(id) && !isOpsOnly && tab === "absensi",
  });
  const attendanceSummary = (attendanceSummaries ?? []).find((s) => s.employee_id === id) ?? null;
  const { data: documents } = useQuery({
    queryKey: ["employee-docs", id],
    queryFn: () => api.get<HrDoc[]>(`/employees/${id}/documents`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: indexed } = useQuery({
    queryKey: ["ai-indexed"],
    queryFn: () => api.get<{ contract_id: string }[]>("/ai/contracts/indexed"),
    enabled: !isOpsOnly,
  });
  const { data: esignConfig } = useQuery({
    queryKey: ["esign-config"],
    queryFn: () => api.get<EsignConfig>("/esign/config"),
    enabled: !isOpsOnly,
  });
  const { data: esignRequests } = useQuery({
    queryKey: ["esign-requests"],
    queryFn: () => api.get<EsignRequestRow[]>("/esign/requests"),
    enabled: Boolean(esignConfig?.provider) && !isOpsOnly,
  });
  const { data: selfserviceAccounts } = useQuery({
    queryKey: ["selfservice-accounts"],
    queryFn: () => api.get<SelfserviceAccount[]>("/employees/selfservice-accounts"),
    enabled: !isOpsOnly,
  });
  const { data: clientSites } = useClientSiteOptions({ enabled: !isOpsOnly });
  const { data: selectedBalance } = useQuery({
    queryKey: ["leave-balance", id],
    queryFn: () =>
      api.get<LeaveBalanceRow | null>(`/employees/${id}/leave-balance?year=${new Date().getFullYear()}`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: emergencyContacts } = useQuery({
    queryKey: ["employee-emergency-contacts", id],
    queryFn: () => api.get<EmergencyContactRow[]>(`/employees/${id}/emergency-contacts`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: insurances } = useQuery({
    queryKey: ["employee-insurances", id],
    queryFn: () => api.get<InsuranceRow[]>(`/employees/${id}/insurances`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: bankOptions, isError: bankOptionsError } = useQuery({
    queryKey: ["employees", "bank-options"],
    queryFn: () => api.get<{ code: string; name: string }[]>("/employees/bank-options"),
    enabled: !isOpsOnly,
    retry: false,
  });
  const { data: warningLetters } = useQuery({
    queryKey: ["employee-warning-letters", id],
    queryFn: () => api.get<WarningLetterRow[]>(`/employees/${id}/warning-letters`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: salaryHolds } = useQuery({
    queryKey: ["salary-holds", id],
    queryFn: () => api.get<SalaryHoldRow[]>(`/payroll/employees/${id}/holds`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const payslipsQuery = useQuery({
    queryKey: ["employee-payslips", id],
    queryFn: () => api.get<EmployeePayslipRow[]>(`/payroll/employees/${id}/payslips`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const payslips = payslipsQuery.data;
  const { data: contractTemplates } = useQuery({
    queryKey: ["contract-templates"],
    queryFn: () => api.get<ContractTemplateT[]>("/employees/contract-templates"),
    enabled: !isOpsOnly,
  });
  const { data: movements } = useQuery({
    queryKey: ["employee-movements", id],
    queryFn: () => api.get<EmployeeMovementRow[]>(`/employees/${id}/movements`),
    enabled: Boolean(id) && !isOpsOnly,
  });
  const { data: vaccineRecords } = useQuery({
    queryKey: ["employee-vaccine-records", id],
    queryFn: () => api.get<VaccineRecordRow[]>(`/employees/${id}/vaccine-records`),
    enabled: Boolean(id) && !isOpsOnly,
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["employees-lookup"] });
    qc.invalidateQueries({ queryKey: ["employee-detail", id] });
    qc.invalidateQueries({ queryKey: ["contracts-expiring"] });
    qc.invalidateQueries({ queryKey: ["selfservice-accounts"] });
  };

  const linkAccount = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, userId }: { empId: string; userId: string | null }) =>
      api.patch(`/employees/${empId}`, { user_id: userId }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["selfservice-accounts"] });
      invalidate();
    },
  });

  // Jejak perubahan gaji dari audit log -- hanya untuk role yang boleh
  // membaca audit (management/admin); HR tetap bisa mengubah, tidak membaca.
  const canReadAudit = Boolean(me?.allowed_areas?.includes("audit"));
  const salaryAuditQuery = useQuery({
    queryKey: ["employee-salary-audit", id],
    queryFn: () =>
      api.get<{ items: SalaryAuditRow[] }>(
        `/audit/logs?entity_type=employee&entity_id=${id}&action_prefix=employee.salary_changed`
      ),
    enabled: Boolean(id) && tab === "riwayat" && canReadAudit,
  });

  const updateEmployee = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.patch(`/employees/${empId}`, body),
    onSuccess: invalidate,
  });

  const uploadBpjsCard = useMutation({
    mutationFn: ({ empId, formData }: { empId: string; formData: FormData }) =>
      api.upload(`/employees/${empId}/bpjs-card`, formData),
    onSuccess: invalidate,
  });

  const invalidateEmergencyContacts = () =>
    qc.invalidateQueries({ queryKey: ["employee-emergency-contacts", id] });

  const createEmergencyContact = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/${empId}/emergency-contacts`, body),
    onSuccess: () => {
      setShowEmergencyForm(false);
      invalidateEmergencyContacts();
    },
  });

  const updateEmergencyContact = useMutation({
    mutationFn: ({ contactId, body }: { contactId: string; body: Record<string, unknown> }) =>
      api.patch(`/employees/emergency-contacts/${contactId}`, body),
    onSuccess: invalidateEmergencyContacts,
  });

  const deleteEmergencyContact = useMutation({
    mutationFn: (contactId: string) => api.delete(`/employees/emergency-contacts/${contactId}`),
    onSuccess: invalidateEmergencyContacts,
  });

  const invalidateInsurances = () => qc.invalidateQueries({ queryKey: ["employee-insurances", id] });

  const createInsurance = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/${empId}/insurances`, body),
    onSuccess: () => {
      setShowInsuranceForm(false);
      invalidateInsurances();
    },
  });

  const updateInsurance = useMutation({
    mutationFn: ({ insId, body }: { insId: string; body: Record<string, unknown> }) =>
      api.patch(`/employees/insurances/${insId}`, body),
    onSuccess: invalidateInsurances,
  });

  const deleteInsurance = useMutation({
    mutationFn: (insId: string) => api.delete(`/employees/insurances/${insId}`),
    onSuccess: invalidateInsurances,
  });

  const uploadInsuranceFile = useMutation({
    mutationFn: ({ insId, kind, formData }: { insId: string; kind: "card" | "policy"; formData: FormData }) =>
      api.upload(`/employees/insurances/${insId}/${kind}`, formData),
    onSuccess: invalidateInsurances,
  });

  const addContract = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/${empId}/contracts`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employee-contracts", id] }),
  });

  const extendContract = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ contractId, body }: { contractId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/contracts/${contractId}/extend`, body),
    onSuccess: () => {
      setExtendingContractId(null);
      qc.invalidateQueries({ queryKey: ["employee-contracts", id] });
    },
  });

  const signContract = useMutation({
    mutationFn: (contractId: string) => api.post(`/employees/contracts/${contractId}/sign`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["employee-contracts", id] });
      qc.invalidateQueries({ queryKey: ["contracts-expiring"] });
    },
  });

  const uploadDoc = useMutation({
    mutationFn: ({ empId, formData }: { empId: string; formData: FormData }) =>
      api.upload(`/employees/${empId}/documents`, formData),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["employee-docs", id] });
      if (fileRef.current) fileRef.current.value = "";
    },
  });

  const createWarningLetter = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, formData }: { empId: string; formData: FormData }) =>
      api.upload(`/employees/${empId}/warning-letters`, formData),
    onSuccess: () => {
      setShowWarningLetterForm(false);
      qc.invalidateQueries({ queryKey: ["employee-warning-letters", id] });
    },
  });

  const generateContractDocument = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({
      contractId,
      templateId,
      fieldValues,
    }: {
      contractId: string;
      templateId: string;
      fieldValues: Record<string, string | string[]>;
    }) =>
      api.post(`/employees/contracts/${contractId}/generate-document`, {
        template_id: templateId,
        field_values: fieldValues,
      }),
    onSuccess: () => {
      setGenerateForContractId(null);
      setGenerateTemplateId("");
      qc.invalidateQueries({ queryKey: ["employee-contracts", id] });
    },
  });

  const createMovement = useMutation({
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/${empId}/movements`, body),
    onSuccess: () => {
      setShowMovementForm(false);
      qc.invalidateQueries({ queryKey: ["employee-movements", id] });
    },
  });

  const createVaccineRecord = useMutation({
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post(`/employees/${empId}/vaccine-records`, body),
    onSuccess: () => {
      setShowVaccineForm(false);
      qc.invalidateQueries({ queryKey: ["employee-vaccine-records", id] });
    },
  });

  const setPayrollLock = useMutation({
    mutationFn: ({ empId, locked }: { empId: string; locked: boolean }) =>
      locked ? api.post(`/employees/${empId}/payroll-lock`) : api.delete(`/employees/${empId}/payroll-lock`),
    onSuccess: invalidate,
  });

  const indexContract = useMutation({
    mutationFn: (contractId: string) => api.post(`/ai/contracts/${contractId}/index`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ai-indexed"] }),
  });

  const invalidateEsign = () => {
    qc.invalidateQueries({ queryKey: ["esign-requests"] });
    qc.invalidateQueries({ queryKey: ["employee-contracts", id] });
    qc.invalidateQueries({ queryKey: ["contracts-expiring"] });
  };

  const sendEsign = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({
      contractId,
      signerName,
      signerEmail,
    }: {
      contractId: string;
      signerName: string;
      signerEmail: string;
    }) =>
      api.post(`/esign/contracts/${contractId}/send`, { signer_name: signerName, signer_email: signerEmail }),
    onSuccess: () => {
      setTteContract(null);
      invalidateEsign();
    },
  });

  const simulateEsign = useMutation({
    mutationFn: (requestId: string) => api.post(`/esign/requests/${requestId}/simulate-complete`),
    onSuccess: invalidateEsign,
  });

  const saveBalance = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ empId, body }: { empId: string; body: Record<string, unknown> }) =>
      api.post<LeaveBalanceRow>(`/employees/${empId}/leave-balance`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["leave-balance", id] }),
  });

  const previewPayslip = useMutation({
    meta: { errorHandled: true },
    mutationFn: (runId: string) => previewFile(`/payroll/runs/${runId}/employees/${id}/payslip/pdf`),
    onSuccess: setPreviewUrl,
  });
  function closePreview() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
  }
  const sendPayslipEmail = useMutation({
    meta: { errorHandled: true },
    mutationFn: (runId: string) => api.post(`/payroll/runs/${runId}/employees/${id}/send-payslip-email`),
  });

  if (isLoading || error || !employee || !id) {
    return (
      <DetailLoadState
        isLoading={isLoading}
        error={error}
        notFoundTitle="Karyawan tidak ditemukan."
        backTo="/employees"
        backLabel="Kembali ke daftar karyawan"
      />
    );
  }

  // Tier 2: kontrak yang periodenya mencakup hari ini -- ditampilkan di
  // header supaya "sedang di bawah kontrak apa" kebaca tanpa buka tab
  // Kontrak Kerja.
  const todayIso = todayLocalIso();
  const activeContract =
    (contracts ?? []).find(
      (c) => c.start_date && c.start_date <= todayIso && (!c.end_date || c.end_date >= todayIso)
    ) ?? null;

  // ---------- Tabel (DataTable) ----------
  const payslipColumns: Column<EmployeePayslipRow>[] = [
    {
      key: "period",
      header: "Periode",
      cell: (p) => `${String(p.month).padStart(2, "0")}/${p.year}`,
      sortValue: (p) => p.year * 100 + p.month,
    },
    {
      key: "net",
      header: "Take Home Pay",
      numeric: true,
      cell: (p) => formatRupiah(p.net_pay),
      sortValue: (p) => Number(p.net_pay),
    },
    {
      key: "status",
      header: "Status Run",
      sortValue: (p) => p.run_status,
      cell: (p) => (
        <span className={`badge ${p.run_status === "final" ? "pill p-green" : "pill p-yellow"}`}>{p.run_status}</span>
      ),
    },
    {
      key: "aksi",
      header: "Aksi",
      className: "whitespace-nowrap",
      cell: (p) => (
        <span className="inline-flex flex-wrap items-center gap-2">
          <button
            onClick={() => previewPayslip.mutate(p.run_id)}
            disabled={previewPayslip.isPending}
            className="text-xs font-medium hover:opacity-80"
            style={{ color: "var(--accent)" }}
          >
            Preview
          </button>
          <button
            onClick={() =>
              confirmDialog({
                title: "Kirim slip gaji via email?",
                message:
                  "Slip gaji periode ini akan dikirim ke email karyawan. Email yang sudah terkirim tidak bisa ditarik kembali.",
                confirmLabel: "Kirim Email",
                tone: "primary",
                onConfirm: () => sendPayslipEmail.mutate(p.run_id),
              })
            }
            disabled={sendPayslipEmail.isPending}
            className="text-xs font-medium hover:opacity-80"
            style={{ color: "var(--accent)" }}
          >
            Kirim Email
          </button>
        </span>
      ),
    },
  ];
  const attendanceRecordColumns: Column<AttendanceDailyRow>[] = [
    {
      key: "date",
      header: "Tanggal",
      className: "whitespace-nowrap text-xs",
      cell: (r) => formatDate(r.date),
      sortValue: (r) => r.date,
    },
    {
      key: "status",
      header: "Status",
      sortValue: (r) => r.status,
      cell: (r) => <span className="pill p-gray">{ATTENDANCE_STATUS_LABELS[r.status] ?? r.status}</span>,
    },
    {
      key: "clock",
      header: "Clock-in/out",
      className: "whitespace-nowrap text-xs",
      cell: (r) => `${r.clock_in ? formatTime(r.clock_in) : "—"} / ${r.clock_out ? formatTime(r.clock_out) : "—"}`,
    },
    { key: "overtime", header: "Lembur", numeric: true, cell: (r) => r.overtime_hours, sortValue: (r) => r.overtime_hours },
    { key: "source", header: "Sumber", className: "text-xs", cell: (r) => r.source, sortValue: (r) => r.source },
  ];

  return (
    <div className="space-y-4">
      <Link
        to="/employees"
        className="inline-flex items-center gap-1.5 text-xs font-medium"
        style={{ color: "var(--text-muted)" }}
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Kembali ke Karyawan
      </Link>

      <div className="flex items-center gap-4">
        <span
          className="flex h-14 w-14 items-center justify-center rounded-full text-lg font-bold text-[var(--accent-contrast)]"
          style={{ backgroundColor: "var(--accent)" }}
        >
          {initials(employee.full_name)}
        </span>
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold leading-tight" style={{ color: "var(--text)" }}>
            {employee.full_name}
          </h1>
          <p className="text-xs font-mono" style={{ color: "var(--text-muted)" }}>
            {employee.employee_no}
          </p>
          {employee.placement_client_name && (
            <p className="text-xs" style={{ color: "var(--text-muted)" }}>
              <Link
                to={`/clients/${employee.placement_client_id}`}
                className="hover:underline"
                style={{ color: "var(--accent)" }}
              >
                {employee.placement_client_name}
              </Link>
              {employee.placement_job_title ? ` — ${employee.placement_job_title}` : ""}
            </p>
          )}
          <div className="flex flex-wrap gap-1.5">
            <Badge tone={employee.status === "aktif" ? "success" : "neutral"}>{employee.status}</Badge>
            {employee.payroll_locked && <Badge tone="warning">Payroll Terkunci</Badge>}
            {(employee.grade || employee.level) && (
              <Badge tone="neutral">{[employee.grade, employee.level].filter(Boolean).join(" / ")}</Badge>
            )}
          </div>
          <p className="text-xs" style={{ color: "var(--text-muted)" }}>
            {[
              employee.position,
              employee.division,
              employee.join_date && `Masuk ${employee.join_date}`,
              activeContract &&
                `Kontrak aktif: ${activeContract.start_date ?? "?"} s/d ${activeContract.end_date ?? "-"}`,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      </div>

      {isOpsOnly ? (
        <div className="card">
          <PropertiesPanel className="max-w-2xl">
            <PropertyRow icon={Phone} label="Telepon">{employee.phone ?? "—"}</PropertyRow>
            <PropertyRow icon={Calendar} label="Tanggal Masuk">{employee.join_date ?? "—"}</PropertyRow>
            <PropertyRow icon={Banknote} label="Gaji Pokok">
              <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                {formatRupiah(employee.base_salary)}/bulan
              </span>
            </PropertyRow>
          </PropertiesPanel>
        </div>
      ) : (
        <>
          <PillTabs
            tabs={[
              { key: "ringkasan", label: "Ringkasan" },
              { key: "kontrak", label: "Kontrak Kerja", count: contracts?.length ?? 0 },
              { key: "dokumen", label: "Dokumen HR", count: documents?.length ?? 0 },
              { key: "payroll", label: "Payroll", count: payslips?.length ?? 0 },
              { key: "absensi", label: "Absensi" },
              { key: "riwayat", label: "Riwayat" },
              { key: "bpjs-asuransi", label: "BPJS & Asuransi" },
              { key: "cuti-akun", label: "Cuti & Akun" },
            ]}
            value={tab}
            onChange={(k) => setTab(k as TabKey)}
          />

          {tab === "ringkasan" && (
            <>
            <div className="card">
              <PropertiesPanel className="max-w-2xl">
                <PropertyRow icon={IdCard} label="No. Induk">
                  <span className="font-mono text-xs">{employee.employee_no}</span>
                </PropertyRow>
                <PropertyRow icon={Gift} label="Kode Referral">
                  <span className="font-mono text-xs">{employee.referral_code ?? "—"}</span>
                </PropertyRow>
                <EditableRow
                  icon={Phone}
                  label="Telepon"
                  editing={editingField === "phone"}
                  onEdit={() => setEditingField("phone")}
                  onCancel={() => setEditingField(null)}
                  view={employee.phone ?? "—"}
                >
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const value = String(new FormData(e.currentTarget).get("phone") ?? "").trim();
                      updateEmployee.mutate(
                        { empId: id, body: { phone: value || null } },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="phone"
                      aria-label="Telepon"
                      defaultValue={employee.phone ?? ""}
                      type="tel"
                      inputMode="tel"
                      className="input w-auto py-1 text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={IdCard}
                  label="No. KTP"
                  editing={editingField === "ktp_no"}
                  onEdit={() => setEditingField("ktp_no")}
                  onCancel={() => setEditingField(null)}
                  view={<span className="font-mono text-xs">{employee.ktp_no ?? "—"}</span>}
                >
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const value = String(new FormData(e.currentTarget).get("ktp_no") ?? "").trim();
                      updateEmployee.mutate(
                        { empId: id, body: { ktp_no: value || null } },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="ktp_no"
                      aria-label="No. KTP"
                      defaultValue={employee.ktp_no ?? ""}
                      inputMode="numeric"
                      placeholder="16 digit"
                      className="input w-auto py-1 font-mono text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={IdCard}
                  label="No. NPWP"
                  editing={editingField === "npwp_no"}
                  onEdit={() => setEditingField("npwp_no")}
                  onCancel={() => setEditingField(null)}
                  view={<span className="font-mono text-xs">{employee.npwp_no ?? "—"}</span>}
                >
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const value = String(new FormData(e.currentTarget).get("npwp_no") ?? "").trim();
                      updateEmployee.mutate(
                        { empId: id, body: { npwp_no: value || null } },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="npwp_no"
                      aria-label="No. NPWP"
                      defaultValue={employee.npwp_no ?? ""}
                      inputMode="numeric"
                      placeholder="15/16 digit"
                      className="input w-auto py-1 font-mono text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={Mail}
                  label="Email"
                  editing={editingField === "email"}
                  onEdit={() => setEditingField("email")}
                  onCancel={() => setEditingField(null)}
                  view={employee.email ?? "—"}
                >
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      updateEmployee.mutate(
                        { empId: id, body: { email: form.get("email") || null } },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="email"
                      type="email"
                      defaultValue={employee.email ?? ""}
                      className="input w-auto py-1 text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={Calendar}
                  label="Tanggal Masuk"
                  editing={editingField === "join_date"}
                  onEdit={() => setEditingField("join_date")}
                  onCancel={() => setEditingField(null)}
                  view={employee.join_date ? formatDate(employee.join_date) : "—"}
                >
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const value = String(new FormData(e.currentTarget).get("join_date") ?? "").trim();
                      updateEmployee.mutate(
                        { empId: id, body: { join_date: value || null } },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="join_date"
                      aria-label="Tanggal masuk"
                      defaultValue={employee.join_date ?? ""}
                      type="date"
                      className="input w-auto py-1 text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <PropertyRow icon={Tag} label="Status">
                  <span className={`badge ${employee.status === "aktif" ? "pill p-green" : "pill p-gray"}`}>
                    {employee.status}
                  </span>
                  {employee.payroll_locked && <span className="badge pill p-yellow ml-2">Payroll Terkunci</span>}
                  <button
                    type="button"
                    onClick={() => setPayrollLock.mutate({ empId: id, locked: !employee.payroll_locked })}
                    disabled={setPayrollLock.isPending}
                    className="btn-secondary ml-2 py-0.5 text-xs"
                  >
                    {employee.payroll_locked ? "Buka Kunci Payroll" : "Kunci Payroll"}
                  </button>
                </PropertyRow>
                <EditableRow
                  icon={Banknote}
                  label="Gaji Pokok"
                  editing={editingField === "salary"}
                  onEdit={() => setEditingField("salary")}
                  onCancel={() => setEditingField(null)}
                  view={
                    <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                      {formatRupiah(employee.base_salary)}/bulan
                    </span>
                  }
                >
                  <SalaryEditForm
                    employeeId={id}
                    current={employee.base_salary}
                    pending={updateEmployee.isPending}
                    onUnchanged={() => setEditingField(null)}
                    onSave={(next) =>
                      updateEmployee.mutate(
                        { empId: id, body: { base_salary: next } },
                        {
                          onSuccess: () => {
                            setEditingField(null);
                            qc.invalidateQueries({ queryKey: ["employee-salary-audit", id] });
                            toast.success(`Gaji pokok diperbarui menjadi ${formatRupiah(next)}`);
                          },
                          onError: (e) => toast.error(`Gagal menyimpan gaji: ${(e as Error).message}`),
                        }
                      )
                    }
                  />
                </EditableRow>
                <EditableRow
                  icon={UserRound}
                  label="Status Perkawinan"
                  editing={editingField === "marital"}
                  onEdit={() => setEditingField("marital")}
                  onCancel={() => setEditingField(null)}
                  view={
                    employee.marital_status
                      ? `${MARITAL_LABELS[employee.marital_status] ?? employee.marital_status} · ${employee.dependents} tanggungan`
                      : "—"
                  }
                >
                  <form
                    className="flex flex-wrap items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      updateEmployee.mutate(
                        {
                          empId: id,
                          body: {
                            marital_status: form.get("marital_status") || null,
                            dependents: Number(form.get("dependents") || 0),
                          },
                        },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <select
                      autoFocus
                      name="marital_status"
                      defaultValue={employee.marital_status ?? ""}
                      className="input w-auto py-1 text-xs"
                    >
                      <option value="">— pilih —</option>
                      <option value="tk">Belum Kawin (TK)</option>
                      <option value="k">Kawin (K)</option>
                    </select>
                    <input
                      name="dependents"
                      type="number"
                      min="0"
                      max="3"
                      defaultValue={employee.dependents}
                      placeholder="Tanggungan"
                      className="input w-24 py-1 text-xs"
                      aria-label="Jumlah tanggungan"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <PropertyRow icon={Percent} label="PTKP">
                  <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                    {employee.ptkp_label ?? "— (isi status kawin & tanggungan dulu)"}
                  </span>
                </PropertyRow>
                <EditableRow
                  icon={CreditCard}
                  label="Rekening Bank"
                  editing={editingField === "bank"}
                  onEdit={() => setEditingField("bank")}
                  onCancel={() => setEditingField(null)}
                  view={
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span>
                        {employee.bank_name || employee.bank_account
                          ? [employee.bank_name, employee.bank_account].filter(Boolean).join(" · ")
                          : "—"}
                      </span>
                      {employee.bank_account_verified_at ? (
                        employee.bank_account_verified ? (
                          <span className="badge pill p-green text-[10px]">
                            ✓ Terverifikasi
                            {employee.bank_account_verified_name
                              ? ` (nama di bank: ${employee.bank_account_verified_name})`
                              : ""}
                          </span>
                        ) : (
                          <span className="badge pill p-red text-[10px]">
                            ⚠ Rekening tidak ditemukan/tidak aktif
                          </span>
                        )
                      ) : employee.bank_code ? (
                        <span className="badge pill p-gray text-[10px]">belum diverifikasi</span>
                      ) : null}
                    </span>
                  }
                >
                  <form
                    className="flex flex-wrap items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      const code = (form.get("bank_code") as string) || "";
                      const picked = (bankOptions ?? []).find((b) => b.code === code);
                      updateEmployee.mutate(
                        {
                          empId: id,
                          body: {
                            bank_code: code || null,
                            bank_name: picked ? picked.name : employee.bank_name,
                            bank_account: form.get("bank_account") || null,
                          },
                        },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <select
                      autoFocus
                      name="bank_code"
                      defaultValue={employee.bank_code ?? ""}
                      className="input w-auto py-1 text-xs"
                      aria-label="Pilih bank"
                      disabled={bankOptionsError || !bankOptions?.length}
                    >
                      <option value="">
                        {bankOptionsError ? "gagal memuat daftar bank" : "— pilih bank —"}
                      </option>
                      {(bankOptions ?? []).map((b) => (
                        <option key={b.code} value={b.code}>
                          {b.name}
                        </option>
                      ))}
                    </select>
                    <input
                      name="bank_account"
                      defaultValue={employee.bank_account ?? ""}
                      placeholder="No. Rekening"
                      className="input w-auto py-1 text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={Award}
                  label="Jabatan / Divisi / Grade"
                  editing={editingField === "grade"}
                  onEdit={() => setEditingField("grade")}
                  onCancel={() => setEditingField(null)}
                  view={
                    [employee.position, employee.division, [employee.grade, employee.level].filter(Boolean).join("/")]
                      .filter(Boolean)
                      .join(" · ") || "—"
                  }
                >
                  <form
                    className="grid flex-1 grid-cols-2 gap-2 sm:grid-cols-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      updateEmployee.mutate(
                        {
                          empId: id,
                          body: {
                            position: form.get("position") || null,
                            division: form.get("division") || null,
                            grade: form.get("grade") || null,
                            level: form.get("level") || null,
                          },
                        },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input autoFocus name="position" defaultValue={employee.position ?? ""} placeholder="Jabatan" className="input py-1 text-xs" />
                    <input name="division" defaultValue={employee.division ?? ""} placeholder="Divisi" className="input py-1 text-xs" />
                    <input name="grade" defaultValue={employee.grade ?? ""} placeholder="Grade" className="input py-1 text-xs" />
                    <input name="level" defaultValue={employee.level ?? ""} placeholder="Level" className="input py-1 text-xs" />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs sm:col-span-4">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                <EditableRow
                  icon={UserRound}
                  label="Data Pribadi"
                  editing={editingField === "personal"}
                  onEdit={() => setEditingField("personal")}
                  onCancel={() => setEditingField(null)}
                  view={
                    [
                      employee.birthdate &&
                        `${employee.birthdate}${employee.birthplace ? `, ${employee.birthplace}` : ""}`,
                      employee.gender,
                      employee.religion,
                      employee.blood_type && `Gol. darah ${employee.blood_type}`,
                      employee.kk_no && `No. KK ${employee.kk_no}`,
                      employee.education,
                      employee.current_position && `Jabatan sblm direkrut: ${employee.current_position}`,
                    ]
                      .filter(Boolean)
                      .join(" · ") || "—"
                  }
                >
                  <form
                    className="grid flex-1 grid-cols-2 gap-2 sm:grid-cols-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      updateEmployee.mutate(
                        {
                          empId: id,
                          body: {
                            birthdate: form.get("birthdate") || null,
                            birthplace: form.get("birthplace") || null,
                            gender: form.get("gender") || null,
                            religion: form.get("religion") || null,
                            blood_type: form.get("blood_type") || null,
                            kk_no: form.get("kk_no") || null,
                            education: form.get("education") || null,
                            current_position: form.get("current_position") || null,
                          },
                        },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input
                      autoFocus
                      name="birthdate"
                      type="date"
                      defaultValue={employee.birthdate ?? ""}
                      className="input py-1 text-xs"
                      aria-label="Tanggal lahir"
                    />
                    <input
                      name="birthplace"
                      defaultValue={employee.birthplace ?? ""}
                      placeholder="Tempat lahir"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="gender"
                      defaultValue={employee.gender ?? ""}
                      placeholder="Jenis kelamin"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="religion"
                      defaultValue={employee.religion ?? ""}
                      placeholder="Agama"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="blood_type"
                      defaultValue={employee.blood_type ?? ""}
                      placeholder="Gol. darah"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="kk_no"
                      defaultValue={employee.kk_no ?? ""}
                      placeholder="No. Kartu Keluarga"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="education"
                      defaultValue={employee.education ?? ""}
                      placeholder="Pendidikan"
                      className="input py-1 text-xs"
                    />
                    <input
                      name="current_position"
                      defaultValue={employee.current_position ?? ""}
                      placeholder="Jabatan sblm direkrut"
                      className="input py-1 text-xs"
                    />
                    <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs sm:col-span-4">
                      Simpan
                    </button>
                  </form>
                </EditableRow>
                {(
                  [
                    { key: "citizen_address", label: "Alamat KTP", value: employee.citizen_address },
                    { key: "residential_address", label: "Alamat Domisili", value: employee.residential_address },
                  ] as const
                ).map((addr) => (
                  <EditableRow
                    key={addr.key}
                    icon={Home}
                    label={addr.label}
                    editing={editingField === addr.key}
                    onEdit={() => setEditingField(addr.key)}
                    onCancel={() => setEditingField(null)}
                    view={
                      [addr.value?.detail, addr.value?.district, addr.value?.city, addr.value?.province, addr.value?.postal_code]
                        .filter(Boolean)
                        .join(", ") || "—"
                    }
                  >
                    <form
                      className="grid flex-1 grid-cols-2 gap-2 sm:grid-cols-5"
                      onSubmit={(e) => {
                        e.preventDefault();
                        const form = new FormData(e.currentTarget);
                        updateEmployee.mutate(
                          {
                            empId: id,
                            body: {
                              [addr.key]: {
                                province: form.get("province") || undefined,
                                city: form.get("city") || undefined,
                                district: form.get("district") || undefined,
                                postal_code: form.get("postal_code") || undefined,
                                detail: form.get("detail") || undefined,
                              },
                            },
                          },
                          { onSuccess: () => setEditingField(null) }
                        );
                      }}
                    >
                      <input autoFocus name="province" defaultValue={addr.value?.province ?? ""} placeholder="Provinsi" className="input py-1 text-xs" />
                      <input name="city" defaultValue={addr.value?.city ?? ""} placeholder="Kota/Kab." className="input py-1 text-xs" />
                      <input name="district" defaultValue={addr.value?.district ?? ""} placeholder="Kecamatan" className="input py-1 text-xs" />
                      <input name="postal_code" defaultValue={addr.value?.postal_code ?? ""} placeholder="Kode Pos" className="input py-1 text-xs" />
                      <input name="detail" defaultValue={addr.value?.detail ?? ""} placeholder="Detail" className="input py-1 text-xs" />
                      <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs sm:col-span-5">
                        Simpan
                      </button>
                    </form>
                  </EditableRow>
                ))}
              </PropertiesPanel>
            </div>

            <div className="card">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>Kontak Darurat</h2>
                <button className="btn-secondary text-xs" onClick={() => setShowEmergencyForm(!showEmergencyForm)}>
                  {showEmergencyForm ? "Tutup" : "+ Tambah Kontak"}
                </button>
              </div>
              {showEmergencyForm && (
                <form
                  className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = new FormData(e.currentTarget);
                    createEmergencyContact.mutate({
                      empId: id,
                      body: {
                        name: form.get("name"),
                        relation: form.get("relation") || null,
                        phone: form.get("phone") || null,
                        is_primary: (emergencyContacts ?? []).length === 0,
                      },
                    });
                  }}
                >
                  <input name="name" required placeholder="Nama" className="input" />
                  <input name="relation" placeholder="Hubungan (mis. Suami/Ibu)" className="input" />
                  <input name="phone" placeholder="Telepon" className="input" />
                  <button disabled={createEmergencyContact.isPending} className="btn sm:col-span-4">Simpan Kontak</button>
                  {createEmergencyContact.error && (
                    <p className="text-sm text-red-600 dark:text-red-400 sm:col-span-4">
                      {(createEmergencyContact.error as Error).message}
                    </p>
                  )}
                </form>
              )}
              <ul className="mt-3 space-y-2">
                {(emergencyContacts ?? []).map((c) => (
                  <li
                    key={c.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg p-3 text-sm"
                    style={{ backgroundColor: "var(--hover)" }}
                  >
                    <div>
                      <p className="font-medium" style={{ color: "var(--text)" }}>
                        {c.name}
                        {c.is_primary && <span className="badge pill p-green ml-2">Utama</span>}
                      </p>
                      <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                        {[c.relation, c.phone].filter(Boolean).join(" · ") || "—"}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {!c.is_primary && (
                        <button
                          type="button"
                          onClick={() => updateEmergencyContact.mutate({ contactId: c.id, body: { is_primary: true } })}
                          className="text-xs font-medium hover:opacity-80"
                          style={{ color: "var(--accent)" }}
                        >
                          Jadikan Utama
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          confirmToast(`Hapus kontak darurat "${c.name}"?`, () =>
                            deleteEmergencyContact.mutate(c.id)
                          )
                        }
                        className="text-xs font-medium text-red-600 hover:opacity-80 dark:text-red-400"
                      >
                        Hapus
                      </button>
                    </div>
                  </li>
                ))}
                {emergencyContacts?.length === 0 && (
                  // <li>, bukan <p>: anak <ul> wajib <li> (axe "list").
                  <li className="text-sm" style={{ color: "var(--text-muted)" }}>
                    Belum ada kontak darurat.
                  </li>
                )}
              </ul>
            </div>
            </>
          )}

          {tab === "kontrak" && (
            <div className="card">
              <h2 className="font-semibold" style={{ color: "var(--text)" }}>Kontrak Kerja</h2>
              <form
                className="mt-3 flex flex-wrap gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = new FormData(e.currentTarget);
                  addContract.mutate({
                    empId: id,
                    body: {
                      start_date: form.get("start_date") || null,
                      end_date: form.get("end_date") || null,
                      contract_type: form.get("contract_type") || null,
                      notes: null,
                    },
                  });
                }}
              >
                <input name="start_date" type="date" className="input w-auto" aria-label="Mulai kontrak" />
                <input name="end_date" type="date" className="input w-auto" aria-label="Akhir kontrak" />
                <select name="contract_type" className="input w-auto" defaultValue="" aria-label="Jenis kontrak">
                  <option value="">Jenis kontrak (opsional)</option>
                  <option value="pkwt">PKWT</option>
                  <option value="pkwtt">PKWTT</option>
                </select>
                <button className="btn-secondary">Tambah Kontrak</button>
              </form>
              {addContract.error && (
                <p className="mt-2 text-sm text-red-600 dark:text-red-400">
                  {(addContract.error as Error).message}
                </p>
              )}
              <ul className="mt-3 space-y-2">
                {(contracts ?? []).map((c) => {
                  const req = (esignRequests ?? []).find((r) => r.contract_id === c.id);
                  const active = req && ["terkirim", "dilihat"].includes(req.status);
                  const selectedContractTemplate = contractTemplates?.find((t) => t.id === generateTemplateId);
                  const parentContract = c.previous_contract_id
                    ? (contracts ?? []).find((p) => p.id === c.previous_contract_id)
                    : null;
                  const isExtended = (contracts ?? []).some((other) => other.previous_contract_id === c.id);
                  return (
                    <li key={c.id} className="rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="font-medium" style={{ color: "var(--text)" }}>
                            {c.contract_no}
                            {c.contract_type && (
                              <span className="badge pill p-blue ml-2 text-[10px] font-normal uppercase">
                                {c.contract_type}
                              </span>
                            )}
                            {parentContract && (
                              <span className="badge pill p-gray ml-2 text-[10px] font-normal">
                                Perpanjangan dari {parentContract.contract_no}
                              </span>
                            )}
                          </p>
                          <p className="text-xs" style={{ color: "var(--th-color)" }}>
                            {c.start_date ?? "?"} s/d {c.end_date ?? "-"}
                            {c.file_name ? ` · ${c.file_name}` : ""}
                          </p>
                          {req && (
                            <div className="mt-1 flex items-center gap-2">
                              <span className={`badge border-0 ${ESIGN_STATUS_BADGES[req.status] ?? ""}`}>
                                TTE: {req.status}
                              </span>
                              {active && req.sign_url && (
                                <a
                                  href={req.sign_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-xs font-medium hover:opacity-80"
                                  style={{ color: "var(--accent)" }}
                                >
                                  Halaman tanda tangan
                                </a>
                              )}
                            </div>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          {c.file_name && (
                            <button
                              onClick={() => indexContract.mutate(c.id)}
                              disabled={indexContract.isPending}
                              className="btn-secondary text-xs"
                            >
                              {indexContract.isPending ? "Mengindeks..." : "Index AI"}
                            </button>
                          )}
                          {esignConfig?.provider && active && esignConfig.provider === "sandbox" && req && (
                            <button
                              onClick={() => simulateEsign.mutate(req.id)}
                              disabled={simulateEsign.isPending}
                              className="btn text-xs"
                            >
                              Simulasi Selesai
                            </button>
                          )}
                          {esignConfig?.provider && c.sign_status === "menunggu_ttd" && !active ? (
                            <button
                              onClick={() => setTteContract({ id: c.id, name: employee.full_name })}
                              className="btn-secondary text-xs"
                            >
                              Kirim TTE
                            </button>
                          ) : c.sign_status === "menunggu_ttd" ? (
                            <button onClick={() => signContract.mutate(c.id)} className="btn-secondary text-xs">
                              Tandai TTD
                            </button>
                          ) : (
                            <span className="badge pill p-green">ditandatangani</span>
                          )}
                          {!isExtended && (
                            <button
                              type="button"
                              onClick={() => setExtendingContractId(extendingContractId === c.id ? null : c.id)}
                              className="btn-secondary text-xs"
                            >
                              {extendingContractId === c.id ? "Batal" : "Perpanjang"}
                            </button>
                          )}
                        </div>
                      </div>

                      {extendingContractId === c.id && (
                        <form
                          className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border p-3"
                          style={{ borderColor: "var(--border)" }}
                          onSubmit={(e) => {
                            e.preventDefault();
                            const form = new FormData(e.currentTarget);
                            extendContract.mutate({
                              contractId: c.id,
                              body: {
                                start_date: form.get("start_date") || null,
                                end_date: form.get("end_date") || null,
                                notes: null,
                              },
                            });
                          }}
                        >
                          <input
                            autoFocus
                            name="start_date"
                            type="date"
                            required
                            className="input w-auto py-1 text-xs"
                            aria-label="Mulai kontrak perpanjangan"
                          />
                          <input
                            name="end_date"
                            type="date"
                            className="input w-auto py-1 text-xs"
                            aria-label="Akhir kontrak perpanjangan"
                          />
                          <button disabled={extendContract.isPending} className="btn py-1 text-xs">
                            Simpan Perpanjangan
                          </button>
                          {extendContract.error && (
                            <p className="w-full text-xs text-red-600 dark:text-red-400">
                              {(extendContract.error as Error).message}
                            </p>
                          )}
                        </form>
                      )}

                      {!c.template_id && (
                        <div className="mt-2">
                          <button
                            type="button"
                            className="text-xs font-medium hover:opacity-80"
                            style={{ color: "var(--accent)" }}
                            onClick={() => {
                              setGenerateForContractId(generateForContractId === c.id ? null : c.id);
                              setGenerateTemplateId("");
                            }}
                          >
                            {generateForContractId === c.id ? "Tutup" : "Generate dari Template"}
                          </button>
                          {generateForContractId === c.id && (
                            <div className="mt-2 space-y-2 rounded-lg border p-3" style={{ borderColor: "var(--border)" }}>
                              <select
                                value={generateTemplateId}
                                onChange={(e) => setGenerateTemplateId(e.target.value)}
                                className="input w-auto py-1 text-xs"
                              >
                                <option value="">-- Pilih template --</option>
                                {(contractTemplates ?? []).map((t) => (
                                  <option key={t.id} value={t.id}>{t.name}</option>
                                ))}
                              </select>
                              {contractTemplates?.length === 0 && (
                                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                                  Belum ada template kontrak aktif. Buat template dulu lewat API
                                  /employees/contract-templates.
                                </p>
                              )}
                              {selectedContractTemplate && (
                                <form
                                  className="grid grid-cols-1 gap-2 sm:grid-cols-2"
                                  onSubmit={(e) => {
                                    e.preventDefault();
                                    const form = new FormData(e.currentTarget);
                                    const fieldValues: Record<string, string | string[]> = {};
                                    for (const f of selectedContractTemplate.field_schema) {
                                      if (f.type === "list") {
                                        fieldValues[f.key] = String(form.get(f.key) ?? "")
                                          .split(",")
                                          .map((v) => v.trim())
                                          .filter(Boolean);
                                      } else {
                                        fieldValues[f.key] = String(form.get(f.key) ?? "");
                                      }
                                    }
                                    generateContractDocument.mutate({
                                      contractId: c.id,
                                      templateId: selectedContractTemplate.id,
                                      fieldValues,
                                    });
                                  }}
                                >
                                  {selectedContractTemplate.field_schema.map((f) => (
                                    <input
                                      key={f.key}
                                      name={f.key}
                                      placeholder={f.type === "list" ? `${f.label} (pisah koma)` : f.label}
                                      className="input py-1 text-xs"
                                      type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"}
                                    />
                                  ))}
                                  <button
                                    type="submit"
                                    disabled={generateContractDocument.isPending}
                                    className="btn py-1 text-xs sm:col-span-2"
                                  >
                                    {generateContractDocument.isPending ? "Membuat..." : "Generate Dokumen"}
                                  </button>
                                  {generateContractDocument.error && (
                                    <p className="text-xs text-red-600 dark:text-red-400 sm:col-span-2">
                                      {(generateContractDocument.error as Error).message}
                                    </p>
                                  )}
                                </form>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </li>
                  );
                })}
                {contracts?.length === 0 && (
                  <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada kontrak.</li>
                )}
              </ul>
              {tteContract && (
                <form
                  className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-[1fr_1fr_auto]"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = new FormData(e.currentTarget);
                    sendEsign.mutate({
                      contractId: tteContract.id,
                      signerName: String(form.get("signer_name") || ""),
                      signerEmail: String(form.get("signer_email") || ""),
                    });
                  }}
                >
                  <input name="signer_name" required defaultValue={tteContract.name} placeholder="Nama penandatangan" className="input" />
                  <input name="signer_email" type="email" required placeholder="Email penandatangan" className="input" />
                  <div className="flex gap-2">
                    <button className="btn" disabled={sendEsign.isPending}>
                      {sendEsign.isPending ? "Mengirim..." : "Kirim"}
                    </button>
                    <button type="button" className="btn-secondary" onClick={() => setTteContract(null)}>
                      Batal
                    </button>
                  </div>
                  {sendEsign.error && (
                    <p className="text-sm text-red-600 dark:text-red-400 sm:col-span-3">{(sendEsign.error as Error).message}</p>
                  )}
                </form>
              )}
            </div>
          )}

          {tab === "dokumen" && (
            <div className="card">
              <h2 className="font-semibold" style={{ color: "var(--text)" }}>Dokumen HR</h2>
              <form
                className="mt-3 flex flex-wrap gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!fileRef.current?.files?.[0]) return;
                  const fd = new FormData();
                  fd.append("file", fileRef.current.files[0]);
                  fd.append("document_type", docTypeRef.current?.value ?? "lainnya");
                  uploadDoc.mutate({ empId: id, formData: fd });
                }}
              >
                <select ref={docTypeRef} className="input w-auto" aria-label="Jenis dokumen">
                  {DOC_TYPES.map((t) => (
                    <option key={t} value={t}>{TYPE_LABELS[t]}</option>
                  ))}
                </select>
                <input ref={fileRef} type="file" required className="input w-auto" aria-label="Unggah dokumen HR" />
                <button className="btn-secondary">Upload</button>
              </form>
              <ul className="mt-3 space-y-2">
                {(documents ?? []).map((d) => (
                  <li key={d.id} className="flex items-center justify-between rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                    <div>
                      <p className="font-medium" style={{ color: "var(--text)" }}>
                        {TYPE_LABELS[d.document_type]} — v{d.version}
                      </p>
                      <p className="text-xs" style={{ color: "var(--th-color)" }}>
                        {d.file_name} · {(d.file_size / 1024).toFixed(0)} KB
                      </p>
                    </div>
                    <a
                      href="#"
                      onClick={async (e) => {
                        e.preventDefault();
                        const { url } = await api.get<{ url: string }>(`/employees/documents/${d.id}/download-url`);
                        window.open(url, "_blank");
                      }}
                      className="text-sm font-medium hover:opacity-80"
                      style={{ color: "var(--accent)" }}
                    >
                      Unduh
                    </a>
                  </li>
                ))}
                {documents?.length === 0 && (
                  <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada dokumen.</li>
                )}
              </ul>

              <div className="mt-6 border-t pt-4" style={{ borderColor: "var(--border)" }}>
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Surat Peringatan</h2>
                  <button className="btn-secondary text-xs" onClick={() => setShowWarningLetterForm(!showWarningLetterForm)}>
                    {showWarningLetterForm ? "Tutup" : "+ Tambah SP"}
                  </button>
                </div>
                {showWarningLetterForm && (
                  <form
                    className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      const file = warningLetterFileRef.current?.files?.[0];
                      if (file) form.set("file", file);
                      createWarningLetter.mutate({ empId: id, formData: form });
                    }}
                  >
                    <select name="letter_type" defaultValue="sp1" className="input">
                      {WARNING_LETTER_TYPES.map((t) => (
                        <option key={t} value={t}>{WARNING_LETTER_LABELS[t]}</option>
                      ))}
                    </select>
                    <input name="issued_at" type="date" placeholder="Tanggal terbit" className="input" />
                    <input name="reason" required placeholder="Alasan" className="input sm:col-span-2" />
                    <input ref={warningLetterFileRef} type="file" className="input sm:col-span-3" />
                    <button disabled={createWarningLetter.isPending} className="btn">Simpan</button>
                    {createWarningLetter.error && (
                      <p className="text-sm text-red-600 dark:text-red-400 sm:col-span-4">{(createWarningLetter.error as Error).message}</p>
                    )}
                  </form>
                )}
                <ul className="mt-3 space-y-2">
                  {(warningLetters ?? []).map((w) => (
                    <li key={w.id} className="flex items-center justify-between rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <div>
                        <p className="font-medium" style={{ color: "var(--text)" }}>
                          {WARNING_LETTER_LABELS[w.letter_type] ?? w.letter_type} — {w.reason}
                        </p>
                        <p className="text-xs" style={{ color: "var(--th-color)" }}>
                          Terbit {w.issued_at} · berlaku s/d {w.valid_until ?? "-"}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className={`badge ${w.is_active ? "pill p-yellow" : "pill p-gray"}`}>
                          {w.is_active ? "berlaku" : "kedaluwarsa"}
                        </span>
                        {w.file_name && (
                          <button
                            onClick={async () => {
                              const { url } = await api.get<{ url: string }>(`/employees/warning-letters/${w.id}/download-url`);
                              window.open(url, "_blank");
                            }}
                            className="text-xs font-medium hover:opacity-80"
                            style={{ color: "var(--accent)" }}
                          >
                            Unduh
                          </button>
                        )}
                      </div>
                    </li>
                  ))}
                  {warningLetters?.length === 0 && (
                    <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada SP.</li>
                  )}
                </ul>
              </div>
            </div>
          )}

          {tab === "payroll" && (
            <div className="space-y-4">
              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>Riwayat Slip Gaji</h2>
                <div className="mt-3">
                  <DataTable
                    plain
                    label="Riwayat slip gaji"
                    rows={payslips}
                    columns={payslipColumns}
                    rowKey={(p) => p.id}
                    query={payslipsQuery}
                    defaultSort={{ key: "period", dir: "desc" }}
                    emptyTitle="Belum ada slip gaji."
                  />
                </div>
                {(sendPayslipEmail.error || previewPayslip.error) && (
                  <p className="mt-2 text-sm text-red-600 dark:text-red-400">
                    {((sendPayslipEmail.error ?? previewPayslip.error) as Error).message}
                  </p>
                )}
                {sendPayslipEmail.isSuccess && (
                  <p className="mt-2 text-sm" style={{ color: "var(--text-muted)" }}>Email slip gaji terkirim.</p>
                )}
              </div>

              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>Gaji Tertahan</h2>
                <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                  Riwayat gaji yang ditahan/dicairkan lewat grid Saltab di halaman Payroll.
                </p>
                <ul className="mt-3 space-y-2">
                  {(salaryHolds ?? []).map((h) => (
                    <li key={h.id} className="flex items-center justify-between rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <div>
                        <p className="font-medium" style={{ color: "var(--text)" }}>
                          {formatRupiah(h.amount)} — {h.reason}
                        </p>
                        <p className="text-xs" style={{ color: "var(--th-color)" }}>
                          Ditahan {formatDate(h.held_at)}
                          {h.released_at && ` · Dicairkan ${formatDate(h.released_at)}`}
                        </p>
                      </div>
                      <span className={`pill ${h.status === "held" ? "p-yellow" : "p-green"}`}>
                        {h.status === "held" ? "ditahan" : "dicairkan"}
                      </span>
                    </li>
                  ))}
                  {salaryHolds?.length === 0 && (
                    <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada riwayat gaji tertahan.</li>
                  )}
                </ul>
              </div>

              {previewUrl && (
                <Dialog title="Preview Slip Gaji" onClose={closePreview} size="lg" bodyClassName="p-0">
                  <iframe src={previewUrl} title="Preview Slip Gaji" className="block h-[75vh] w-full" />
                </Dialog>
              )}
            </div>
          )}

          {tab === "absensi" && (
            <div className="space-y-4">
              <div className="card">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Rekap Bulanan</h2>
                  <div className="flex items-center gap-2">
                    <PeriodPicker value={attPeriod} onChange={setAttPeriod} label="rekap absensi" />
                  </div>
                </div>
                {attendanceSummary ? (
                  <div className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-3">
                    <div>
                      <p className="text-xs" style={{ color: "var(--text-muted)" }}>Hari Hadir</p>
                      <p className="font-medium" style={{ color: "var(--text)" }}>{attendanceSummary.present_days}</p>
                    </div>
                    <div>
                      <p className="text-xs" style={{ color: "var(--text-muted)" }}>Jam Lembur</p>
                      <p className="font-medium" style={{ color: "var(--text)" }}>{attendanceSummary.overtime_hours} jam</p>
                    </div>
                    <div>
                      <p className="text-xs" style={{ color: "var(--text-muted)" }}>Status Validasi</p>
                      <p className="font-medium" style={{ color: "var(--text)" }}>
                        {attendanceSummary.client_approved ? "Tervalidasi" : "Menunggu"}
                      </p>
                    </div>
                  </div>
                ) : (
                  <p className="mt-3 text-sm" style={{ color: "var(--text-muted)" }}>
                    Belum ada rekap untuk periode ini.
                  </p>
                )}
              </div>

              <DataTable
                label="Record absensi harian"
                rows={attendanceRecords}
                columns={attendanceRecordColumns}
                rowKey={(r) => r.id}
                query={attendanceRecordsQuery}
                defaultSort={{ key: "date", dir: "desc" }}
                emptyTitle="Belum ada record absensi untuk periode ini."
              />
            </div>
          )}

          {tab === "riwayat" && (
            <div className="space-y-4">
              {canReadAudit && (
                <div className="card">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>
                    Perubahan Gaji Pokok
                  </h2>
                  <QueryState
                    query={salaryAuditQuery}
                    isEmpty={(salaryAuditQuery.data?.items.length ?? 0) === 0}
                    empty={<EmptyState title="Belum ada perubahan gaji pokok tercatat." compact />}
                    compact
                  >
                    <ul className="mt-2 divide-y" style={{ borderColor: "var(--border)" }}>
                      {(salaryAuditQuery.data?.items ?? []).map((log) => (
                        <li key={log.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
                          <span className="num" style={{ color: "var(--text)" }}>
                            {formatRupiah(log.detail?.old ?? null)} → {formatRupiah(log.detail?.new ?? null)}
                          </span>
                          <span style={{ color: "var(--text-muted)" }}>{formatDateTime(log.created_at)}</span>
                        </li>
                      ))}
                    </ul>
                  </QueryState>
                </div>
              )}
              <div className="card">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Riwayat Mutasi</h2>
                  <button className="btn-secondary text-xs" onClick={() => setShowMovementForm(!showMovementForm)}>
                    {showMovementForm ? "Tutup" : "+ Tambah Mutasi"}
                  </button>
                </div>
                {showMovementForm && (
                  <form
                    className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      createMovement.mutate({
                        empId: id,
                        body: {
                          movement_type: form.get("movement_type"),
                          previous_grade: form.get("previous_grade") || null,
                          new_grade: form.get("new_grade") || null,
                          previous_level: form.get("previous_level") || null,
                          new_level: form.get("new_level") || null,
                          previous_division: form.get("previous_division") || null,
                          new_division: form.get("new_division") || null,
                          previous_position: form.get("previous_position") || null,
                          new_position: form.get("new_position") || null,
                          effective_date: form.get("effective_date"),
                          notes: form.get("notes") || null,
                        },
                      });
                    }}
                  >
                    <select name="movement_type" defaultValue="mutasi" className="input">
                      {MOVEMENT_TYPES.map((t) => (
                        <option key={t} value={t}>{t}</option>
                      ))}
                    </select>
                    <input name="effective_date" type="date" required className="input" />
                    <input name="notes" placeholder="Catatan" className="input" />
                    <input name="previous_grade" placeholder="Grade lama" className="input" />
                    <input name="new_grade" placeholder="Grade baru" className="input" />
                    <input name="previous_level" placeholder="Level lama" className="input" />
                    <input name="new_level" placeholder="Level baru" className="input" />
                    <input name="previous_division" placeholder="Divisi lama" className="input" />
                    <input name="new_division" placeholder="Divisi baru" className="input" />
                    <input name="previous_position" placeholder="Posisi lama" className="input" />
                    <input name="new_position" placeholder="Posisi baru" className="input" />
                    <button disabled={createMovement.isPending} className="btn sm:col-span-3">Simpan</button>
                  </form>
                )}
                <ul className="mt-3 space-y-2">
                  {(movements ?? []).map((m) => (
                    <li key={m.id} className="rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <p className="font-medium capitalize" style={{ color: "var(--text)" }}>
                        {m.movement_type} · {m.effective_date}
                      </p>
                      <p className="text-xs" style={{ color: "var(--th-color)" }}>
                        {[
                          m.previous_grade || m.new_grade ? `Grade: ${m.previous_grade ?? "-"} → ${m.new_grade ?? "-"}` : null,
                          m.previous_level || m.new_level ? `Level: ${m.previous_level ?? "-"} → ${m.new_level ?? "-"}` : null,
                          m.previous_division || m.new_division ? `Divisi: ${m.previous_division ?? "-"} → ${m.new_division ?? "-"}` : null,
                          m.previous_position || m.new_position ? `Posisi: ${m.previous_position ?? "-"} → ${m.new_position ?? "-"}` : null,
                        ].filter(Boolean).join(" · ") || m.notes || "-"}
                      </p>
                    </li>
                  ))}
                  {movements?.length === 0 && (
                    <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada riwayat mutasi.</li>
                  )}
                </ul>
              </div>

              <div className="card">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Vaksinasi</h2>
                  <button className="btn-secondary text-xs" onClick={() => setShowVaccineForm(!showVaccineForm)}>
                    {showVaccineForm ? "Tutup" : "+ Tambah Vaksinasi"}
                  </button>
                </div>
                {showVaccineForm && (
                  <form
                    className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      createVaccineRecord.mutate({
                        empId: id,
                        body: {
                          vaccine_name: form.get("vaccine_name"),
                          dose_number: Number(form.get("dose_number")) || 1,
                          vaccinated_at: form.get("vaccinated_at"),
                          location: form.get("location") || null,
                        },
                      });
                    }}
                  >
                    <input name="vaccine_name" required placeholder="Nama vaksin" className="input" />
                    <input name="dose_number" type="number" min={1} defaultValue={1} placeholder="Dosis ke-" className="input" />
                    <input name="vaccinated_at" type="date" required className="input" />
                    <input name="location" placeholder="Lokasi" className="input" />
                    <button disabled={createVaccineRecord.isPending} className="btn sm:col-span-4">Simpan</button>
                  </form>
                )}
                <ul className="mt-3 space-y-2">
                  {(vaccineRecords ?? []).map((v) => (
                    <li key={v.id} className="rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <p className="font-medium" style={{ color: "var(--text)" }}>
                        {v.vaccine_name} · dosis {v.dose_number}
                      </p>
                      <p className="text-xs" style={{ color: "var(--th-color)" }}>
                        {v.vaccinated_at} {v.location ? `· ${v.location}` : ""}
                      </p>
                    </li>
                  ))}
                  {vaccineRecords?.length === 0 && (
                    <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada catatan vaksinasi.</li>
                  )}
                </ul>
              </div>
            </div>
          )}

          {tab === "bpjs-asuransi" && (
            <div className="space-y-4">
              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>BPJS</h2>
                <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  {(
                    [
                      {
                        type: "kesehatan",
                        label: "BPJS Kesehatan",
                        no: employee.bpjs_kesehatan_no,
                        statusVal: employee.bpjs_kesehatan_status,
                        validUntil: employee.bpjs_kesehatan_valid_until,
                        cardKey: employee.bpjs_kesehatan_card_key,
                        fileRef: bpjsKesehatanFileRef,
                      },
                      {
                        type: "ketenagakerjaan",
                        label: "BPJS Ketenagakerjaan",
                        no: employee.bpjs_ketenagakerjaan_no,
                        statusVal: employee.bpjs_ketenagakerjaan_status,
                        validUntil: employee.bpjs_ketenagakerjaan_valid_until,
                        cardKey: employee.bpjs_ketenagakerjaan_card_key,
                        fileRef: bpjsKetenagakerjaanFileRef,
                      },
                    ] as const
                  ).map((b) => {
                    const editKey = `bpjs_${b.type}` as "bpjs_kesehatan" | "bpjs_ketenagakerjaan";
                    const isEditingBpjs = editingField === editKey;
                    return (
                    <div key={b.type} className="rounded-lg border p-3" style={{ borderColor: "var(--border)" }}>
                      <div className="flex items-center justify-between">
                        <p className="text-sm font-medium" style={{ color: "var(--text)" }}>{b.label}</p>
                        <div className="flex items-center gap-2">
                          {b.statusVal && (
                            <span className={`badge ${BPJS_STATUS_BADGES[b.statusVal] ?? "pill p-gray"}`}>{b.statusVal}</span>
                          )}
                          {!isEditingBpjs && (
                            <button
                              type="button"
                              onClick={() => setEditingField(editKey)}
                              className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded hover:bg-[var(--hover)]"
                              style={{ color: "var(--text-muted)" }}
                              title={`Ubah ${b.label}`}
                              aria-label={`Ubah ${b.label}`}
                            >
                              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                            </button>
                          )}
                        </div>
                      </div>
                      {isEditingBpjs ? (
                        <form
                          className="mt-2 flex flex-wrap items-center gap-2"
                          onSubmit={(e) => {
                            e.preventDefault();
                            const form = new FormData(e.currentTarget);
                            updateEmployee.mutate(
                              {
                                empId: id,
                                body: {
                                  [`bpjs_${b.type}_no`]: form.get("no") || null,
                                  [`bpjs_${b.type}_status`]: form.get("status") || null,
                                  [`bpjs_${b.type}_valid_until`]: form.get("valid_until") || null,
                                },
                              },
                              { onSuccess: () => setEditingField(null) }
                            );
                          }}
                        >
                          <input autoFocus name="no" defaultValue={b.no ?? ""} placeholder="Nomor BPJS" className="input w-auto py-1 text-xs" />
                          <select name="status" defaultValue={b.statusVal ?? ""} className="input w-auto py-1 text-xs">
                            <option value="">—</option>
                            <option value="aktif">aktif</option>
                            <option value="nonaktif">nonaktif</option>
                            <option value="menunggu">menunggu</option>
                          </select>
                          <input name="valid_until" type="date" defaultValue={b.validUntil ?? ""} className="input w-auto py-1 text-xs" title="Berlaku hingga" />
                          <button disabled={updateEmployee.isPending} className="btn-secondary py-1 text-xs">Simpan</button>
                          <button type="button" onClick={() => setEditingField(null)} className="btn-ghost py-1 text-xs">Batal</button>
                        </form>
                      ) : (
                        <p className="mt-1 font-mono text-xs" style={{ color: "var(--text-muted)" }}>
                          {b.no ?? "Nomor belum diisi"}
                          {b.validUntil ? ` · berlaku s/d ${b.validUntil}` : ""}
                        </p>
                      )}
                      <form
                        className="mt-2 flex flex-wrap items-center gap-2"
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (!b.fileRef.current?.files?.[0]) return;
                          const fd = new FormData();
                          fd.append("file", b.fileRef.current.files[0]);
                          fd.append("bpjs_type", b.type);
                          uploadBpjsCard.mutate({ empId: id, formData: fd });
                          b.fileRef.current.value = "";
                        }}
                      >
                        <input ref={b.fileRef} type="file" required className="input w-auto py-1 text-xs" aria-label={`Unggah kartu ${b.label}`} />
                        <button disabled={uploadBpjsCard.isPending} className="btn-secondary py-1 text-xs">Upload Kartu</button>
                        {b.cardKey && (
                          <button
                            type="button"
                            onClick={async () => {
                              const { url } = await api.get<{ url: string }>(`/employees/${id}/bpjs-card/${b.type}/download-url`);
                              window.open(url, "_blank");
                            }}
                            className="text-xs font-medium hover:opacity-80"
                            style={{ color: "var(--accent)" }}
                          >
                            Lihat Kartu
                          </button>
                        )}
                      </form>
                    </div>
                    );
                  })}
                </div>
              </div>

              <div className="card">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Asuransi</h2>
                  <button className="btn-secondary text-xs" onClick={() => setShowInsuranceForm(!showInsuranceForm)}>
                    {showInsuranceForm ? "Tutup" : "+ Tambah Polis"}
                  </button>
                </div>
                {showInsuranceForm && (
                  <form
                    className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-4"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      createInsurance.mutate({
                        empId: id,
                        body: {
                          provider: form.get("provider"),
                          policy_no: form.get("policy_no"),
                          start_date: form.get("start_date") || null,
                          valid_until: form.get("valid_until") || null,
                        },
                      });
                    }}
                  >
                    <select name="provider" defaultValue="prudential" className="input" aria-label="Penyedia asuransi">
                      {INSURANCE_PROVIDERS.map((p) => (
                        <option key={p} value={p}>{INSURANCE_PROVIDER_LABELS[p]}</option>
                      ))}
                    </select>
                    <input name="policy_no" required placeholder="No. Polis" className="input" />
                    <input name="start_date" type="date" placeholder="Mulai" className="input" aria-label="Mulai polis" />
                    <input name="valid_until" type="date" placeholder="Berlaku hingga" className="input" aria-label="Berlaku hingga" />
                    <button disabled={createInsurance.isPending} className="btn sm:col-span-4">Simpan Polis</button>
                    {createInsurance.error && (
                      <p className="text-sm text-red-600 dark:text-red-400 sm:col-span-4">{(createInsurance.error as Error).message}</p>
                    )}
                  </form>
                )}
                <ul className="mt-3 space-y-2">
                  {(insurances ?? []).map((ins) => (
                    <li key={ins.id} className="rounded-lg p-3 text-sm" style={{ backgroundColor: "var(--hover)" }}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="font-medium" style={{ color: "var(--text)" }}>
                            {INSURANCE_PROVIDER_LABELS[ins.provider] ?? ins.provider} · {ins.policy_no}
                          </p>
                          <p className="text-xs" style={{ color: "var(--th-color)" }}>
                            {ins.start_date ?? "?"} s/d {ins.valid_until ?? "-"}
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            value={ins.status}
                            disabled={updateInsurance.isPending}
                            onChange={(e) => updateInsurance.mutate({ insId: ins.id, body: { status: e.target.value } })}
                            className={`badge cursor-pointer border-0 ${INSURANCE_STATUS_BADGES[ins.status] ?? "pill p-gray"}`}
                          >
                            <option value="aktif">aktif</option>
                            <option value="kedaluwarsa">kedaluwarsa</option>
                            <option value="nonaktif">nonaktif</option>
                          </select>
                          <button
                            onClick={() =>
                              confirmToast("Hapus polis ini?", () => deleteInsurance.mutate(ins.id), {
                                confirmLabel: "Hapus",
                              })
                            }
                            className="text-xs font-medium text-rose-600 dark:text-rose-400 hover:text-rose-800"
                          >
                            Hapus
                          </button>
                        </div>
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs">
                        <label className="cursor-pointer font-medium hover:opacity-80" style={{ color: "var(--accent)" }}>
                          {ins.card_object_key ? "Ganti Kartu" : "Upload Kartu"}
                          <input
                            type="file"
                            className="hidden"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (!file) return;
                              const fd = new FormData();
                              fd.append("file", file);
                              uploadInsuranceFile.mutate({ insId: ins.id, kind: "card", formData: fd });
                              e.target.value = "";
                            }}
                          />
                        </label>
                        {ins.card_object_key && (
                          <button
                            onClick={async () => {
                              const { url } = await api.get<{ url: string }>(`/employees/insurances/${ins.id}/card/download-url`);
                              window.open(url, "_blank");
                            }}
                            className="hover:opacity-80"
                            style={{ color: "var(--text-muted)" }}
                          >
                            Lihat Kartu
                          </button>
                        )}
                        <label className="cursor-pointer font-medium hover:opacity-80" style={{ color: "var(--accent)" }}>
                          {ins.policy_object_key ? "Ganti Polis" : "Upload Polis"}
                          <input
                            type="file"
                            className="hidden"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (!file) return;
                              const fd = new FormData();
                              fd.append("file", file);
                              uploadInsuranceFile.mutate({ insId: ins.id, kind: "policy", formData: fd });
                              e.target.value = "";
                            }}
                          />
                        </label>
                        {ins.policy_object_key && (
                          <button
                            onClick={async () => {
                              const { url } = await api.get<{ url: string }>(`/employees/insurances/${ins.id}/policy/download-url`);
                              window.open(url, "_blank");
                            }}
                            className="hover:opacity-80"
                            style={{ color: "var(--text-muted)" }}
                          >
                            Lihat Polis
                          </button>
                        )}
                      </div>
                    </li>
                  ))}
                  {insurances?.length === 0 && (
                    <li className="text-sm" style={{ color: "var(--text-muted)" }}>Belum ada polis asuransi.</li>
                  )}
                </ul>
              </div>
            </div>
          )}

          {tab === "cuti-akun" && (
            <div className="space-y-4">
              <div className="card">
                <div className="flex items-center justify-between">
                  <h2 className="font-semibold" style={{ color: "var(--text)" }}>Jatah Cuti Tahunan</h2>
                  {editingField !== "cuti_saldo" && (
                    <button
                      type="button"
                      onClick={() => setEditingField("cuti_saldo")}
                      className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded hover:bg-[var(--hover)]"
                      style={{ color: "var(--text-muted)" }}
                      title="Ubah jatah cuti"
                      aria-label="Ubah jatah cuti"
                    >
                      <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  )}
                </div>
                {editingField === "cuti_saldo" ? (
                  <form
                    className="mt-3 flex flex-wrap items-center gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const form = new FormData(e.currentTarget);
                      saveBalance.mutate(
                        {
                          empId: id,
                          body: { year: Number(form.get("year")), total_days: Number(form.get("total_days")) },
                        },
                        { onSuccess: () => setEditingField(null) }
                      );
                    }}
                  >
                    <input autoFocus name="year" type="number" required defaultValue={new Date().getFullYear()} className="input w-24" />
                    <input
                      key={`${id}-${selectedBalance?.total_days ?? "x"}`}
                      name="total_days"
                      type="number"
                      min={0}
                      required
                      placeholder="Total hari"
                      defaultValue={selectedBalance?.total_days ?? ""}
                      className="input w-32"
                    />
                    <button disabled={saveBalance.isPending} className="btn-secondary">Simpan Jatah</button>
                    <button type="button" onClick={() => setEditingField(null)} className="btn-ghost">Batal</button>
                  </form>
                ) : selectedBalance ? (
                  <p className="mt-2 text-xs" style={{ color: "var(--text-muted)" }}>
                    Terpakai {selectedBalance.used_days} hari · sisa{" "}
                    <span className="font-semibold">{selectedBalance.remaining}</span> dari{" "}
                    {selectedBalance.total_days} hari ({selectedBalance.year})
                  </p>
                ) : (
                  <p className="mt-2 text-xs" style={{ color: "var(--text-muted)" }}>
                    Belum ada jatah cuti diatur untuk tahun ini.
                  </p>
                )}
                {saveBalance.error && (
                  <p className="mt-2 text-sm text-red-600 dark:text-red-400">{(saveBalance.error as Error).message}</p>
                )}
              </div>

              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>Akun Portal Karyawan</h2>
                <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }}>
                  Tautkan akun login (role karyawan) agar karyawan bisa memakai Portal Saya: profil, slip gaji, cuti, dan dokumen.
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {employee.user_id ? (
                    <>
                      <span className="badge pill p-green">Akun portal aktif</span>
                      <button
                        onClick={() => linkAccount.mutate({ empId: employee.id, userId: null })}
                        disabled={linkAccount.isPending}
                        className="btn-secondary text-xs"
                      >
                        Lepas Tautan
                      </button>
                    </>
                  ) : (selfserviceAccounts ?? []).length > 0 ? (
                    <form
                      className="flex flex-wrap gap-2"
                      onSubmit={(e) => {
                        e.preventDefault();
                        // Reset hanya saat berhasil: dulu isian dihapus walau ditolak server.
                        const formEl = e.currentTarget;
                        const form = new FormData(formEl);
                        const userId = String(form.get("user_id") || "");
                        if (userId) {
                          linkAccount.mutate({ empId: employee.id, userId }, { onSuccess: () => formEl.reset() });
                        }
                      }}
                    >
                      <select name="user_id" required className="input w-auto">
                        {(selfserviceAccounts ?? []).map((a) => (
                          <option key={a.id} value={a.id}>{a.email} · {a.full_name}</option>
                        ))}
                      </select>
                      <button disabled={linkAccount.isPending} className="btn-secondary">Aktifkan Portal</button>
                    </form>
                  ) : (
                    <p className="text-sm" style={{ color: "var(--text-muted)" }}>
                      Belum ada akun karyawan tersedia — buat lewat menu Pengguna dengan role &ldquo;karyawan&rdquo;.
                    </p>
                  )}
                </div>
                {linkAccount.error && (
                  <p className="mt-2 text-sm text-red-600 dark:text-red-400">{(linkAccount.error as Error).message}</p>
                )}
              </div>

              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>
                  Lokasi Kerja (Geofencing Absensi)
                </h2>
                <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }}>
                  Kosong = absen bebas di mana saja. Terisi = wajib clock-in/out dalam radius
                  lokasi itu (dikelola di halaman Clients, kartu &ldquo;Lokasi Kantor&rdquo;).
                </p>
                <select
                  key={`site-${employee.site_id ?? "none"}`}
                  defaultValue={employee.site_id ?? ""}
                  className="input mt-3 w-auto"
                  aria-label="Lokasi kerja (geofencing absensi)"
                  onChange={(e) =>
                    updateEmployee.mutate({
                      empId: employee.id,
                      body: { site_id: e.target.value || null },
                    })
                  }
                >
                  <option value="">Bebas (tanpa lokasi)</option>
                  {(clientSites ?? []).map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.client_name} — {s.name} (radius {s.radius_meters}m)
                    </option>
                  ))}
                </select>
                {updateEmployee.error && (
                  <p className="mt-2 text-sm text-red-600 dark:text-red-400">
                    {(updateEmployee.error as Error).message}
                  </p>
                )}
              </div>

              <div className="card">
                <h2 className="font-semibold" style={{ color: "var(--text)" }}>Shift Kerja</h2>
                <p className="mt-1 text-xs" style={{ color: "var(--text-muted)" }}>
                  Shift tetap default, ditampilkan di halaman Absensi Portal Saya. Kosong = shift
                  belum diatur (bukan jadwal rotasi per-hari).
                </p>
                <form
                  className="mt-3 flex flex-wrap items-end gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = new FormData(e.currentTarget);
                    updateEmployee.mutate({
                      empId: employee.id,
                      body: {
                        shift_start_time: form.get("shift_start_time") || null,
                        shift_end_time: form.get("shift_end_time") || null,
                      },
                    });
                  }}
                >
                  <div className="flex flex-col gap-1">
                    <label htmlFor="shift_start_time" className="text-xs" style={{ color: "var(--text-muted)" }}>Mulai</label>
                    <input
                      id="shift_start_time"
                      name="shift_start_time"
                      type="time"
                      defaultValue={employee.shift_start_time ?? ""}
                      className="input w-auto"
                    />
                  </div>
                  <div className="flex flex-col gap-1">
                    <label htmlFor="shift_end_time" className="text-xs" style={{ color: "var(--text-muted)" }}>Selesai</label>
                    <input
                      id="shift_end_time"
                      name="shift_end_time"
                      type="time"
                      defaultValue={employee.shift_end_time ?? ""}
                      className="input w-auto"
                    />
                  </div>
                  <button type="submit" disabled={updateEmployee.isPending} className="btn-secondary">
                    Simpan Shift
                  </button>
                </form>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
