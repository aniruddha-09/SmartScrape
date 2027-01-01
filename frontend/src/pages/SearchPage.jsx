import { useState } from "react";
import { FiSearch } from "react-icons/fi";
import toast from "react-hot-toast";
import { searchPages } from "../api/client";

export default function SearchPage() {
  const [jobId, setJobId] = useState("");
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!jobId || !query) {
      toast.error("Enter a job ID and query");
      return;
    }

    setLoading(true);
    try {
      const { data } = await searchPages({ job_id: jobId, query, top_k: topK });
      setResults(data);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Search failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <h2 className="text-2xl font-bold">Semantic Search</h2>

      <form onSubmit={handleSearch} className="card space-y-4">
        <input
          placeholder="Job ID"
          value={jobId}
          onChange={(e) => setJobId(e.target.value)}
          className="input-field"
          required
        />
        <div className="flex gap-2">
          <div className="relative flex-1">
            <FiSearch className="absolute left-3 top-3.5 text-gray-400" />
            <input
              placeholder="Search query — e.g. 'pricing plans'"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="input-field pl-10"
              required
            />
          </div>
          <select
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            className="input-field w-24"
          >
            {[3, 5, 10, 20].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </select>
        </div>
        <button type="submit" disabled={loading} className="btn-primary w-full">
          {loading ? "Searching..." : "Search"}
        </button>
      </form>

      {results && (
        <div className="space-y-3">
          <h3 className="font-medium text-gray-500">
            {results.results?.length || 0} results for "{results.query}"
          </h3>
          {results.results?.map((r, i) => (
            <div key={i} className="card">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-primary-600 truncate">
                  {r.url}
                </span>
                <span className="badge bg-primary-100 text-primary-700 dark:bg-primary-900/30 dark:text-primary-300">
                  {(r.score * 100).toFixed(0)}%
                </span>
              </div>
              <p className="text-sm text-gray-600 dark:text-gray-400 line-clamp-3">
                {r.text}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
