import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiLayers } from "react-icons/fi";
import toast from "react-hot-toast";
import { startBatch } from "../api/client";

export default function BatchScrape() {
  const [urlsText, setUrlsText] = useState("");
  const [enableJs, setEnableJs] = useState(false);
  const [enableAnalysis, setEnableAnalysis] = useState(true);
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    const urls = urlsText
      .split("\n")
      .map((u) => u.trim())
      .filter(Boolean);

    if (urls.length === 0) {
      toast.error("Enter at least one URL");
      return;
    }

    setLoading(true);
    try {
      const { data } = await startBatch({
        urls,
        enable_js: enableJs,
        enable_analysis: enableAnalysis,
      });
      toast.success(`${data.total} jobs started`);
      navigate("/");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Batch failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      <h2 className="text-2xl font-bold mb-6">Batch Scrape</h2>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="card">
          <label className="block text-sm font-medium mb-2">
            URLs (one per line)
          </label>
          <textarea
            placeholder={"https://example.com\nhttps://another.com\nhttps://more.com"}
            value={urlsText}
            onChange={(e) => setUrlsText(e.target.value)}
            className="input-field h-48 resize-none font-mono text-sm"
            required
          />
          <p className="text-xs text-gray-400 mt-2">
            {urlsText.split("\n").filter((u) => u.trim()).length} URLs entered
          </p>
        </div>

        <div className="card space-y-4">
          <h3 className="font-medium">Options</h3>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={enableJs}
              onChange={(e) => setEnableJs(e.target.checked)}
              className="w-5 h-5 rounded border-gray-300 text-primary-600"
            />
            <span>JavaScript Rendering</span>
          </label>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={enableAnalysis}
              onChange={(e) => setEnableAnalysis(e.target.checked)}
              className="w-5 h-5 rounded border-gray-300 text-primary-600"
            />
            <span>AI Analysis</span>
          </label>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="btn-primary w-full flex items-center justify-center gap-2 py-4"
        >
          <FiLayers />
          {loading ? "Starting..." : "Start Batch Scrape"}
        </button>
      </form>
    </div>
  );
}
