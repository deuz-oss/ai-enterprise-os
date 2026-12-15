import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

/**
 * Shift kerja & jadwal shift bergilir (roster) di halaman Absensi.
 *
 * - Definisi shift: nama, jam mulai/selesai, toleransi terlambat (menit).
 * - Generate jadwal: pilih karyawan, rentang tanggal, dan pola berulang
 *   (mis. Pagi, Pagi, Malam, Malam, Libur, Libur). "Geser pola" memutar
 *   posisi awal untuk karyawan berikutnya supaya tim bergantian.
 * - Tabel 7 hari: jadwal per karyawan.
 *
 * Clock-in mobile/web setelah jam mulai + toleransi otomatis tercatat
 * "terlambat" (backend `attendance/shifts.py`).
 */

interface ShiftRow {
  id: string;
  name: string;
  start_time: string;
  end_time: string;
  grace_minutes: number;
  is_active: boolean;
  crosses_midnight: boolean;
}

interface AssignmentRow {
  id: string;
  employee_id: string;
  date: string;
  shift_id: string | null;
}

interface EmployeeLite {
  id: string;
  full_name: string;
  employee_no: string;
}

const LIBUR = "__libur__";

function hhmm(t: string): string {
  return t.slice(0, 5);
}

function isoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function addDays(iso: string, n: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  return isoDate(new Date(y, m - 1, d + n));
}

