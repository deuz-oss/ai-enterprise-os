import { useMe } from "../api/auth";
import { Suspense, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Toaster } from "sonner";
import {
  Ban,
  BarChart3,
  Bell,
  Briefcase,
  Building2,
  Calculator,
  Calendar,
  ChevronDown,
  ChevronsUpDown,
  ClipboardList,
  CreditCard,
  Dna,
  FileCheck2,
  FileSignature,
  FileText,
  Gift,
  IdCard,
  LayoutDashboard,
  Lightbulb,
  type LucideIcon,
  Magnet,
  Menu,
  MessageCircle,
  MessagesSquare,
  Moon,
  PartyPopper,
  Plus,
  Receipt,
  Search,
  Shield,
  Sparkles,
  Sun,
  Target,
  UserCircle,
  UserCog,
  UserX,
  Wallet,
  X,
  Zap,
} from "lucide-react";
import { api, clearToken, formatRupiah, getToken } from "../api/client";
import CommandPalette, { type PaletteItem } from "./CommandPalette";
import { ChatRealtimeProvider } from "./chat/ChatRealtimeProvider";
import { ConfirmDialogHost } from "./ui/ConfirmDialog";
import { PageFallback } from "./ui/PageFallback";
import { ForbiddenPage } from "./ui/states";
import { canOpenPath, guardedAreaOf } from "../lib/navAccess";
import { notificationLink } from "../lib/notificationLink";
import { shortcutLabel } from "../lib/platform";
import { ErrorBoundary } from "./ErrorBoundary";

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
  roles?: string[];
  bundle?: Category;
}

// 5 kategori sidebar Opsi G (Fase 28), menggantikan branding "Cloud"
// (Talent/Workforce/Revenue/Govern) — murni pengelompokan TAMPILAN, tidak
// terkait sama sekali dengan app_key teknis di backend (`core/apps.py`,
// sudah tidak dipakai untuk penegakan akses sejak guard subscription
// menggantikan lisensi per-SKU). Semua fitur terbuka penuh untuk tenant
// berlangganan aktif -- kategori ini murni navigasi, bukan gating.
type Category = "crm" | "recruitment" | "workforce" | "finance_accounting" | "administration";

const CATEGORY_META: Record<Category, { label: string; accent: string }> = {
  crm: { label: "CRM", accent: "var(--cat-crm)" },
  recruitment: { label: "Recruitment", accent: "var(--cat-recruitment)" },
  workforce: { label: "Workforce", accent: "var(--cat-workforce)" },
  finance_accounting: { label: "Finance & Accounting", accent: "var(--cat-finance)" },
  administration: { label: "Administration", accent: "var(--cat-administration)" },
};

const CATEGORY_ORDER: Category[] = [
  "crm",
  "recruitment",
  "workforce",
  "finance_accounting",
  "administration",
];

// Menu area ber-guard (Clients, Payroll, Finance, ...) disaring dari
// `allowed_areas` kiriman backend (`lib/navAccess.ts`) -- tidak ada lagi daftar
// role per item yang harus disinkronkan manual. `roles` di bawah hanya untuk
// dua menu khusus yang bukan area ber-guard: Portal Saya & Tenant Management.
// Keamanan sesungguhnya tetap `require_roles(...)` di backend.
const NAV_ITEMS: NavItem[] = [
  // Label menu = judul halaman (audit 2026-11-11 §6 "Language"): Bahasa
  // Indonesia, istilah industri (Payroll, Job Order, Talent Pool) tetap.
  { to: "/", label: "Overview", end: true },
  { to: "/leads", label: "Pipeline", bundle: "crm" },
  { to: "/clients", label: "Klien", bundle: "crm" },
  { to: "/quotations", label: "Quotations", bundle: "crm" },
  { to: "/agreements", label: "Agreements", bundle: "crm" },
  { to: "/suppressed-contacts", label: "Suppression List", bundle: "crm" },
  { to: "/job-orders", label: "Job Orders", bundle: "recruitment" },
  { to: "/referral", label: "Referral", bundle: "recruitment" },
  {
    to: "/talent-pool",
    label: "Talent Pool",
    bundle: "recruitment",
  },
  {
    to: "/ai-interview",
    label: "AI Interview",
    bundle: "recruitment",
  },
  {
    to: "/blacklist",
    label: "Blacklist",
    bundle: "recruitment",
  },
  { to: "/employees", label: "Karyawan", bundle: "workforce" },
  {
    to: "/attendance",
    label: "Absensi",
    bundle: "workforce",
  },
  { to: "/chat", label: "Chat" },
  // KPI & Sasaran terbuka untuk semua staf internal; hak per langkah diatur
  // backend (head, koordinator, direksi, PIC).
  { to: "/kpi", label: "KPI & Sasaran" },
  // Payroll sengaja di Workforce, bukan Finance & Accounting -- keputusan
  // desain Fase 28 (docs/design/design.md §7), beda dari pengelompokan
  // Opsi F lama yang menyatukan payroll dengan Revenue Cloud.
  { to: "/payroll", label: "Payroll", bundle: "workforce" },
  { to: "/portal-saya", label: "Portal Saya", roles: ["karyawan"], bundle: "workforce" },
  // Payment Request ada di Finance & Accounting sesuai referensi definitif
  // component-implementation-spec.md §3.0 -- sebelumnya salah taruh di
  // Workforce tanpa alasan terdokumentasi (temuan 2026-09-06).
  {
    to: "/payment-requests",
    label: "Payment Requests",
    bundle: "finance_accounting",
  },
  { to: "/finance", label: "Finance", bundle: "finance_accounting" },
  { to: "/accounting", label: "Akunting", bundle: "finance_accounting" },
  // Kelola rate ber-versi — role finance ke atas.
  {
    to: "/rates",
    label: "Tarif & Rate",
    bundle: "administration",
  },
  // Langganan & saldo kredit Opsi G (Fase 28) — role finance ke atas, sama
  // seperti Rate Configuration.
  {
    to: "/billing",
    label: "Billing",
    bundle: "administration",
  },
  // Jejak audit sensitif — disembunyikan dari role non-management.
  { to: "/audit", label: "Jejak Audit", bundle: "administration" },
  // Kelola akun tim & role — hanya admin (dibutuhkan utk buat akun role "karyawan"
  // sebelum bisa ditautkan ke data karyawan di halaman People & Ops).
  { to: "/users", label: "Pengguna", bundle: "administration" },
  // Manajemen tenant SaaS — hanya platform_admin (Brian), menu tersendiri
  // (dulu cuma bisa diakses lewat URL langsung, tanpa link menu apa pun).
  { to: "/platform", label: "Manajemen Tenant", roles: ["platform_admin"] },
];

