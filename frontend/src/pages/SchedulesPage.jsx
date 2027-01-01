import { useEffect, useState } from "react";
import { FiClock, FiPlus, FiTrash2 } from "react-icons/fi";
import toast from "react-hot-toast";
import { getSchedules, createSchedule, deleteSchedule } from "../api/client";
import useStore from "../store/useStore";

export default function SchedulesPage() {
  const { schedules, setSchedules, addSchedule, removeSchedule, token } = useStore();
  const [url, setUrl] = useState("");
  const [cron, setCron] = useState("0 */6 * * *");
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (token) fetchSchedules();
  }, [token]);

  const fetchSchedules = async () => {
    setLoading(true);
    try {
      const { data } = await getSchedules();
      setSchedules(data);
    } catch {
      /* not logged in */
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!url || !cron) {
      toast.error("Enter URL and cron expression");
      return;
    }

    setCreating(true);
    try {
      const { data } = await createSchedule({ url, cron_expression: cron });
      addSchedule(data);
      setUrl("");
      toast.success("Schedule created");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to create schedule");
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await deleteSchedule(id);
      removeSchedule(id);
      toast.success("Schedule deleted");
    } catch {
      toast.error("Delete failed");
    }
  };

  if (!token) {
    return (
      <div className="max-w-3xl mx-auto card text-center py-12">
        <FiClock className="text-4xl mx-auto text-gray-300 mb-3" />
        <h3 className="font-medium mb-1">Login Required</h3>
        <p className="text-gray-500">Sign in to manage scheduled scrapes.</p>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <h2 className="text-2xl font-bold">Scheduled Scrapes</h2>

      {/* Create */}
      <form onSubmit={handleCreate} className="card space-y-4">
        <h3 className="font-medium">New Schedule</h3>
        <input
          type="url"
          placeholder="https://example.com"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          className="input-field"
          required
        />
        <div>
          <label className="block text-sm text-gray-500 mb-1">
            Cron Expression
          </label>
          <input
            placeholder="0 */6 * * *"
            value={cron}
            onChange={(e) => setCron(e.target.value)}
            className="input-field font-mono"
            required
          />
          <p className="text-xs text-gray-400 mt-1">
            Default: every 6 hours. Format: minute hour day month weekday
          </p>
        </div>
        <button type="submit" disabled={creating} className="btn-primary flex items-center gap-2">
          <FiPlus />
          {creating ? "Creating..." : "Create Schedule"}
        </button>
      </form>

      {/* List */}
      {loading ? (
        <div className="text-center py-10 text-gray-400">Loading...</div>
      ) : schedules.length === 0 ? (
        <div className="card text-center py-10 text-gray-400">
          No scheduled scrapes yet.
        </div>
      ) : (
        <div className="space-y-3">
          {schedules.map((s) => (
            <div key={s.id} className="card flex items-center justify-between">
              <div className="min-w-0">
                <p className="font-medium truncate">{s.url}</p>
                <div className="flex items-center gap-3 text-sm text-gray-500">
                  <span className="font-mono">{s.cron_expression}</span>
                  <span className={s.enabled ? "text-green-600" : "text-red-500"}>
                    {s.enabled ? "Active" : "Paused"}
                  </span>
                  {s.last_run && <span>Last: {new Date(s.last_run).toLocaleDateString()}</span>}
                </div>
              </div>
              <button
                onClick={() => handleDelete(s.id)}
                className="p-2 text-gray-400 hover:text-red-500 transition-colors shrink-0 ml-3"
              >
                <FiTrash2 />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
