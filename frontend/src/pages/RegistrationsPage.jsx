import { useEffect, useState } from "react";
import { Send, Ticket } from "lucide-react";
import {
  confirmRegistrationToken,
  getRegistrationSummary,
  inviteStudentsForDrive,
  listDrives,
} from "../lib/api";

export function RegistrationsPage() {
  const [drives, setDrives] = useState([]);
  const [selectedDriveId, setSelectedDriveId] = useState("");
  const [summary, setSummary] = useState(null);
  const [invites, setInvites] = useState([]);
  const [confirmToken, setConfirmToken] = useState("");
  const [confirmMsg, setConfirmMsg] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    listDrives()
      .then((data) => {
        setDrives(data);
        if (data.length > 0) setSelectedDriveId(String(data[0].id));
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!selectedDriveId) return;
    setError(null);
    getRegistrationSummary(selectedDriveId)
      .then(setSummary)
      .catch((err) => setError(err.message));
  }, [selectedDriveId]);

  async function handleInvite() {
    if (!selectedDriveId) return;
    setError(null);
    try {
      const res = await inviteStudentsForDrive(selectedDriveId);
      setInvites(res.invites || []);
      setSummary(await getRegistrationSummary(selectedDriveId));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleConfirm(e) {
    e.preventDefault();
    setError(null);
    setConfirmMsg(null);
    try {
      const res = await confirmRegistrationToken(confirmToken.trim());
      setConfirmMsg(`Confirmed ${res.registration_number} at ${res.registered_at_ist}`);
      if (selectedDriveId) {
        setSummary(await getRegistrationSummary(selectedDriveId));
      }
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Ticket className="h-5 w-5 text-blue-400" />
            <div>
              <h2 className="text-lg font-semibold text-white">Registration Tracking</h2>
              <p className="text-xs text-slate-400">
                Signed, expiring registration links with invited, registered, pending, and reminder status.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <select
              value={selectedDriveId}
              onChange={(e) => setSelectedDriveId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            >
              {drives.length === 0 ? (
                <option value="">No drives available</option>
              ) : (
                drives.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              disabled={!selectedDriveId}
              onClick={handleInvite}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-blue-600 hover:bg-blue-500 text-white disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" /> Generate Signed Invites
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {summary && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Invited</p>
              <p className="text-xl font-semibold text-white">{summary.invited_count}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Registered</p>
              <p className="text-xl font-semibold text-emerald-300">{summary.registered_count}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Pending</p>
              <p className="text-xl font-semibold text-amber-300">{summary.pending_count}</p>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <p className="text-slate-400">Deadline (IST)</p>
              <p className="text-xs font-medium text-slate-200 mt-1">
                {summary.registration_deadline_ist || "Not Set"}
              </p>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Reminder Job: {summary.reminder_status?.job_status}
              </p>
            </div>
          </div>
        )}

        <form onSubmit={handleConfirm} className="flex flex-wrap gap-2 pt-2 border-t border-slate-800">
          <input
            type="text"
            value={confirmToken}
            onChange={(e) => setConfirmToken(e.target.value)}
            placeholder="Paste signed registration JWT token to test confirmation..."
            className="flex-1 min-w-[240px] rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
          />
          <button
            type="submit"
            className="px-3.5 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
          >
            Confirm Registration
          </button>
        </form>

        {confirmMsg && (
          <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
            {confirmMsg}
          </div>
        )}

        {invites.length > 0 && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1">
            <p className="font-semibold text-slate-300">
              Generated {invites.length} Signed Expiring Links (showing first 3):
            </p>
            {invites.slice(0, 3).map((inv) => (
              <p key={inv.student_id} className="font-mono text-[11px] text-blue-300 truncate">
                Student #{inv.student_id}: {inv.registration_url}
              </p>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
