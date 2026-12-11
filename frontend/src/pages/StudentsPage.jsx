import { useCallback, useEffect, useState } from "react";
import { Search, Upload, Users } from "lucide-react";
import {
  fetchStudentDetail,
  fetchStudentStats,
  importStudentsCsv,
  listStudents,
} from "../lib/api";

export function StudentsPage() {
  const [students, setStudents] = useState([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState(null);
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("");
  const [placementStatus, setPlacementStatus] = useState("");
  const [selectedStudent, setSelectedStudent] = useState(null);
  const [csvResult, setCsvResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [listRes, statsRes] = await Promise.all([
        listStudents({
          search: search || undefined,
          department: department || undefined,
          placement_status: placementStatus || undefined,
          limit: 50,
        }),
        fetchStudentStats(),
      ]);
      setStudents(listRes.items);
      setTotal(listRes.total);
      setStats(statsRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, department, placementStatus]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleInspect(id) {
    try {
      setSelectedStudent(await fetchStudentDetail(id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCsvUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    try {
      const res = await importStudentsCsv(file);
      setCsvResult(res);
      await loadData();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">
                Student Management ({total} matching)
              </h2>
              <p className="text-xs text-slate-400">
                Synthetic student records with deterministic search, filtering, and validated CSV import.
              </p>
            </div>
          </div>

          <label className="inline-flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white cursor-pointer">
            <Upload className="h-3.5 w-3.5" />
            Import CSV
            <input type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
          </label>
        </div>

        {stats && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Total Students</p>
              <p className="text-lg font-semibold text-white">{stats.total_students}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Unplaced</p>
              <p className="text-lg font-semibold text-blue-300">{stats.unplaced_students}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Placed</p>
              <p className="text-lg font-semibold text-emerald-300">{stats.placed_students}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">With Backlogs</p>
              <p className="text-lg font-semibold text-amber-300">{stats.students_with_backlogs}</p>
            </div>
          </div>
        )}

        <div className="flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="h-3.5 w-3.5 text-slate-500 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, reg no, or email..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 pl-8 pr-3 py-2 text-xs text-slate-100"
            />
          </div>
          <select
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          >
            <option value="">All Departments</option>
            {["CSE", "IT", "ECE", "EEE", "MECH", "CIVIL"].map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <select
            value={placementStatus}
            onChange={(e) => setPlacementStatus(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          >
            <option value="">All Statuses</option>
            <option value="unplaced">Unplaced</option>
            <option value="placed">Placed</option>
            <option value="opted_out">Opted Out</option>
          </select>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {csvResult && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            CSV Import: {csvResult.created_count} created, {csvResult.updated_count} updated,{" "}
            {csvResult.skipped_count} skipped.
          </div>
        )}

        {loading ? (
          <p className="text-xs text-slate-400">Loading students...</p>
        ) : students.length === 0 ? (
          <p className="text-xs text-slate-500">No students match the current filters.</p>
        ) : (
          <div className="overflow-x-auto border border-slate-800 rounded-lg">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-3 py-2.5">Reg No</th>
                  <th className="px-3 py-2.5">Name</th>
                  <th className="px-3 py-2.5">Dept / Batch</th>
                  <th className="px-3 py-2.5">CGPA</th>
                  <th className="px-3 py-2.5">Backlogs</th>
                  <th className="px-3 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {students.map((s) => (
                  <tr
                    key={s.id}
                    onClick={() => handleInspect(s.id)}
                    className="hover:bg-slate-800/40 cursor-pointer"
                  >
                    <td className="px-3 py-2 font-mono text-blue-300">{s.registration_number}</td>
                    <td className="px-3 py-2 text-white font-medium">{s.full_name}</td>
                    <td className="px-3 py-2 text-slate-300">
                      {s.department} • {s.graduation_year}
                    </td>
                    <td className="px-3 py-2 text-slate-200">{s.cgpa}</td>
                    <td className="px-3 py-2 text-slate-300">{s.active_backlogs}</td>
                    <td className="px-3 py-2 text-slate-300 uppercase">{s.placement_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {selectedStudent && (
          <div className="rounded-lg border border-blue-500/30 bg-slate-950 p-4 text-xs space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-white">
                {selectedStudent.full_name} ({selectedStudent.registration_number})
              </h3>
              <button
                type="button"
                onClick={() => setSelectedStudent(null)}
                className="text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <p className="text-slate-400">
              Email: {selectedStudent.email} • 10th: {selectedStudent.class_10_percentage ?? "N/A"}% • 12th:{" "}
              {selectedStudent.class_12_percentage ?? "N/A"}%
            </p>
            <div className="flex flex-wrap gap-1.5">
              {(selectedStudent.skills || []).map((sk) => (
                <span
                  key={sk.id}
                  className="px-2 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-700"
                >
                  {sk.skill_name}
                </span>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