// Emoji untuk command palette (hasil pencarian entitas di CommandPalette.tsx
// masih pakai emoji, jadi daftar ini tetap ada utk item quick-nav di sana).
const PAGE_EMOJI: Record<string, string> = {
  "/": "🏠",
  "/leads": "🎯",
  "/clients": "🎯",
  "/quotations": "📝",
  "/agreements": "📜",
  "/suppressed-contacts": "🔕",
  "/job-orders": "🧲",
  "/referral": "🎁",
  "/talent-pool": "🧬",
  "/ai-interview": "🎙️",
  "/blacklist": "🚫",
  "/pages": "📄",
  "/employees": "💼",
  "/attendance": "📅",
  "/chat": "💬",
  "/kpi": "📈",
  "/payment-requests": "🧾",
  "/payroll": "💼",
  "/portal-saya": "🙋",
  "/finance": "🏗️",
  "/accounting": "📊",
  "/rates": "🧮",
  "/billing": "💳",
  "/audit": "🛡️",
  "/users": "👥",
  "/platform": "🏢",
};

// Ikon sidebar/topbar ala mockup dashboard.html (lucide-react, sudah jadi
// dependency proyek tapi belum pernah dipakai — sebelumnya nav sidebar pakai
// emoji, beda jauh dari garis vektor bersih di mockup).
const PAGE_ICON: Record<string, LucideIcon> = {
  "/": LayoutDashboard,
  "/leads": Briefcase,
  "/clients": Building2,
  "/quotations": FileSignature,
  "/agreements": FileCheck2,
  "/suppressed-contacts": UserX,
  "/job-orders": Magnet,
  "/referral": Gift,
  "/talent-pool": Dna,
  "/ai-interview": MessagesSquare,
  "/blacklist": Ban,
  "/pages": FileText,
  "/employees": IdCard,
  "/attendance": Calendar,
  "/chat": MessageCircle,
  "/kpi": Target,
  "/payment-requests": ClipboardList,
  "/payroll": Wallet,
  "/portal-saya": UserCircle,
  "/finance": Receipt,
  "/accounting": BarChart3,
  "/rates": Calculator,
  "/billing": CreditCard,
  "/audit": Shield,
  "/users": UserCog,
  "/platform": Building2,
};

function useDarkMode() {
  const [dark, setDark] = useState<boolean>(
    () => localStorage.getItem("aeos_theme") === "dark"
  );
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("aeos_theme", dark ? "dark" : "light");
  }, [dark]);
  return { dark, toggle: () => setDark((d) => !d) };
}

