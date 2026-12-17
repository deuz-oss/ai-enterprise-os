/** Tujuan klik notifikasi menurut `entity_type`. HR/admin diarahkan ke
 * antrean persetujuan di halaman Karyawan; karyawan ke Portal Saya. */
export function notificationLink(entityType: string | null, role: string | undefined): string | null {
  if (!entityType) return null;
  if (entityType.startsWith("compliance_digest:")) return "/employees#kepatuhan";
  const isStaff = role === "admin" || role === "hr";
  switch (entityType) {
    case "leave_request":
      return isStaff ? "/employees#pengajuan-cuti" : "/portal-saya";
    case "attendance_correction":
    case "overtime_request":
      return isStaff ? "/employees" : "/portal-saya";
    case "attendance_record":
      return isStaff ? "/attendance" : "/portal-saya";
    case "payroll_run":
      return "/payroll";
    case "payment_request":
      return "/payment-requests";
    case "chat_channel":
      return "/chat";
    case "interview_schedule":
      return "/job-orders";
    case "kpi_objective":
      return "/kpi#persetujuan";
    default:
      return null;
  }
}
