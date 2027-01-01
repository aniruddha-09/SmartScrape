import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FiGlobe, FiPlus, FiTrash2, FiChevronRight } from "react-icons/fi";
import { motion } from "framer-motion";
import toast from "react-hot-toast";
import { getJobs, deleteJob } from "../api/client";
import useStore from "../store/useStore";
import StatusBadge from "../components/StatusBadge";
import ProgressBar from "../components/ProgressBar";
import { formatDistanceToNow } from "date-fns";

export default function Dashboard() {
  const { jobs, setJobs, removeJob, jobsTotal, jobsPage } = useStore();
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    fetchJobs();
  }, []);

  const fetchJobs = async (page = 1) => {
    try {
      const { data } = await getJobs({ page, per_page: 20 });
      setJobs(data.jobs, data.total, data.page);
    } catch {
      /* guest mode — no jobs */
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (e, jobId) => {
    e.stopPropagation();
    try {
      await deleteJob(jobId);
      removeJob(jobId);
      toast.success("Job deleted");
    } catch {
      toast.error("Delete failed");
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">Dashboard</h2>
          <p className="text-gray-500 dark:text-gray-400">
            {jobsTotal} scrape job{jobsTotal !== 1 ? "s" : ""}
          </p>
        </div>
        <Link to="/scrape" className="btn-primary flex items-center gap-2">
          <FiPlus /> New Scrape
        </Link>
      </div>

      {/* Jobs list */}
      {loading ? (
        <div className="text-center py-20 text-gray-400">Loading...</div>
      ) : jobs.length === 0 ? (
        <div className="card text-center py-16">
          <FiGlobe className="text-5xl mx-auto text-gray-300 dark:text-gray-600 mb-4" />
          <h3 className="text-lg font-medium mb-2">No scrape jobs yet</h3>
          <p className="text-gray-500 dark:text-gray-400 mb-6">
            Start your first scrape to analyze web content with AI.
          </p>
          <Link to="/scrape" className="btn-primary inline-flex items-center gap-2">
            <FiPlus /> Start Scraping
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {jobs.map((job, i) => (
            <motion.div
              key={job.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.03 }}
              className="card cursor-pointer hover:border-primary-300 dark:hover:border-primary-700 transition-colors"
              onClick={() => navigate(`/jobs/${job.id}`)}
            >
              <div className="flex items-start justify-between mb-3">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <StatusBadge status={job.status} />
                    <span className="text-xs text-gray-400">
                      {job.created_at
                        ? formatDistanceToNow(new Date(job.created_at), {
                            addSuffix: true,
                          })
                        : ""}
                    </span>
                  </div>
                  <p className="font-medium truncate">{job.url}</p>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    {job.pages_scraped || 0} page{(job.pages_scraped || 0) !== 1 ? "s" : ""} scraped
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0 ml-4">
                  <button
                    onClick={(e) => handleDelete(e, job.id)}
                    className="p-2 text-gray-400 hover:text-red-500 transition-colors"
                  >
                    <FiTrash2 />
                  </button>
                  <FiChevronRight className="text-gray-400" />
                </div>
              </div>
              {job.status === "running" && (
                <ProgressBar
                  progress={job.progress}
                  step={job.current_step}
                  status={job.status}
                />
              )}
            </motion.div>
          ))}
        </div>
      )}

      {/* Pagination */}
      {jobsTotal > 20 && (
        <div className="flex justify-center gap-2">
          {Array.from({ length: Math.ceil(jobsTotal / 20) }, (_, i) => (
            <button
              key={i}
              onClick={() => fetchJobs(i + 1)}
              className={`px-3 py-1 rounded-lg text-sm ${
                jobsPage === i + 1
                  ? "bg-primary-600 text-white"
                  : "bg-gray-200 dark:bg-gray-700"
              }`}
            >
              {i + 1}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
