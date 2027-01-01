import { useEffect } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import useStore from "./store/useStore";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import NewScrape from "./pages/NewScrape";
import JobDetail from "./pages/JobDetail";
import BatchScrape from "./pages/BatchScrape";
import SearchPage from "./pages/SearchPage";
import DiffPage from "./pages/DiffPage";
import SchedulesPage from "./pages/SchedulesPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";

export default function App() {
  const { darkMode } = useStore();

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
  }, [darkMode]);

  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/" element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="scrape" element={<NewScrape />} />
        <Route path="jobs/:jobId" element={<JobDetail />} />
        <Route path="batch" element={<BatchScrape />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="diff" element={<DiffPage />} />
        <Route path="schedules" element={<SchedulesPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
