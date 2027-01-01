import { useEffect, useState, useRef } from "react";
import { useParams } from "react-router-dom";
import {
  FiDownload,
  FiRefreshCw,
  FiFileText,
  FiUsers,
  FiTrendingUp,
  FiSearch,
} from "react-icons/fi";
import toast from "react-hot-toast";
import { getJob, getJobResult, exportResult, reanalyze, connectWebSocket } from "../api/client";
import useStore from "../store/useStore";
import ProgressBar from "../components/ProgressBar";
import StatusBadge from "../components/StatusBadge";
import EntityChips from "../components/EntityChips";

export default function JobDetail() {
  const { jobId } = useParams();
  const { currentJob, setCurrentJob, currentResult, setCurrentResult, updateJobProgress } =
    useStore();
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [reanalyzing, setReanalyzing] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const wsRef = useRef(null);

  useEffect(() => {
    fetchJob();
    return () => wsRef.current?.close();
  }, [jobId]);

  const fetchJob = async () => {
    try {
      const { data } = await getJob(jobId);
      setCurrentJob(data);

      if (data.status === "completed") {
        const result = await getJobResult(jobId);
        setCurrentResult(result.data);
      } else if (data.status === "running" || data.status === "pending") {
        connectWS();
      }
    } catch {
      toast.error("Failed to load job");
    } finally {
      setLoading(false);
    }
  };

  const connectWS = () => {
    try {
      const ws = connectWebSocket(jobId);
      wsRef.current = ws;
      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        updateJobProgress(jobId, msg.progress, msg.step, msg.status);
        if (msg.status === "completed") {
          ws.close();
          fetchJob();
        }
      };
    } catch {
      /* WebSocket optional */
    }
  };

  const handleExport = async (format) => {
    setExporting(true);
    try {
      const { data } = await exportResult({
        job_id: jobId,
        format,
        include_analysis: true,
      });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `smartscrape_${jobId}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success(`Exported as ${format.toUpperCase()}`);
    } catch {
      toast.error("Export failed");
    } finally {
      setExporting(false);
    }
  };

  const handleReanalyze = async () => {
    setReanalyzing(true);
    try {
      await reanalyze(jobId);
      toast.success("Re-analysis complete");
      fetchJob();
    } catch {
      toast.error("Re-analysis failed");
    } finally {
      setReanalyzing(false);
    }
  };

  if (loading) return <div className="text-center py-20 text-gray-400">Loading...</div>;
  if (!currentJob) return <div className="text-center py-20">Job not found</div>;

  const summary = currentResult?.analysis?.find((a) => a.analysis_type === "summary");
  const ner = currentResult?.analysis?.find((a) => a.analysis_type === "ner");
  const trends = currentResult?.analysis?.find((a) => a.analysis_type === "trends");

  const tabs = [
    { id: "overview", label: "Overview", icon: FiFileText },
    { id: "entities", label: "Entities", icon: FiUsers },
    { id: "trends", label: "Trends", icon: FiTrendingUp },
    { id: "data", label: "Extracted Data", icon: FiSearch },
  ];

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="card">
        <div className="flex items-start justify-between mb-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <StatusBadge status={currentJob.status} />
            </div>
            <h2 className="text-xl font-bold break-all">{currentJob.url}</h2>
            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
              {currentJob.pages_scraped || 0} pages scraped
            </p>
          </div>
          {currentJob.status === "completed" && (
            <div className="flex gap-2 shrink-0">
              <button
                onClick={handleReanalyze}
                disabled={reanalyzing}
                className="btn-secondary flex items-center gap-1 text-sm"
              >
                <FiRefreshCw className={reanalyzing ? "animate-spin" : ""} />
                Re-analyze
              </button>
            </div>
          )}
        </div>

        {(currentJob.status === "running" || currentJob.status === "pending") && (
          <ProgressBar
            progress={currentJob.progress}
            step={currentJob.current_step}
            status={currentJob.status}
          />
        )}

        {currentJob.error && (
          <div className="mt-3 p-3 bg-red-50 dark:bg-red-900/20 rounded-xl text-red-700 dark:text-red-300 text-sm">
            {currentJob.error}
          </div>
        )}
      </div>

      {/* Tabs */}
      {currentJob.status === "completed" && currentResult && (
        <>
          <div className="flex gap-1 bg-gray-100 dark:bg-gray-800 rounded-xl p-1">
            {tabs.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`flex-1 flex items-center justify-center gap-2 py-2.5 rounded-lg text-sm font-medium transition-all ${
                  activeTab === id
                    ? "bg-white dark:bg-gray-700 shadow-sm"
                    : "text-gray-500 hover:text-gray-700 dark:hover:text-gray-300"
                }`}
              >
                <Icon className="text-sm" />
                {label}
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="card">
            {activeTab === "overview" && (
              <div className="space-y-4">
                <h3 className="font-bold text-lg">Summary</h3>
                {summary?.data?.summary ? (
                  <p className="text-gray-700 dark:text-gray-300 leading-relaxed whitespace-pre-wrap">
                    {summary.data.summary}
                  </p>
                ) : (
                  <p className="text-gray-400">No summary available</p>
                )}

                {summary?.data && (
                  <div className="flex gap-4 text-sm text-gray-500">
                    <span>Original: {summary.data.original_words?.toLocaleString()} words</span>
                    <span>Summary: {summary.data.summary_words?.toLocaleString()} words</span>
                    <span>Compression: {((summary.data.compression_ratio || 0) * 100).toFixed(0)}%</span>
                  </div>
                )}

                {/* Pages */}
                <h3 className="font-bold text-lg mt-6">Scraped Pages</h3>
                <div className="space-y-2">
                  {currentResult.pages?.map((page, i) => (
                    <div key={i} className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-900 rounded-xl">
                      <div className="min-w-0">
                        <p className="font-medium truncate">{page.title || "Untitled"}</p>
                        <p className="text-sm text-gray-500 truncate">{page.url}</p>
                      </div>
                      <span className="text-sm text-gray-400 shrink-0 ml-3">
                        {page.word_count?.toLocaleString()} words
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeTab === "entities" && (
              <div>
                <h3 className="font-bold text-lg mb-4">Named Entities</h3>
                {ner?.data?.entities?.length ? (
                  <EntityChips entities={ner.data.entities} />
                ) : (
                  <p className="text-gray-400">No entities detected</p>
                )}
              </div>
            )}

            {activeTab === "trends" && (
              <div className="space-y-6">
                <h3 className="font-bold text-lg">Trend Analysis</h3>
                {trends?.data?.keywords?.length ? (
                  <>
                    <div>
                      <h4 className="font-medium mb-2">Top Keywords</h4>
                      <div className="flex flex-wrap gap-2">
                        {trends.data.keywords.slice(0, 20).map((kw, i) => (
                          <span key={i} className="badge bg-primary-100 text-primary-800 dark:bg-primary-900/30 dark:text-primary-300">
                            {kw.keyword} ({kw.count})
                          </span>
                        ))}
                      </div>
                    </div>
                    {trends.data.unique_topics?.length > 0 && (
                      <div>
                        <h4 className="font-medium mb-2">Unique Topics</h4>
                        <ul className="space-y-1">
                          {trends.data.unique_topics.map((t, i) => (
                            <li key={i} className="text-sm text-gray-600 dark:text-gray-400">
                              • {t}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-gray-400">No trends detected (need multiple pages)</p>
                )}
              </div>
            )}

            {activeTab === "data" && (
              <div>
                <h3 className="font-bold text-lg mb-4">Extracted Data</h3>
                {currentResult.extracted_data &&
                Object.keys(currentResult.extracted_data).length > 0 ? (
                  Object.entries(currentResult.extracted_data).map(([url, fields]) => (
                    <div key={url} className="mb-6">
                      <p className="text-sm font-medium text-gray-500 mb-2 truncate">{url}</p>
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                          <thead>
                            <tr className="border-b dark:border-gray-700">
                              <th className="text-left py-2 px-3">Field</th>
                              <th className="text-left py-2 px-3">Value</th>
                              <th className="text-left py-2 px-3">Method</th>
                            </tr>
                          </thead>
                          <tbody>
                            {fields.map((f, i) => (
                              <tr key={i} className="border-b dark:border-gray-700">
                                <td className="py-2 px-3 font-medium">{f.field_name}</td>
                                <td className="py-2 px-3 max-w-md truncate">{f.field_value}</td>
                                <td className="py-2 px-3">
                                  <span className="badge bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300">
                                    {f.extraction_method}
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-gray-400">No extracted data</p>
                )}
              </div>
            )}
          </div>

          {/* Export */}
          <div className="card">
            <h3 className="font-bold mb-3">Export Results</h3>
            <div className="flex flex-wrap gap-2">
              {["json", "csv", "excel", "markdown", "pdf"].map((fmt) => (
                <button
                  key={fmt}
                  onClick={() => handleExport(fmt)}
                  disabled={exporting}
                  className="btn-secondary flex items-center gap-1 text-sm"
                >
                  <FiDownload />
                  {fmt.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