export function ShiftSchedulePanel({ employees }: { employees: EmployeeLite[] }) {
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const shiftsQuery = useQuery({
    queryKey: ["attendance-shifts"],
    queryFn: () => api.get<ShiftRow[]>("/attendance/shifts"),
  });
  const shifts = useMemo(() => shiftsQuery.data ?? [], [shiftsQuery.data]);
  const shiftById = useMemo(() => new Map(shifts.map((s) => [s.id, s])), [shifts]);

  // ---------- Definisi shift ----------
  const createShift = useMutation({
    mutationFn: (body: { name: string; start_time: string; end_time: string; grace_minutes: number }) =>
      api.post<ShiftRow>("/attendance/shifts", body),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["attendance-shifts"] });
    },
    onError: (e: Error) => setError(e.message),
  });
  const deactivateShift = useMutation({
    mutationFn: (id: string) => api.patch<ShiftRow>(`/attendance/shifts/${id}`, { is_active: false }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["attendance-shifts"] }),
    onError: (e: Error) => setError(e.message),
  });

  function onCreateShift(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    createShift.mutate(
      {
        name: String(fd.get("name") ?? ""),
        start_time: String(fd.get("start_time") ?? ""),
        end_time: String(fd.get("end_time") ?? ""),
        grace_minutes: Number(fd.get("grace_minutes") ?? 0),
      },
      { onSuccess: () => form.reset() },
    );
  }

  // ---------- Generate jadwal bergilir ----------
  const today = isoDate(new Date());
  const [selected, setSelected] = useState<string[]>([]);
  const [startDate, setStartDate] = useState(today);
  const [endDate, setEndDate] = useState(addDays(today, 27));
  const [pattern, setPattern] = useState<string[]>([]);
  const [stagger, setStagger] = useState(0);

  const generate = useMutation({
    mutationFn: () => {
      const offsets: Record<string, number> = {};
      selected.forEach((id, i) => {
        if (stagger > 0) offsets[id] = i * stagger;
      });
      return api.post<{ written: number }>("/attendance/roster/generate", {
        employee_ids: selected,
        start_date: startDate,
        end_date: endDate,
        pattern: pattern.map((p) => (p === LIBUR ? null : p)),
        offsets: stagger > 0 ? offsets : null,
      });
    },
    onSuccess: (res) => {
      setError(null);
      setNotice(`${res.written} hari jadwal tersimpan.`);
      qc.invalidateQueries({ queryKey: ["attendance-roster"] });
    },
    onError: (e: Error) => {
      setNotice(null);
      setError(e.message);
    },
  });

  // ---------- Tabel 7 hari ----------
  const [weekStart, setWeekStart] = useState(today);
  const weekEnd = addDays(weekStart, 6);
  const weekDays = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));
  const rosterQuery = useQuery({
    queryKey: ["attendance-roster", weekStart],
    queryFn: () =>
      api.get<AssignmentRow[]>(`/attendance/roster?start_date=${weekStart}&end_date=${weekEnd}`),
  });
  const rosterGrid = useMemo(() => {
    const grid = new Map<string, Map<string, string | null>>();
    for (const a of rosterQuery.data ?? []) {
      if (!grid.has(a.employee_id)) grid.set(a.employee_id, new Map());
      grid.get(a.employee_id)!.set(a.date, a.shift_id);
    }
    return grid;
  }, [rosterQuery.data]);
  const empName = useMemo(() => new Map(employees.map((e) => [e.id, e.full_name])), [employees]);

  return (
    <div className="card space-y-4">
      <div>
        <h2 className="font-semibold" style={{ color: "var(--text)" }}>
          Shift & Jadwal Bergilir
        </h2>
        <p className="text-sm" style={{ color: "var(--text-muted)" }}>
          Clock-in setelah jam mulai + toleransi otomatis tercatat terlambat. Tanpa jadwal, jam shift default
          karyawan yang dipakai.
        </p>
      </div>

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {notice && <p className="text-sm text-emerald-700 dark:text-emerald-400">{notice}</p>}

      {/* Definisi shift */}
      <div className="space-y-2">
        <h3 className="text-sm font-medium" style={{ color: "var(--text)" }}>
          Daftar shift
        </h3>
        {shifts.length === 0 && (
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            Belum ada shift. Tambahkan minimal satu, mis. Pagi 07:00-15:00.
          </p>
        )}
        <ul className="flex flex-wrap gap-2">
          {shifts.map((s) => (
            <li key={s.id} className="pill p-gray flex items-center gap-2">
              <span>
                {s.name} · {hhmm(s.start_time)}-{hhmm(s.end_time)}
                {s.crosses_midnight ? " (lewat tengah malam)" : ""} · toleransi {s.grace_minutes} mnt
              </span>
              <button
                type="button"
                className="text-xs hover:opacity-80"
                style={{ color: "var(--text-muted)" }}
                onClick={() => deactivateShift.mutate(s.id)}
                aria-label={`Nonaktifkan shift ${s.name}`}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
        <form onSubmit={onCreateShift} className="flex flex-wrap items-end gap-2">
          <input name="name" required maxLength={100} placeholder="Nama shift" className="input" aria-label="Nama shift" />
          <input name="start_time" type="time" required className="input" aria-label="Jam mulai" />
          <input name="end_time" type="time" required className="input" aria-label="Jam selesai" />
          <input
            name="grace_minutes"
            type="number"
            min={0}
            max={240}
            defaultValue={10}
            className="input w-24"
            aria-label="Toleransi terlambat (menit)"
          />
          <button type="submit" className="btn-secondary text-sm" disabled={createShift.isPending}>
            Tambah shift
          </button>
        </form>
      </div>

      {/* Generate jadwal bergilir */}
      <div className="space-y-2">
        <h3 className="text-sm font-medium" style={{ color: "var(--text)" }}>
          Buat jadwal bergilir
        </h3>
        <div className="flex flex-wrap items-end gap-2">
          <select
            multiple
            className="input min-h-[6rem] min-w-[14rem]"
            aria-label="Karyawan (bisa pilih banyak)"
            value={selected}
            onChange={(e) => setSelected(Array.from(e.target.selectedOptions, (o) => o.value))}
          >
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>
                {emp.employee_no} · {emp.full_name}
              </option>
            ))}
          </select>
          <label className="text-sm" style={{ color: "var(--text-muted)" }}>
            Mulai
            <input type="date" className="input block" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </label>
          <label className="text-sm" style={{ color: "var(--text-muted)" }}>
            Sampai (maks 92 hari)
            <input type="date" className="input block" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </label>
          <label className="text-sm" style={{ color: "var(--text-muted)" }}>
            Geser pola per karyawan (hari)
            <input
              type="number"
              min={0}
              max={31}
              className="input block w-24"
              value={stagger}
              onChange={(e) => setStagger(Number(e.target.value))}
            />
          </label>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm" style={{ color: "var(--text-muted)" }}>
            Pola:
          </span>
          {pattern.length === 0 && (
            <span className="text-sm" style={{ color: "var(--text-muted)" }}>
              (kosong, tambahkan hari di bawah)
            </span>
          )}
          {pattern.map((p, i) => (
            <button
              key={`${p}-${i}`}
              type="button"
              className="pill p-gray text-xs"
              onClick={() => setPattern(pattern.filter((_, j) => j !== i))}
              aria-label={`Hapus hari ke-${i + 1} dari pola`}
            >
              {i + 1}. {p === LIBUR ? "Libur" : (shiftById.get(p)?.name ?? "?")} ✕
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          {shifts.map((s) => (
            <button key={s.id} type="button" className="btn-secondary py-1 text-xs" onClick={() => setPattern([...pattern, s.id])}>
              + {s.name}
            </button>
          ))}
          <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setPattern([...pattern, LIBUR])}>
            + Libur
          </button>
        </div>
        <button
          type="button"
          className="btn"
          disabled={selected.length === 0 || pattern.length === 0 || generate.isPending}
          onClick={() => generate.mutate()}
        >
          {generate.isPending ? "Menyimpan..." : "Simpan jadwal"}
        </button>
        <p className="text-xs" style={{ color: "var(--text-muted)" }}>
          Jadwal lama di rentang tanggal yang sama untuk karyawan terpilih akan ditimpa.
        </p>
      </div>

      {/* Tabel 7 hari */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-medium" style={{ color: "var(--text)" }}>
            Jadwal 7 hari
          </h3>
          <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setWeekStart(addDays(weekStart, -7))}>
            ‹ Minggu lalu
          </button>
          <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setWeekStart(addDays(weekStart, 7))}>
            Minggu depan ›
          </button>
        </div>
        {rosterGrid.size === 0 ? (
          <p className="text-sm" style={{ color: "var(--text-muted)" }}>
            Belum ada jadwal di minggu ini.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr>
                  <th className="p-2 text-left">Karyawan</th>
                  {weekDays.map((d) => (
                    <th key={d} className="p-2 text-left whitespace-nowrap">
                      {d.slice(8, 10)}/{d.slice(5, 7)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Array.from(rosterGrid.entries()).map(([empId, days]) => (
                  <tr key={empId} style={{ borderTop: "1px solid var(--border)" }}>
                    <td className="p-2 whitespace-nowrap">{empName.get(empId) ?? empId}</td>
                    {weekDays.map((d) => {
                      if (!days.has(d)) return <td key={d} className="p-2" style={{ color: "var(--text-muted)" }}>-</td>;
                      const sid = days.get(d);
                      return (
                        <td key={d} className="p-2 whitespace-nowrap">
                          {sid ? (shiftById.get(sid)?.name ?? "Shift nonaktif") : "Libur"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