export default function Layout() {
  const navigate = useNavigate();
  const location = useLocation();
  const { dark, toggle } = useDarkMode();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [inboxOpen, setInboxOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  // Drawer mobile (< lg): saat tertutup sidebar hanya digeser keluar layar,
  // jadi link-nya tetap bisa di-Tab tanpa terlihat (audit 2026-10-08 §11).
  // `inert` saat tertutup; fokus masuk ke drawer saat dibuka dan kembali ke
  // tombol menu saat ditutup.
  const [isDesktop, setIsDesktop] = useState(() => window.matchMedia("(min-width: 1024px)").matches);
  const asideRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const wasDrawerOpen = useRef(false);
  // true bila drawer ditutup karena pindah halaman -> fokus ke konten baru,
  // bukan kembali ke tombol menu.
  const closedByNavigation = useRef(false);
  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1024px)");
    const onChange = () => setIsDesktop(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);
  useEffect(() => {
    const aside = asideRef.current;
    if (!aside) return;
    const drawerOpen = !isDesktop && sidebarOpen;
    aside.inert = !isDesktop && !sidebarOpen;
    // Saat drawer terbuka, konten di balik overlay tidak boleh ikut ter-Tab.
    // Header tetap aktif: tombol menu di sana dipakai untuk menutup drawer.
    const main = document.getElementById("main-content");
    if (main) main.inert = drawerOpen;
    if (drawerOpen && !wasDrawerOpen.current) {
      aside.querySelector<HTMLElement>("a[href], button")?.focus();
    } else if (!drawerOpen && wasDrawerOpen.current && !isDesktop) {
      // Hanya saat transisi buka -> tutup (bukan tiap render).
      if (closedByNavigation.current) document.getElementById("main-content")?.focus();
      else menuButtonRef.current?.focus();
    }
    closedByNavigation.current = false;
    wasDrawerOpen.current = drawerOpen;
  });
  const [helpDismissed, setHelpDismissed] = useState(
    () => localStorage.getItem("aeos_helpchip") === "0"
  );
  const me = useMe({ enabled: Boolean(getToken()), retry: false });
  const queryClient = useQueryClient();
  // Badge Kotak Masuk dari notifikasi in-app sungguhan.
  const unread = useQuery({
    queryKey: ["notif-unread"],
    queryFn: () => api.get<{ count: number }>("/me/notifications/unread-count"),
    enabled: Boolean(getToken()),
    refetchInterval: 30_000,
  });
  // Indikator saldo kredit Opsi G (Fase 28) -- hanya tenant biasa, bukan
  // platform_admin/karyawan (mereka tidak berlangganan langsung).
  const balance = useQuery({
    queryKey: ["billing-balance"],
    queryFn: () =>
      api.get<{
        cycle_remaining: number;
        cycle_included: number;
        credit_balance: number;
        state: "normal" | "warning" | "empty";
      }>("/billing/balance-summary"),
    // Boolean(me.data) (bukan getToken()) sengaja -- "enabled" dievaluasi
    // ulang tiap render, dan sebelum `me` resolve, me.data?.role bernilai
    // undefined sehingga lolos kedua pengecualian di atas (race condition:
    // query ini sempat terpicu, backend /billing/balance-summary tidak
    // membatasi per-role, hasilnya nyangkut di cache react-query dan
    // widget tetap tampil ke karyawan walau enabled berubah false
    // belakangan). Menunggu me.data ada dulu menutup celah itu.
    // Widget saldo + "Top Up" hanya untuk role yang boleh membuka Billing;
    // dulu HR melihatnya lalu mendarat di "Tidak ada akses".
    enabled: Boolean(
      me.data &&
        me.data.role !== "platform_admin" &&
        me.data.role !== "karyawan" &&
        canOpenPath("/billing", me.data.allowed_areas)
    ),
    refetchInterval: 30_000,
    retry: false,
  });

  // Ctrl/Cmd+K membuka command palette dari mana saja.
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      }
      if (e.key === "Escape") {
        setInboxOpen(false);
        setAccountMenuOpen(false);
        setSidebarOpen(false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  // Drawer mobile: tutup otomatis begitu pindah halaman (klik nav item).
  useEffect(() => {
    if (wasDrawerOpen.current) closedByNavigation.current = true;
    setSidebarOpen(false);
  }, [location.pathname]);

  if (!getToken()) return <Navigate to="/login" replace />;

  const isPlatform = me.data?.role === "platform_admin";
  const isKaryawan = me.data?.role === "karyawan";
  // Platform admin: satu-satunya menu adalah Manajemen Tenant (Brian saja).
  const PLATFORM_ALLOWED_PATHS = ["/platform"];
  if (isPlatform && !PLATFORM_ALLOWED_PATHS.includes(location.pathname)) {
    return <Navigate to="/platform" replace />;
  }
  // Karyawan hanya butuh portal self-service — tanpa akses ke halaman
  // operasional internal (job orders, klien, payroll, dst).
  const KARYAWAN_ALLOWED_PATHS = ["/portal-saya", "/chat"];
  if (isKaryawan && !KARYAWAN_ALLOWED_PATHS.includes(location.pathname)) {
    return <Navigate to="/portal-saya" replace />;
  }

  // Selama profil belum termuat, menu ber-guard disembunyikan dulu (lebih
  // baik muncul belakangan daripada tampil lalu hilang).
  const navAreas = me.data ? me.data.allowed_areas : [];
  // Halaman di luar izin role (dibuka lewat URL/bookmark): jangan render
  // halamannya -- dulu tampil KPI nol + tombol aksi aktif di samping tabel
  // "Tidak ada akses". Saat profil masih dimuat, tahan dulu dengan fallback.
  const routeGuarded = guardedAreaOf(location.pathname) !== null;
  const routeForbidden =
    Boolean(me.data) && !canOpenPath(location.pathname, me.data?.allowed_areas);

  // Visibilitas nav murni role-based sejak Fase 28 -- semua fitur terbuka
  // penuh untuk tenant berlangganan aktif (ditegakkan backend lewat
  // `require_active_subscription()`), tidak ada lagi gating per-app_key.
  const visibleItems = NAV_ITEMS.filter((item) => {
    if (isKaryawan && !KARYAWAN_ALLOWED_PATHS.includes(item.to)) return false;
    if (isPlatform && !PLATFORM_ALLOWED_PATHS.includes(item.to)) return false;
    if (item.roles && !(me.data && item.roles.includes(me.data.role))) return false;
    if (!canOpenPath(item.to, navAreas)) return false;
    return true;
  });

  // Grup: Umum (tanpa kategori) → 5 kategori Opsi G. Setiap item punya
  // tepat satu `bundle`, jadi tidak ada risiko duplikasi lintas grup.
  const groups: { label: string; accent?: string; items: NavItem[] }[] = [];
  const umum = visibleItems.filter((i) => !i.bundle);
  if (umum.length) groups.push({ label: "General", items: umum });
  for (const bundle of CATEGORY_ORDER) {
    const items = visibleItems.filter((i) => i.bundle === bundle);
    if (!items.length) continue;
    groups.push({
      label: CATEGORY_META[bundle].label,
      accent: CATEGORY_META[bundle].accent,
      items,
    });
  }

  // Aksi cepat command palette -- role-nya HARUS ikut filter yang sama
  // dengan `visibleItems` di atas (bukan daftar independen di
  // CommandPalette.tsx seperti sebelumnya), supaya mis. karyawan yang buka
  // Ctrl/Cmd+K di /chat tidak melihat jalan pintas ke halaman yang justru
  // disembunyikan dari sidebar-nya sendiri.
  const quickActionDefs: {
    id: string;
    label: string;
    emoji: string;
    to?: string;
    action?: () => void;
  }[] = [
    {
      id: "qa-new-page",
      label: "Buat halaman baru",
      emoji: "➕",
      action: () => {
        api
          .post<{ id: string }>("/pages", { title: "Tanpa judul" })
          .then((created) => navigate(`/pages/${created.id}`));
      },
    },
    { id: "qa-chat", label: "Buka Chat (Tanya @AEOS)", emoji: "💬", to: "/chat" },
    {
      id: "qa-attendance",
      label: "Absensi hari ini",
      emoji: "📅",
      to: "/attendance",
    },
    {
      id: "qa-pr",
      label: "Payment Request",
      emoji: "🧾",
      to: "/payment-requests",
    },
    {
      id: "qa-talent",
      label: "Talent Pool",
      emoji: "🧬",
      to: "/talent-pool",
    },
  ];
  const visibleQuickActions = quickActionDefs.filter((qa) => {
    if (isPlatform) return false;
    if (isKaryawan && !(qa.to && KARYAWAN_ALLOWED_PATHS.includes(qa.to))) return false;
    if (qa.to && !canOpenPath(qa.to, navAreas)) return false;
    return true;
  });

  const paletteItems: PaletteItem[] = [
    ...visibleQuickActions.map((qa) => ({
      id: qa.id,
      label: qa.label,
      emoji: qa.emoji,
      group: "Aksi cepat",
      to: qa.to,
      action: qa.action,
    })),
    ...groups.flatMap((g) =>
      g.items.map((i) => ({
        id: i.to,
        label: i.label,
        emoji: PAGE_EMOJI[i.to] ?? "📄",
        group: g.label,
        to: i.to,
      }))
    ),
    {
      id: "theme",
      label: dark ? "Mode Terang" : "Mode Gelap",
      emoji: dark ? "☀️" : "🌙",
      group: "Preferensi",
      action: toggle,
    },
  ];

  function isTenantUser(): boolean {
    // Tunggu profil termuat supaya karyawan tidak sempat memicu 403.
    return Boolean(me.data) && !isPlatform && !isKaryawan;
  }

  const initials = (me.data?.full_name ?? "?")
    .split(" ")
    .map((w) => w[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();


  // --accent TIDAK pernah di-override per halaman — tetap warisi default
  // tema (:root/.dark) di semua tempat (logo, tombol primer, highlight nav
  // aktif). Warna kategori (ungu/biru/emerald/amber/slate) HANYA menempel
  // di ikon grup sidebar, lewat CATEGORY_META di atas — item aktif & logo
  // tetap netral gelap.
  return (
    <div className="min-h-screen">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-lg focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-[var(--accent-contrast)] focus:shadow-lg"
        style={{ backgroundColor: "var(--accent)" }}
      >
        Lewati ke konten utama
      </a>
      {/* ===== Topbar (lebar penuh) ===== */}
      <header
        className="sticky top-0 z-20 flex h-14 items-center gap-3 px-4 lg:px-6"
        style={{ backgroundColor: "var(--bg-elevated)", borderBottom: "1px solid var(--border)" }}
      >
        <button
          ref={menuButtonRef}
          // Toggle: saat drawer terbuka konten utama inert, jadi tombol ini (dan
          // Escape/overlay) adalah jalan menutupnya.
          onClick={() => setSidebarOpen((v) => !v)}
          className="cursor-pointer rounded-lg p-2 transition-colors hover:bg-[var(--hover)] lg:hidden"
          style={{ color: "var(--text-muted)" }}
          aria-label={sidebarOpen ? "Tutup menu navigasi" : "Buka menu navigasi"}
          aria-expanded={sidebarOpen}
          aria-controls="app-sidebar"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <button
          onClick={() => navigate("/")}
          className="flex shrink-0 cursor-pointer items-center gap-2.5 rounded-lg p-1 transition-colors hover:bg-[var(--hover)]"
          title="Ke Overview"
        >
          <span
            className="flex h-8 w-8 items-center justify-center rounded-lg text-xs font-bold text-[var(--accent-contrast)]"
            style={{ backgroundColor: "var(--accent)" }}
          >
            AE
          </span>
          <span className="hidden text-left sm:block">
            <span className="block text-sm font-semibold leading-none" style={{ color: "var(--text)" }}>
              AI Enterprise OS
            </span>
            <span className="mt-0.5 block text-xs" style={{ color: "var(--text-muted)" }}>
              Outsourcing Operations
            </span>
          </span>
        </button>

        {me.data?.tenant_name && (
          <span
            className="hidden shrink-0 items-center gap-2 rounded-lg px-3 py-1.5 text-sm lg:flex"
            style={{ border: "1px solid var(--border)", backgroundColor: "var(--bg)" }}
            title="Workspace aktif"
          >
            <Building2 className="h-4 w-4 shrink-0" style={{ color: "var(--text-muted)" }} />
            <span className="font-medium" style={{ color: "var(--text)" }}>
              {me.data.tenant_name}
            </span>
            <ChevronsUpDown className="h-4 w-4 shrink-0" style={{ color: "var(--text-muted)" }} />
          </span>
        )}

        <button
          onClick={() => setPaletteOpen(true)}
          className="ml-2 hidden min-w-0 max-w-md flex-1 cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-left text-sm lg:flex"
          style={{ border: "1px solid var(--border)", backgroundColor: "var(--bg)", color: "var(--text-muted)" }}
        >
          <Search className="h-4 w-4 shrink-0" />
          <span className="min-w-0 flex-1 truncate">Cari halaman, karyawan, klien...</span>
          <span
            className="shrink-0 rounded px-1.5 py-0.5 text-[10px]"
            style={{ border: "1px solid var(--border)", backgroundColor: "var(--bg-elevated)" }}
          >
            {shortcutLabel("K")}
          </span>
        </button>

        <div className="ml-auto flex shrink-0 items-center gap-2">
          <button
            onClick={() => setPaletteOpen(true)}
            className="cursor-pointer rounded-lg p-2 transition-colors hover:bg-[var(--hover)] lg:hidden"
            style={{ color: "var(--text-muted)" }}
            title="Cari"
          >
            <Search className="h-[18px] w-[18px]" />
          </button>
          {balance.data && canOpenPath("/billing", me.data?.allowed_areas) && (() => {
            const totalRemaining = balance.data.cycle_remaining + balance.data.credit_balance;
            // Persentase cuma bermakna relatif ke jatah bulanan langganan --
            // kalau tenant belum punya cycle aktif (cycle_included 0), jangan
            // tampilkan angka karangan (§0 component-implementation-spec.md).
            const pct =
              balance.data.cycle_included > 0
                ? Math.max(0, Math.round((totalRemaining / balance.data.cycle_included) * 100))
                : null;
            const colorClass =
              balance.data.state === "empty" ? "p-red" : balance.data.state === "warning" ? "p-orange" : "p-green";
            const solidBg =
              balance.data.state === "empty" ? "#b91c1c" : balance.data.state === "warning" ? "#c2410c" : "#047857";
            return (
              <div
                onClick={() => navigate("/billing")}
                className={`hidden cursor-pointer items-center gap-2.5 rounded-lg py-1 pl-2.5 pr-1 sm:flex ${colorClass}`}
                title="Saldo & langganan Opsi G"
              >
                <Zap className="h-4 w-4 shrink-0" />
                <span className="leading-tight">
                  <span className="block text-xs font-semibold">Saldo: {formatRupiah(totalRemaining)}</span>
                  {pct !== null && <span className="block text-[10px] opacity-80">({pct}%)</span>}
                </span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    navigate("/billing", { state: { tab: "topup" } });
                  }}
                  className="ml-1 hidden shrink-0 cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium text-white transition-colors hover:brightness-110 xl:inline-flex"
                  style={{ backgroundColor: solidBg }}
                >
                  Top Up
                </button>
              </div>
            );
          })()}
          <div className="relative">
            <button
              onClick={() => setInboxOpen((v) => !v)}
              className="relative cursor-pointer rounded-lg p-2 transition-colors hover:bg-[var(--hover)]"
              style={{ color: "var(--text-muted)" }}
              title="Kotak Masuk"
            >
              <Bell className="h-[18px] w-[18px]" />
              {unread.data && unread.data.count > 0 && (
                <span
                  className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-red-500"
                  style={{ boxShadow: "0 0 0 2px var(--bg-elevated)" }}
                />
              )}
            </button>
            {inboxOpen && (
              <div className="absolute right-0 top-full z-30 mt-2 w-80">
                <InboxPanel onDone={() => void unread.refetch()} onClose={() => setInboxOpen(false)} />
              </div>
            )}
          </div>
          <div className="relative">
            <button
              onClick={() => setAccountMenuOpen((v) => !v)}
              className="flex cursor-pointer items-center gap-2 rounded-lg py-1 pl-1.5 pr-2.5 transition-colors hover:bg-[var(--hover)]"
              title="Akun"
            >
              <span
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[11px] font-bold text-[var(--accent-contrast)]"
                style={{ backgroundColor: "var(--accent)" }}
              >
                {initials}
              </span>
              <span
                className="hidden max-w-[140px] truncate text-sm font-medium lg:block"
                style={{ color: "var(--text)" }}
              >
                {me.data?.full_name ?? "..."}
              </span>
              <ChevronDown className="hidden h-4 w-4 shrink-0 lg:block" style={{ color: "var(--text-muted)" }} />
            </button>
            {accountMenuOpen && (
              <div
                className="absolute right-0 top-full z-30 mt-2 w-56 overflow-hidden rounded-lg shadow-lg"
                style={{ border: "1px solid var(--border)", backgroundColor: "var(--bg-elevated)" }}
              >
                <div className="px-3 py-2.5" style={{ borderBottom: "1px solid var(--border)" }}>
                  <p className="truncate text-sm font-semibold" style={{ color: "var(--text)" }}>
                    {me.data?.full_name ?? "..."}
                  </p>
                  <p className="truncate text-xs capitalize" style={{ color: "var(--text-muted)" }}>
                    {me.data?.role ?? ""}
                  </p>
                </div>
                <button
                  onClick={() => {
                    clearToken();
                    // Buang cache sesi ini: tanpa ini user berikutnya di browser
                    // yang sama sempat melihat data (dan identitas) user lama.
                    queryClient.clear();
                    navigate("/login");
                  }}
                  className="flex w-full cursor-pointer items-center gap-2.5 px-3 py-2 text-left text-sm transition-colors hover:bg-[var(--hover)]"
                  style={{ color: "var(--text)" }}
                >
                  <X className="h-4 w-4" />
                  Keluar
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="flex">
        {/* Backdrop drawer mobile -- lg:hidden supaya tidak pernah nongol di desktop */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 z-30 bg-black/40 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}

        {/* ===== Sidebar (drawer overlay di mobile, statis sejak breakpoint lg) ===== */}
        <aside
          ref={asideRef}
          id="app-sidebar"
          className={`fixed left-0 top-14 z-40 flex h-[calc(100vh-56px)] w-64 shrink-0 flex-col overflow-y-auto transition-transform duration-200 lg:sticky lg:z-auto lg:translate-x-0 ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
          style={{ backgroundColor: "var(--sidebar)", borderRight: "1px solid var(--border)" }}
        >
          <nav className="flex-1 space-y-5 overflow-y-auto p-3" aria-label="Navigasi utama">
            <PageTreeSection pathname={location.pathname} visible={isTenantUser()} />
            {groups.map((g) => (
              <div key={g.label}>
                <p
                  className="px-2.5 pb-1.5 pt-1 text-[11px] font-semibold uppercase tracking-widest"
                  style={{ color: "var(--text-muted)" }}
                >
                  {g.label}
                </p>
                <div className="space-y-0.5">
                  {g.items.map((item) => {
                    const Icon = PAGE_ICON[item.to] ?? FileText;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        end={item.end}
                        className="flex cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors"
                        style={({ isActive }) => ({
                          // Restyle 2026-09-12 (pola dashboard baru, docs/design/design.md
                          // §"Sidebar — Icon & Warna"): dulu fill solid var(--accent) + teks
                          // var(--accent-contrast) -- diganti tint lembut supaya sejalan
                          // prinsip "aksen dipakai pelit" (design.md §2, referensi Rippling).
                          // Warna kategori ikon TETAP tampil saat aktif (dulu netral saat
                          // aktif) -- tint background sudah cukup menandai "ini halaman
                          // aktif" tanpa perlu menyembunyikan warna kategori ikonnya.
                          backgroundColor: isActive ? "var(--accent-tint)" : undefined,
                          color: isActive ? "var(--accent)" : "var(--text-muted)",
                        })}
                      >
                        {({ isActive }) => (
                          <>
                            {/* Ikon berwarna per kategori (ungu=CRM, biru=Recruitment,
                                emerald=Workforce, amber=Finance & Accounting, slate=
                                Administration) -- baik aktif maupun tidak, lihat catatan
                                restyle di atas. */}
                            <Icon
                              className="h-4 w-4 shrink-0"
                              style={{ color: g.accent ?? (isActive ? "var(--accent)" : "var(--text-muted)") }}
                            />
                            {item.label}
                          </>
                        )}
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>

          <div className="border-t p-3" style={{ borderColor: "var(--border)" }}>
            <button
              onClick={toggle}
              className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-[var(--hover)]"
              style={{ border: "1px solid var(--border)", backgroundColor: "var(--bg)", color: "var(--text)" }}
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              {dark ? "Mode Terang" : "Mode Gelap"}
            </button>
          </div>
        </aside>

        {/* ===== Konten ===== */}
        <main id="main-content" tabIndex={-1} className="min-h-[calc(100vh-56px)] flex-1 overflow-x-auto outline-none">
          {/* pb-24: ruang di bawah supaya FAB "Tanya AEOS AI" tidak menutupi
              baris/tombol terakhir halaman (audit 2026-10-08 §7 U7). */}
          <div className="mx-auto w-full max-w-[1440px] px-4 pb-24 pt-5 lg:px-6 lg:pt-6">
            {/* Koneksi WS chat (presence/typing) di level app, bukan per
                channel -- supaya tidak putus-sambung tiap pindah halaman.
                platform_admin tidak punya tenant -> server menolak (1008). */}
            <ChatRealtimeProvider
              enabled={Boolean(me.data && me.data.role !== "platform_admin")}
              selfId={me.data?.id ?? null}
            >
              {routeForbidden ? (
                <ForbiddenPage />
              ) : routeGuarded && me.isPending ? (
                <PageFallback />
              ) : (
                <ErrorBoundary key={location.pathname}>
                  <Suspense fallback={<PageFallback />}>
                    <Outlet />
                  </Suspense>
                </ErrorBoundary>
              )}
            </ChatRealtimeProvider>
          </div>
        </main>
      </div>

      {/* FAB Tanya AEOS + help chip */}
      {isTenantUser() && location.pathname !== "/chat" && (
        <>
          {!helpDismissed && (
            <div
              className="fixed bottom-4 left-4 z-20 hidden items-center gap-2 rounded-lg px-3 py-2 text-[11.5px] md:flex lg:left-[17rem]"
              style={{
                backgroundColor: "var(--bg-elevated)",
                border: "1px solid var(--border)",
                color: "var(--text-muted)",
                boxShadow: "0 2px 8px rgba(15,15,15,.08)",
              }}
            >
              <Lightbulb className="h-4 w-4 shrink-0" />
              <span>
                Tekan <kbd className="font-mono">{shortcutLabel("K")}</kbd> untuk cari cepat · sebut{" "}
                <b style={{ color: "var(--text)" }}>@AEOS</b> di chat untuk bertanya
              </span>
              <button
                className="ml-1 cursor-pointer text-xs hover:underline"
                onClick={() => {
                  localStorage.setItem("aeos_helpchip", "0");
                  setHelpDismissed(true);
                }}
              >
                tutup
              </button>
            </div>
          )}
          <button
            onClick={() => navigate("/chat")}
            className="fixed bottom-5 right-5 z-30 flex cursor-pointer items-center gap-2 rounded-full px-4 py-2.5 text-sm font-semibold text-[var(--accent-contrast)] shadow-lg transition-transform hover:scale-105"
            style={{ backgroundColor: "var(--accent)" }}
            title="Buka Chat — sebut @AEOS untuk bertanya"
          >
            <Sparkles className="h-4 w-4" /> Tanya AEOS AI
          </button>
        </>
      )}

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} items={paletteItems} />
      <Toaster theme={dark ? "dark" : "light"} position="top-right" richColors closeButton />
      <ConfirmDialogHost />
    </div>
  );
}

/// Page tree: daftar halaman buatan user dari /pages, ditautkan ke editor /pages/{id}.
function PageTreeSection({
  pathname,
  visible,
}: {
  pathname: string;
  visible: boolean;
}) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const pages = useQuery({
    queryKey: ["pages"],
    queryFn: () => api.get<{ id: string; parent_id: string | null; title: string; icon: string }[]>("/pages"),
    enabled: visible,
  });
  const createPage = useMutation({
    mutationFn: () => api.post<{ id: string }>("/pages", { title: "Tanpa judul" }),
    onSuccess: (created) => {
      void qc.invalidateQueries({ queryKey: ["pages"] });
      navigate(`/pages/${created.id}`);
    },
  });

  if (!visible) return null;
  const roots = (pages.data ?? []).filter((p) => !p.parent_id);
  return (
    <div>
      <div className="flex items-center justify-between px-2.5 pb-1.5 pt-1">
        <span className="text-[11px] font-semibold uppercase tracking-widest" style={{ color: "var(--text-muted)" }}>
          Workspace
        </span>
        <button
          onClick={() => createPage.mutate()}
          disabled={createPage.isPending}
          title="Halaman baru"
          aria-label="Halaman baru"
          className="flex h-6 w-6 cursor-pointer items-center justify-center rounded text-[var(--accent)] hover:bg-[var(--hover)] disabled:cursor-not-allowed"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      </div>
      <div className="space-y-0.5">
        {roots.map((p) => (
          <div key={p.id}>
            <Link
              to={`/pages/${p.id}`}
              className="block truncate rounded-lg px-2.5 py-1.5 text-sm transition-colors hover:bg-[var(--hover)]"
              style={{ color: pathname === `/pages/${p.id}` ? "var(--text)" : "var(--text-muted)" }}
            >
              {p.icon} {p.title}
            </Link>
            {(pages.data ?? [])
              .filter((c) => c.parent_id === p.id)
              .map((c) => (
                <Link
                  key={c.id}
                  to={`/pages/${c.id}`}
                  className="block truncate rounded-lg py-1.5 pl-7 pr-2.5 text-xs transition-colors hover:bg-[var(--hover)]"
                  style={{ color: pathname === `/pages/${c.id}` ? "var(--text)" : "var(--text-muted)" }}
                >
                  {c.icon} {c.title}
                </Link>
              ))}
          </div>
        ))}
      </div>
    </div>
  );
}

/// Panel Kotak Masuk: 5 notifikasi terakhir + tandai dibaca.
function InboxPanel({ onDone, onClose }: { onDone: () => void; onClose: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const me = useMe({ enabled: Boolean(getToken()), retry: false });
  const items = useQuery({
    queryKey: ["notif-list"],
    queryFn: () =>
      api.get<
        { id: string; title: string; body: string | null; read_at: string | null; entity_type: string | null }[]
      >("/me/notifications?unread_only=true"),
  });
  const invalidateNotifs = () => {
    void qc.invalidateQueries({ queryKey: ["notif-list"] });
    void qc.invalidateQueries({ queryKey: ["notif-unread"] });
  };
  const readAll = useMutation({
    // Latar belakang (tanda sudah-dibaca): gagal tidak perlu toast.
    meta: { errorHandled: true },
    mutationFn: () => api.post("/me/notifications/read-all", {}),
    onSuccess: () => {
      invalidateNotifs();
      onDone();
    },
  });
  const readOne = useMutation({
    meta: { errorHandled: true },
    mutationFn: (id: string) => api.post(`/me/notifications/${id}/read`, {}),
    onSettled: invalidateNotifs,
  });

  function openNotification(n: { id: string; entity_type: string | null }) {
    readOne.mutate(n.id);
    const to = notificationLink(n.entity_type, me.data?.role);
    onDone();
    if (to) {
      onClose();
      navigate(to);
    }
  }

  return (
    <div className="card shadow-lg">
      <div className="mb-1 flex items-center justify-between text-xs">
        <b style={{ color: "var(--text)" }}>Belum dibaca</b>
        <button
          onClick={() => readAll.mutate()}
          disabled={readAll.isPending || (items.data?.length ?? 0) === 0}
          className="cursor-pointer text-[var(--accent)] hover:opacity-80 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Tandai semua dibaca
        </button>
      </div>
      {(items.data ?? []).slice(0, 5).map((n) => (
        <button
          key={n.id}
          type="button"
          onClick={() => openNotification(n)}
          className="block w-full cursor-pointer border-t py-1.5 text-left text-xs first:border-t-0 hover:bg-[var(--hover)]"
          style={{ borderColor: "var(--border)" }}
        >
          <span
            className="block font-medium"
            style={{ color: notificationLink(n.entity_type, me.data?.role) ? "var(--accent)" : "var(--text)" }}
          >
            {n.title}
          </span>
          {n.body && (
            <span className="block truncate" style={{ color: "var(--text-muted)" }}>
              {n.body}
            </span>
          )}
        </button>
      ))}
      {(items.data?.length ?? 0) === 0 && (
        <p className="flex items-center gap-1.5 text-xs" style={{ color: "var(--text-muted)" }}>
          <PartyPopper className="h-3.5 w-3.5 shrink-0" /> Tidak ada notifikasi belum dibaca.
        </p>
      )}
    </div>
  );
}
