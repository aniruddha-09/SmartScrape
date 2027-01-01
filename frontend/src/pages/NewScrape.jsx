import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiGlobe, FiPlus, FiMinus, FiZap } from "react-icons/fi";
import toast from "react-hot-toast";
import { startScrape } from "../api/client";
import useStore from "../store/useStore";

export default function NewScrape() {
  const [url, setUrl] = useState("");
  const [enableJs, setEnableJs] = useState(false);
  const [enableAnalysis, setEnableAnalysis] = useState(true);
  const [jobType, setJobType] = useState("single");
  const [maxPages, setMaxPages] = useState(5);
  const [maxDepth, setMaxDepth] = useState(2);
  const [selectors, setSelectors] = useState([]);
  const [llmQuery, setLlmQuery] = useState("");
  const [customPrompt, setCustomPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const { addJob } = useStore();
  const navigate = useNavigate();

  const addSelector = () =>
    setSelectors([...selectors, { name: "", selector: "", attribute: "" }]);

  const updateSelector = (i, field, val) => {
    const updated = [...selectors];
    updated[i][field] = val;
    setSelectors(updated);
  };

  const removeSelector = (i) => setSelectors(selectors.filter((_, idx) => idx !== i));

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!url.trim()) {
      toast.error("Enter a URL");
      return;
    }

    setLoading(true);
    try {
      const config = {
        url: url.trim(),
        job_type: jobType,
        enable_js: enableJs,
        enable_analysis: enableAnalysis,
        extraction: {
          selectors: selectors.filter((s) => s.name && s.selector),
          llm_query: llmQuery || null,
          custom_prompt: customPrompt || null,
        },
        crawl: jobType === "crawl" ? { max_pages: maxPages, max_depth: maxDepth } : null,
      };

      const { data } = await startScrape(config);
      addJob(data);
      toast.success("Scrape started!");
      navigate(`/jobs/${data.id}`);
    } catch (err) {
      toast.error(err.response?.data?.detail || "Failed to start scrape");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      <h2 className="text-2xl font-bold mb-6">New Scrape</h2>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* URL */}
        <div className="card">
          <label className="block text-sm font-medium mb-2">Target URL</label>
          <div className="flex gap-2">
            <div className="relative flex-1">
              <FiGlobe className="absolute left-3 top-3.5 text-gray-400" />
              <input
                type="url"
                placeholder="https://example.com"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="input-field pl-10"
                required
              />
            </div>
          </div>
        </div>

        {/* Job type */}
        <div className="card">
          <label className="block text-sm font-medium mb-3">Scrape Type</label>
          <div className="flex gap-3">
            {[
              { val: "single", label: "Single Page" },
              { val: "crawl", label: "Multi-Page Crawl" },
            ].map(({ val, label }) => (
              <button
                key={val}
                type="button"
                onClick={() => setJobType(val)}
                className={`flex-1 py-3 rounded-xl border-2 font-medium transition-all ${
                  jobType === val
                    ? "border-primary-500 bg-primary-50 dark:bg-primary-900/20 text-primary-700 dark:text-primary-300"
                    : "border-gray-200 dark:border-gray-700 hover:border-gray-300"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {jobType === "crawl" && (
            <div className="mt-4 grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm text-gray-500 mb-1">Max Pages</label>
                <input
                  type="number"
                  value={maxPages}
                  onChange={(e) => setMaxPages(Number(e.target.value))}
                  className="input-field"
                  min={1}
                  max={50}
                />
              </div>
              <div>
                <label className="block text-sm text-gray-500 mb-1">Max Depth</label>
                <input
                  type="number"
                  value={maxDepth}
                  onChange={(e) => setMaxDepth(Number(e.target.value))}
                  className="input-field"
                  min={1}
                  max={5}
                />
              </div>
            </div>
          )}
        </div>

        {/* Options */}
        <div className="card space-y-4">
          <h3 className="font-medium">Options</h3>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={enableJs}
              onChange={(e) => setEnableJs(e.target.checked)}
              className="w-5 h-5 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
            />
            <div>
              <span className="font-medium">JavaScript Rendering</span>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Use Playwright for JS-heavy pages
              </p>
            </div>
          </label>
          <label className="flex items-center gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={enableAnalysis}
              onChange={(e) => setEnableAnalysis(e.target.checked)}
              className="w-5 h-5 rounded border-gray-300 text-primary-600 focus:ring-primary-500"
            />
            <div>
              <span className="font-medium">AI Analysis</span>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Summarization, NER, trend detection
              </p>
            </div>
          </label>
        </div>

        {/* CSS Selectors */}
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-medium">CSS Selectors</h3>
            <button
              type="button"
              onClick={addSelector}
              className="btn-secondary text-sm flex items-center gap-1"
            >
              <FiPlus /> Add
            </button>
          </div>
          {selectors.length === 0 && (
            <p className="text-sm text-gray-400">No selectors. Content will be extracted from full page.</p>
          )}
          {selectors.map((sel, i) => (
            <div key={i} className="flex gap-2 mb-2">
              <input
                placeholder="Field name"
                value={sel.name}
                onChange={(e) => updateSelector(i, "name", e.target.value)}
                className="input-field flex-1"
              />
              <input
                placeholder="CSS selector"
                value={sel.selector}
                onChange={(e) => updateSelector(i, "selector", e.target.value)}
                className="input-field flex-1"
              />
              <input
                placeholder="Attribute (optional)"
                value={sel.attribute}
                onChange={(e) => updateSelector(i, "attribute", e.target.value)}
                className="input-field w-40"
              />
              <button
                type="button"
                onClick={() => removeSelector(i)}
                className="p-3 text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 rounded-xl"
              >
                <FiMinus />
              </button>
            </div>
          ))}
        </div>

        {/* LLM Extraction */}
        <div className="card">
          <h3 className="font-medium mb-3">AI Extraction (optional)</h3>
          <input
            placeholder="Natural language query — e.g. 'Extract all product prices and names'"
            value={llmQuery}
            onChange={(e) => setLlmQuery(e.target.value)}
            className="input-field mb-3"
          />
          <textarea
            placeholder="Custom summarization prompt (optional)"
            value={customPrompt}
            onChange={(e) => setCustomPrompt(e.target.value)}
            className="input-field h-24 resize-none"
          />
        </div>

        {/* Submit */}
        <button
          type="submit"
          disabled={loading}
          className="btn-primary w-full flex items-center justify-center gap-2 text-lg py-4"
        >
          <FiZap />
          {loading ? "Starting..." : "Start Scraping"}
        </button>
      </form>
    </div>
  );
}
