import { Outlet, NavLink, useNavigate } from "react-router-dom";
import {
  FiHome,
  FiSearch,
  FiGlobe,
  FiLayers,
  FiClock,
  FiGitMerge,
  FiMoon,
  FiSun,
  FiLogOut,
  FiMenu,
} from "react-icons/fi";
import useStore from "../store/useStore";

const navItems = [
  { to: "/", icon: FiHome, label: "Dashboard" },
  { to: "/scrape", icon: FiGlobe, label: "New Scrape" },
  { to: "/batch", icon: FiLayers, label: "Batch" },
  { to: "/search", icon: FiSearch, label: "Search" },
  { to: "/diff", icon: FiGitMerge, label: "Compare" },
  { to: "/schedules", icon: FiClock, label: "Schedules" },
];

export default function Layout() {
  const { user, darkMode, toggleDarkMode, logout, sidebarOpen, toggleSidebar } =
    useStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside
        className={`${
          sidebarOpen ? "w-64" : "w-20"
        } bg-white dark:bg-gray-800 border-r border-gray-200 dark:border-gray-700
        flex flex-col transition-all duration-300 shrink-0`}
      >
        {/* Logo */}
        <div className="p-4 flex items-center gap-3 border-b border-gray-200 dark:border-gray-700">
          <div className="w-10 h-10 rounded-xl bg-primary-600 flex items-center justify-center shrink-0">
            <FiGlobe className="text-white text-xl" />
          </div>
          {sidebarOpen && (
            <div>
              <h1 className="font-bold text-lg">SmartScrape</h1>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                AI Scraper & Analyzer
              </p>
            </div>
          )}
        </div>

        {/* Nav */}
        <nav className="flex-1 py-4 space-y-1 px-3 overflow-y-auto">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl transition-colors ${
                  isActive
                    ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 font-medium"
                    : "text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700"
                }`
              }
            >
              <Icon className="text-lg shrink-0" />
              {sidebarOpen && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        {/* Footer */}
        <div className="p-3 border-t border-gray-200 dark:border-gray-700 space-y-2">
          <button
            onClick={toggleDarkMode}
            className="flex items-center gap-3 w-full px-3 py-2 rounded-xl text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
          >
            {darkMode ? <FiSun className="text-lg" /> : <FiMoon className="text-lg" />}
            {sidebarOpen && <span>{darkMode ? "Light Mode" : "Dark Mode"}</span>}
          </button>
          {user && (
            <button
              onClick={handleLogout}
              className="flex items-center gap-3 w-full px-3 py-2 rounded-xl text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-700 transition-colors"
            >
              <FiLogOut className="text-lg" />
              {sidebarOpen && <span>Logout</span>}
            </button>
          )}
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-y-auto">
        {/* Top bar */}
        <header className="sticky top-0 z-10 bg-white/80 dark:bg-gray-900/80 backdrop-blur-md border-b border-gray-200 dark:border-gray-700 px-6 py-3 flex items-center justify-between">
          <button
            onClick={toggleSidebar}
            className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <FiMenu />
          </button>
          <div className="flex items-center gap-3">
            {user ? (
              <span className="text-sm text-gray-600 dark:text-gray-400">
                {user.username || user.email}
              </span>
            ) : (
              <NavLink
                to="/login"
                className="text-sm text-primary-600 hover:text-primary-700"
              >
                Login
              </NavLink>
            )}
          </div>
        </header>

        {/* Content */}
        <div className="p-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
