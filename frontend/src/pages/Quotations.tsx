import { LivePricingCheck, StoredPricingCheck } from "../components/PricingCheck";
import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, Download, FileSignature, Mail, Send, ThumbsDown, ThumbsUp } from "lucide-react";
import { api, formatDate } from "../api/client";
import { toast } from "sonner";
import {
  Badge,
  Button,
  Card,
  type Column,
  confirmDialog,
  DataTable,
  KpiCard,
  type PillTab,
  PillTabs,
  promptToast,
  TruncatedNotice,
} from "../components/ui";
import { PageHeader } from "../components/workspace";
import { TemplateManager, type TemplateFieldDraft } from "../components/TemplateManager";
import type { Lead } from "./Leads";

/** Quotation generator (PRD Fase 20 item 2) — draft dibuat dari template
 * (field_schema dinamis), lewat approval satu level (admin/management),
 * baru bisa dikirim (render PDF + simpan ke storage). Halaman ini sengaja
 * TIDAK pakai modal (belum ada primitive-nya di codebase) — form inline
 * expand, sama seperti JobOrders.tsx/Leads.tsx.
 */

/** Contoh template quotation outsourcing: field harga sudah berperan
 * (headcount/gaji/tunjangan/fee) agar cek margin langsung jalan. */
const QUOTATION_STARTER: TemplateFieldDraft[] = [
  { label: "Posisi", type: "text" },
  { label: "Jumlah tenaga kerja", type: "number", role: "headcount" },
  { label: "Gaji pokok (Rp)", type: "number", role: "base_salary" },
  { label: "Tunjangan (Rp)", type: "number", role: "allowance" },
  { label: "Management fee (%)", type: "number", role: "management_fee_pct" },
  { label: "Berlaku sampai", type: "date" },
  { label: "Catatan", type: "textarea" },
];

interface TemplateField {
  key: string;
  label: string;
  type: string;
  // Peran harga untuk cek margin (backend presales/pricing.py); null = field biasa.
  role?: string | null;
}

interface QuotationTemplateT {
  id: string;
  name: string;
  field_schema: TemplateField[];
  is_active: boolean;
}

interface Quotation {
  id: string;
  lead_id: string;
  template_id: string;
  field_values: Record<string, string | number>;
  status: string;
  rejection_note: string | null;
  sent_at: string | null;
  created_at: string;
}

const STATUS_TONE: Record<
  string,
  "neutral" | "info" | "success" | "warning" | "danger" | "accent"
> = {
  draft: "neutral",
  pending_approval: "warning",
  approved: "info",
  rejected: "danger",
  sent: "success",
  accepted_by_client: "success",
  expired: "danger",
};

const STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  pending_approval: "Menunggu Approval",
  approved: "Disetujui",
  rejected: "Ditolak",
  sent: "Terkirim",
  accepted_by_client: "Diterima Klien",
  expired: "Kedaluwarsa",
};

