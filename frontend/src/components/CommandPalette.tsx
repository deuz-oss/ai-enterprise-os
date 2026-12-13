import { useEffect, useMemo, useRef, useState } from "react";
import { Dialog } from "./ui/Dialog";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../api/client";
import { shortcutLabel } from "../lib/platform";

/** Respons `POST /ai/nav-query` (backend ai/nav_query.py). */
interface NavQueryResult {
  page: string | null;
  path: string | null;
  applied: string[];
  ignored: string[];
  source: "ai" | "none";
  reason?: "empty" | "ai_off" | "ai_error" | "not_understood" | null;
}

export interface PaletteItem {
  id: string;
  label: string;
  emoji?: string;
  group?: string;
  to?: string;
  action?: () => void;
}

interface EntityHit {
  id: string;
  label: string;
  emoji: string;
  group: string;
  to: string;
}

/** C1: pencarian entitas lintas app (debounce) → hit navigasi ke section. */
function useEntitySearch(query: string, enabled: boolean): EntityHit[] {
  const [hits, setHits] = useState<EntityHit[]>([]);

  useEffect(() => {
    const q = query.trim().toLowerCase();
    if (!enabled || q.length < 2) {
      setHits([]);
      return;
    }
    let alive = true;
    const timer = window.setTimeout(async () => {
      // Karyawan, klien, dan lead dicari di server (`?q=`) -- dulu karyawan &
      // lead sama sekali tidak ikut dicari (QA dogfood 2026-11-30 ISSUE-010).
      // Role tanpa akses mendapat 403 -> diabaikan (catch -> []).
      const qp = encodeURIComponent(q);
      const [clients, candidates, jos, pages, employees, leads] = await Promise.all([
        api
          .get<{ id: string; name: string }[]>(`/clients?q=${qp}`)
          .catch(() => []),
        api
          .get<{ id: string; full_name: string }[]>("/recruitment/candidates")
          .catch(() => []),
        api
          .get<{ id: string; title: string }[]>("/recruitment/job-orders")
          .catch(() => []),
        api
          .get<{ id: string; title: string; icon: string }[]>("/pages")
          .catch(() => []),
        api
          .get<{ id: string; full_name: string; employee_no: string }[]>(`/employees?q=${qp}&limit=8`)
          .catch(() => []),
        api
          .get<{ id: string; company_name: string }[]>(`/leads?q=${qp}&limit=8`)
          .catch(() => []),
      ]);
      if (!alive) return;
      const out: EntityHit[] = [];
      for (const e of Array.isArray(employees) ? employees : []) {
        out.push({
          id: `em-${e.id}`,
          label: `${e.full_name} · ${e.employee_no}`,
          emoji: "🪪",
          group: "Karyawan",
          to: `/employees/${e.id}`,
        });
      }
      for (const c of clients) {
        if (c.name?.toLowerCase().includes(q))
          out.push({ id: `cl-${c.id}`, label: c.name, emoji: "🏢", group: "Klien", to: `/clients/${c.id}` });
      }
      for (const l of Array.isArray(leads) ? leads : []) {
        out.push({ id: `ld-${l.id}`, label: l.company_name, emoji: "🎯", group: "Lead", to: `/leads?lead=${l.id}` });
      }
      for (const c of candidates) {
        if (c.full_name?.toLowerCase().includes(q))
          out.push({
            id: `cd-${c.id}`,
            label: c.full_name,
            emoji: "🧑‍💻",
            group: "Kandidat",
            to: "/talent-pool",
          });
      }
      for (const j of jos) {
        if (j.title?.toLowerCase().includes(q))
          out.push({ id: `jo-${j.id}`, label: j.title, emoji: "📋", group: "Job Order", to: "/job-orders" });
      }
      for (const p of pages) {
        if (p.title?.toLowerCase().includes(q))
          out.push({
            id: `pg-${p.id}`,
            label: p.title,
            emoji: p.icon || "📄",
            group: "Workspace",
            to: `/pages/${p.id}`,
          });
      }
      setHits(out.slice(0, 12));
    }, 250);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [query, enabled]);

  return hits;
}

/** Command palette: Ctrl/Cmd+K, filter, entitas, panah, Enter. */
export default function CommandPalette({
  open,
  onClose,
  items,
}: {
  open: boolean;
  onClose: () => void;
  items: PaletteItem[];
}) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setActive(0);
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  const entityHits = useEntitySearch(query, open);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    const match = (i: PaletteItem) =>
      !q ||
      i.label.toLowerCase().includes(q) ||
      (i.group ?? "").toLowerCase().includes(q);
    // AI opportunity #5: kalimat (>= 2 kata) bisa diterjemahkan ke daftar
    // terfilter. LLM HANYA dipanggil saat item ini dipilih, bukan per ketikan.
    const sentence = query.trim();
    const aiItem: PaletteItem[] =
      sentence.split(/\s+/).length >= 2
        ? [
            {
              id: "ai-nav-query",
              label: `Tampilkan daftar: "${sentence}"`,
              emoji: "✨",
              group: "Cari dengan AI",
              action: () => runNavQuery(sentence),
            },
          ]
        : [];
    return [...items.filter(match), ...(q.length >= 2 ? entityHits : []), ...aiItem];
  }, [items, query, entityHits]);

  function runNavQuery(text: string) {
    const request = api.post<NavQueryResult>("/ai/nav-query", { text }).then((res) => {
      if (!res.path) throw new Error(res.reason ?? "not_understood");
      navigate(res.path);
      return res;
    });
    toast.promise(request, {
      loading: "Menerjemahkan permintaan…",
      success: (res) =>
        [
          `${res.page}: ${res.applied.length ? res.applied.join(" · ") : "tanpa filter"}`,
          res.ignored.length ? `Diabaikan: ${res.ignored.join("; ")}` : "",
        ]
          .filter(Boolean)
          .join(" — "),
      error: (err) => {
        const reason = err instanceof Error ? err.message : "";
        if (reason === "ai_off") return "Fitur AI belum aktif di server ini (AI_BASE_URL kosong).";
        if (reason === "not_understood")
          return "Permintaan belum bisa diterjemahkan ke daftar karyawan, invoice, atau job order.";
        return "Gagal menerjemahkan permintaan.";
      },
    });
    return request.then(() => undefined);
  }

  useEffect(() => {
    if (active >= results.length) setActive(0);
  }, [results, active]);

  if (!open) return null;

  function choose(item: PaletteItem) {
    onClose();
    if (item.to) navigate(item.to);
    const maybe = item.action?.() as unknown;
    if (maybe instanceof Promise) (maybe as Promise<void>).catch(() => undefined);
  }

  return (
    <Dialog title="Palet perintah" onClose={onClose} bare position="top" bodyClassName="overflow-hidden rounded-xl">
      <>
        <input
          ref={inputRef}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") {
              e.preventDefault();
              setActive((a) => Math.min(a + 1, results.length - 1));
            } else if (e.key === "ArrowUp") {
              e.preventDefault();
              setActive((a) => Math.max(a - 1, 0));
            } else if (e.key === "Enter" && results[active]) {
              choose(results[active]);
            }
          }}
          placeholder="Cari halaman, karyawan, klien, lead, kandidat, JO..."
          aria-label="Cari halaman, aplikasi, atau entitas"
          className="w-full px-4 py-3 text-sm focus:outline-none"
          style={{
            backgroundColor: "transparent",
            color: "var(--text)",
            borderBottom: "1px solid var(--border)",
          }}
        />
        <ul className="max-h-[50vh] overflow-y-auto py-1">
          {results.map((item, i) => (
            <li key={item.id}>
              <button
                onClick={() => choose(item)}
                onMouseEnter={() => setActive(i)}
                className="flex w-full cursor-pointer items-center gap-2 px-4 py-2 text-left text-sm"
                style={{
                  backgroundColor:
                    i === active ? "var(--hover)" : "transparent",
                  color: "var(--text)",
                }}
              >
                <span className="w-5">{item.emoji ?? "•"}</span>
                <span className="flex-1 truncate">{item.label}</span>
                {item.group && (
                  <span className="text-xs" style={{ color: "var(--text-muted)" }}>
                    {item.group}
                  </span>
                )}
              </button>
            </li>
          ))}
          {results.length === 0 && (
            <li className="px-4 py-6 text-center text-sm" style={{ color: "var(--text-muted)" }}>
              Tidak ada hasil.
            </li>
          )}
        </ul>
        <div
          className="flex items-center justify-between px-4 py-2 text-[11px]"
          style={{
            borderTop: "1px solid var(--border)",
            color: "var(--text-muted)",
          }}
        >
          <span>↑↓ navigasi · Enter buka · Esc tutup</span>
          <span>{shortcutLabel("K")}</span>
        </div>
      </>
    </Dialog>
  );
}
