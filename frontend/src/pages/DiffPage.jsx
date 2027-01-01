import { useState } from "react";
import { FiGitMerge } from "react-icons/fi";
import toast from "react-hot-toast";
import { diffJobs } from "../api/client";

export default function DiffPage() {
  const [jobA, setJobA] = useState("");
  const [jobB, setJobB] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleCompare = async (e) => {
    e.preventDefault();
    if (!jobA || !jobB) {
      toast.error("Enter both job IDs");
      return;
    }

    setLoading(true);
    try {
      const { data } = await diffJobs(jobA, jobB);
      setResult(data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Comparison failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <h2 className="text-2xl font-bold">Content Comparison</h2>

      <form onSubmit={handleCompare} className="card space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <input
            placeholder="Job ID A (before)"
            value={jobA}
            onChange={(e) => setJobA(e.target.value)}
            className="input-field"
            required
          />
          <input
            placeholder="Job ID B (after)"
            value={jobB}
            onChange={(e) => setJobB(e.target.value)}
            className="input-field"
            required
          />
        </div>
        <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
          <FiGitMerge />
          {loading ? "Comparing..." : "Compare"}
        </button>
      </form>

      {result && (
        <div className="space-y-6">
          {/* Summary stats */}
          <div className="card">
            <h3 className="font-bold mb-3">Change Summary</h3>
            <div className="grid grid-cols-3 gap-4 text-center">
              <div className="p-3 bg-green-50 dark:bg-green-900/20 rounded-xl">
                <p className="text-2xl font-bold text-green-600">{result.added || 0}</p>
                <p className="text-sm text-green-700 dark:text-green-400">Added</p>
              </div>
              <div className="p-3 bg-red-50 dark:bg-red-900/20 rounded-xl">
                <p className="text-2xl font-bold text-red-600">{result.removed || 0}</p>
                <p className="text-sm text-red-700 dark:text-red-400">Removed</p>
              </div>
              <div className="p-3 bg-yellow-50 dark:bg-yellow-900/20 rounded-xl">
                <p className="text-2xl font-bold text-yellow-600">{result.changed || 0}</p>
                <p className="text-sm text-yellow-700 dark:text-yellow-400">Changed</p>
              </div>
            </div>
          </div>

          {/* Structural diff */}
          {result.headings_diff && (
            <div className="card">
              <h3 className="font-bold mb-3">Structural Changes</h3>
              <div className="space-y-3">
                {result.headings_diff?.added?.length > 0 && (
                  <div>
                    <p className="text-sm font-medium text-green-600 mb-1">New Headings</p>
                    {result.headings_diff.added.map((h, i) => (
                      <p key={i} className="text-sm text-gray-600 dark:text-gray-400 pl-3">+ {h}</p>
                    ))}
                  </div>
                )}
                {result.headings_diff?.removed?.length > 0 && (
                  <div>
                    <p className="text-sm font-medium text-red-600 mb-1">Removed Headings</p>
                    {result.headings_diff.removed.map((h, i) => (
                      <p key={i} className="text-sm text-gray-600 dark:text-gray-400 pl-3">- {h}</p>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Text diff */}
          {result.changes?.length > 0 && (
            <div className="card">
              <h3 className="font-bold mb-3">Text Changes</h3>
              <div className="font-mono text-sm space-y-1 max-h-96 overflow-y-auto">
                {result.changes.slice(0, 100).map((line, i) => (
                  <div
                    key={i}
                    className={`px-3 py-0.5 rounded ${
                      line.type === "added"
                        ? "bg-green-50 dark:bg-green-900/20 text-green-800 dark:text-green-300"
                        : line.type === "removed"
                        ? "bg-red-50 dark:bg-red-900/20 text-red-800 dark:text-red-300"
                        : ""
                    }`}
                  >
                    {line.type === "added" ? "+ " : line.type === "removed" ? "- " : "  "}
                    {line.text}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