export default function Quotations() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [leadId, setLeadId] = useState("");
  const [templateId, setTemplateId] = useState("");
  // Isian form saat ini, untuk cek margin langsung (form sendiri tetap uncontrolled).
  const [draftValues, setDraftValues] = useState<Record<string, string>>({});
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [emailFormId, setEmailFormId] = useState<string | null>(null);

  const { data: leads } = useQuery({
    queryKey: ["leads-lookup"],
    queryFn: () => api.get<Lead[]>("/leads?limit=1000"),
  });
  const { data: templates } = useQuery({
    queryKey: ["quotation-templates"],
    queryFn: () => api.get<QuotationTemplateT[]>("/quotation-templates?active_only=true"),
  });
  const { data: quotationsPage } = useQuery({
    queryKey: ["quotations"],
    queryFn: () => api.getPaged<Quotation>("/quotations"),
  });
  const quotations = quotationsPage?.data;
  const [statusTab, setStatusTab] = useState("");
  const filteredQuotations = useMemo(
    () => (quotations ?? []).filter((q) => !statusTab || q.status === statusTab),
    [quotations, statusTab]
  );
  const statusTabs: PillTab[] = useMemo(() => {
    const all = quotations ?? [];
    return [
      { key: "", label: "Semua", count: all.length },
      ...Object.keys(STATUS_LABEL).map((s) => ({
        key: s,
        label: STATUS_LABEL[s],
        count: all.filter((q) => q.status === s).length,
      })),
    ];
  }, [quotations]);
  const pendingApprovalCount = (quotations ?? []).filter((q) => q.status === "pending_approval").length;
  const sentCount = (quotations ?? []).filter((q) => q.status === "sent").length;
  const acceptedCount = (quotations ?? []).filter((q) => q.status === "accepted_by_client").length;

  const invalidate = () => qc.invalidateQueries({ queryKey: ["quotations"] });

  const createQuotation = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post("/quotations", body),
    onSuccess: () => {
      setShowForm(false);
      setLeadId("");
      setTemplateId("");
      invalidate();
      qc.invalidateQueries({ queryKey: ["leads"] });
    },
  });
  const submitApproval = useMutation({
    mutationFn: (id: string) => api.post(`/quotations/${id}/submit-approval`, {}),
    onSuccess: invalidate,
  });
  const approve = useMutation({
    mutationFn: (id: string) => api.post(`/quotations/${id}/approve`, {}),
    onSuccess: invalidate,
  });
  const reject = useMutation({
    mutationFn: ({ id, note }: { id: string; note: string }) =>
      api.post(`/quotations/${id}/reject`, { note }),
    onSuccess: invalidate,
  });
  const send = useMutation({
    meta: { errorHandled: true },
    mutationFn: (id: string) => api.post(`/quotations/${id}/send`, {}),
    onSuccess: invalidate,
  });
  const sendEmail = useMutation({
    meta: { errorHandled: true },
    mutationFn: ({ id, to_email }: { id: string; to_email: string }) =>
      api.post(`/quotations/${id}/send-email`, { to_email }),
    onSuccess: () => {
      setEmailFormId(null);
      invalidate();
    },
  });

  const selectedTemplate = templates?.find((t) => t.id === templateId);

  function leadName(id: string) {
    return leads?.find((l) => l.id === id)?.company_name ?? "—";
  }

  function handleSendEmail(e: FormEvent<HTMLFormElement>, id: string) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    sendEmail.mutate({ id, to_email: String(form.get("to_email") ?? "") });
  }

  function handleCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!leadId || !templateId || !selectedTemplate) return;
    const form = new FormData(e.currentTarget);
    const field_values: Record<string, string> = {};
    for (const f of selectedTemplate.field_schema) {
      field_values[f.key] = String(form.get(f.key) ?? "");
    }
    createQuotation.mutate({ lead_id: leadId, template_id: templateId, field_values });
  }

  async function openDownload(id: string) {
    const { url } = await api.get<{ url: string }>(`/quotations/${id}/download-url`);
    window.open(url, "_blank");
  }

  // Detail & form inline tampil sebagai baris ekspansi TEPAT di bawah baris
  // yang diklik (dulu detail dirender di bawah seluruh tabel, di luar layar).
  function renderQuotationExpanded(q: Quotation) {
    if (emailFormId !== q.id && q.id !== selectedId) return null;
    return (
      <div className="space-y-3">
        {emailFormId === q.id && (
          <form
                                  onSubmit={(e) => handleSendEmail(e, q.id)}
                                  className="flex flex-wrap items-center gap-2"
                                >
                                  <input
                                    name="to_email"
                                    type="email"
                                    required
                                    defaultValue={leads?.find((l) => l.id === q.lead_id)?.contact_email ?? ""}
                                    placeholder="Email penerima *"
                                    className="input w-auto py-1 text-xs"
                                  />
                                  <Button type="submit" size="sm" loading={sendEmail.isPending}>
                                    Kirim
                                  </Button>
                                  {sendEmail.error && sendEmail.variables?.id === q.id && (
                                    <p className="text-xs text-red-600 dark:text-red-400">
                                      {(sendEmail.error as Error).message}
                                    </p>
                                  )}
                                </form>
        )}
        {q.id === selectedId && (
          <Card title="Detail Quotation" subtitle={leadName(q.lead_id)}>
                        <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
                          {Object.entries(q.field_values).map(([k, v]) => (
                            <div key={k}>
                              <dt className="text-xs uppercase tracking-wide" style={{ color: "var(--text-muted)" }}>
                                {k}
                              </dt>
                              <dd style={{ color: "var(--text)" }}>{String(v)}</dd>
                            </div>
                          ))}
                        </dl>
                        {q.rejection_note && (
                          <p className="mt-3 text-sm text-red-600 dark:text-red-400">
                            Catatan penolakan: {q.rejection_note}
                          </p>
                        )}
                        <div className="mt-3">
                          <StoredPricingCheck quotationId={q.id} />
                        </div>
                      </Card>
        )}
      </div>
    );
  }

  const qColumns: Column<Quotation>[] = [
    {
      key: "lead",
      header: "Lead",
      className: "font-medium",
      cell: (q) => leadName(q.lead_id),
      sortValue: (q) => leadName(q.lead_id),
    },
    {
      key: "status",
      header: "Status",
      sortValue: (q) => STATUS_LABEL[q.status] ?? q.status,
      cell: (q) => (
        <Badge tone={STATUS_TONE[q.status] ?? "neutral"}>{STATUS_LABEL[q.status] ?? q.status}</Badge>
      ),
    },
    {
      key: "created",
      header: "Dibuat",
      className: "whitespace-nowrap",
      cell: (q) => formatDate(q.created_at),
      sortValue: (q) => q.created_at,
    },
    {
      key: "aksi",
      header: "Aksi",
      // stopPropagation: klik tombol aksi tidak ikut memilih/menutup baris.
      cell: (q) => (
        <div onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
          <div className="flex flex-wrap items-center gap-1.5">
            {q.status === "draft" && (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => submitApproval.mutate(q.id)}
              >
                Ajukan Approval
              </Button>
            )}
            {q.status === "pending_approval" && (
              <>
                <Button size="sm" onClick={() => approve.mutate(q.id)}>
                  <ThumbsUp className="h-3.5 w-3.5" /> Setuju
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() =>
                    promptToast("Catatan penolakan (wajib):", (note) => {
                      if (note) reject.mutate({ id: q.id, note });
                    })
                  }
                >
                  <ThumbsDown className="h-3.5 w-3.5" /> Tolak
                </Button>
              </>
            )}
            {q.status === "approved" && (
              <Button
                size="sm"
                disabled={send.isPending}
                onClick={() =>
                  confirmDialog({
                    title: "Kirim quotation ke klien?",
                    message:
                      "Quotation akan dikirim ke email PIC klien. Email yang sudah terkirim tidak bisa ditarik kembali.",
                    confirmLabel: "Kirim",
                    tone: "primary",
                    onConfirm: () =>
                      send.mutate(q.id, {
                        onSuccess: () => toast.success("Quotation terkirim ke klien"),
                        onError: (e) => toast.error(`Gagal mengirim: ${(e as Error).message}`),
                      }),
                  })
                }
              >
                <Send className="h-3.5 w-3.5" /> Kirim
              </Button>
            )}
            {(q.status === "sent" || q.status === "accepted_by_client") && (
              <>
                <Button size="sm" variant="secondary" onClick={() => openDownload(q.id)}>
                  <Download className="h-3.5 w-3.5" /> Unduh
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setEmailFormId(emailFormId === q.id ? null : q.id)}
                >
                  <Mail className="h-3.5 w-3.5" /> Email
                </Button>
              </>
            )}
          </div>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageHeader icon={FileSignature} title="Quotation" />
        <Button onClick={() => setShowForm((v) => !v)}>
          {showForm ? "Tutup" : "+ Quotation Baru"}
        </Button>
      </div>

      {(showForm || templates?.length === 0) && (
        <TemplateManager
          endpoint="/quotation-templates"
          queryKey="quotation-templates"
          noun="quotation"
          withPricingRoles
          starter={QUOTATION_STARTER}
        />
      )}

      {showForm && (
        <Card>
          <form
            onSubmit={handleCreate}
            onChange={(e) => {
              const form = new FormData(e.currentTarget);
              setDraftValues(
                Object.fromEntries(
                  (selectedTemplate?.field_schema ?? []).map((f) => [f.key, String(form.get(f.key) ?? "")])
                )
              );
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <select
                aria-label="Lead"
                value={leadId}
                onChange={(e) => setLeadId(e.target.value)}
                className="input"
                required
              >
                <option value="">Pilih lead...</option>
                {(leads ?? []).map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.company_name}
                  </option>
                ))}
              </select>
              <select
                aria-label="Template quotation"
                value={templateId}
                onChange={(e) => {
                  setTemplateId(e.target.value);
                  setDraftValues({});
                }}
                className="input"
                required
              >
                <option value="">Pilih template...</option>
                {(templates ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
            {selectedTemplate && selectedTemplate.field_schema.length > 0 && (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {selectedTemplate.field_schema.map((f) => (
                  <input
                    key={f.key}
                    name={f.key}
                    placeholder={f.label}
                    className="input"
                    type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"}
                  />
                ))}
              </div>
            )}
            {selectedTemplate && <LivePricingCheck templateId={selectedTemplate.id} leadId={leadId} values={draftValues} />}
            {templates?.length === 0 && (
              <p className="text-xs" style={{ color: "var(--text-muted)" }}>
                Belum ada template quotation aktif. Buat dulu lewat kartu "Template quotation" di
                atas (tombol "Kelola template").
              </p>
            )}
            <Button
              type="submit"
              loading={createQuotation.isPending}
              disabled={!leadId || !templateId}
            >
              Simpan Quotation
            </Button>
          </form>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Quotation" value={(quotations ?? []).length} icon={FileSignature} iconTone="info" />
        <KpiCard
          label="Menunggu Approval"
          value={pendingApprovalCount}
          icon={Clock}
          iconTone="warning"
          badge={pendingApprovalCount > 0 ? { label: "Perlu Tindakan", tone: "warning" } : undefined}
        />
        <KpiCard label="Terkirim" value={sentCount} icon={Send} iconTone="accent" />
        <KpiCard label="Diterima Klien" value={acceptedCount} icon={CheckCircle2} iconTone="success" />
      </div>

      <PillTabs tabs={statusTabs} value={statusTab} onChange={setStatusTab} />

      <TruncatedNotice shown={quotations?.length} total={quotationsPage?.total} noun="quotation" />
      <DataTable
        label="Daftar quotation"
        rows={filteredQuotations}
        columns={qColumns}
        rowKey={(q) => q.id}
        defaultSort={{ key: "created", dir: "desc" }}
        onRowClick={(q) => setSelectedId(q.id === selectedId ? null : q.id)}
        isRowSelected={(q) => q.id === selectedId}
        renderExpanded={renderQuotationExpanded}
        emptyTitle={(quotations ?? []).length === 0 ? "Belum ada quotation." : "Tidak ada quotation untuk status ini."}
      />

    </div>
  );
}
