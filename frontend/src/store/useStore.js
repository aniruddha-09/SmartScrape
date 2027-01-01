import { create } from "zustand";

const useStore = create((set, get) => ({
  // Auth
  token: localStorage.getItem("token") || null,
  user: JSON.parse(localStorage.getItem("user") || "null"),

  setAuth: (token, user) => {
    localStorage.setItem("token", token);
    localStorage.setItem("user", JSON.stringify(user));
    set({ token, user });
  },

  logout: () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    set({ token: null, user: null });
  },

  // Jobs
  jobs: [],
  currentJob: null,
  currentResult: null,
  jobsTotal: 0,
  jobsPage: 1,

  setJobs: (jobs, total, page) => set({ jobs, jobsTotal: total, jobsPage: page }),
  setCurrentJob: (job) => set({ currentJob: job }),
  setCurrentResult: (result) => set({ currentResult: result }),

  addJob: (job) =>
    set((state) => ({ jobs: [job, ...state.jobs] })),

  updateJobProgress: (jobId, progress, currentStep, status) =>
    set((state) => ({
      jobs: state.jobs.map((j) =>
        j.id === jobId ? { ...j, progress, current_step: currentStep, status } : j
      ),
      currentJob:
        state.currentJob?.id === jobId
          ? { ...state.currentJob, progress, current_step: currentStep, status }
          : state.currentJob,
    })),

  removeJob: (jobId) =>
    set((state) => ({
      jobs: state.jobs.filter((j) => j.id !== jobId),
      currentJob: state.currentJob?.id === jobId ? null : state.currentJob,
      currentResult: state.currentJob?.id === jobId ? null : state.currentResult,
    })),

  // Schedules
  schedules: [],
  setSchedules: (schedules) => set({ schedules }),
  addSchedule: (s) => set((state) => ({ schedules: [s, ...state.schedules] })),
  removeSchedule: (id) =>
    set((state) => ({
      schedules: state.schedules.filter((s) => s.id !== id),
    })),

  // UI
  darkMode: localStorage.getItem("darkMode") === "true",
  toggleDarkMode: () =>
    set((state) => {
      const next = !state.darkMode;
      localStorage.setItem("darkMode", next);
      document.documentElement.classList.toggle("dark", next);
      return { darkMode: next };
    }),

  sidebarOpen: true,
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
}));

export default useStore;
