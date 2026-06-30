import { Link, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";

const Layout = ({ children, health, brokerHealth, marketStatus, apiBase }) => {
  const location = useLocation();
  const [tradingMode, setTradingMode] = useState(
    () => window.localStorage.getItem("angie_trading_mode") || "paper",
  );

  useEffect(() => {
    if (!apiBase) return;
    let cancelled = false;

    const loadMode = async () => {
      try {
        const response = await fetch(`${apiBase}/order-executor/mode`);
        if (!response.ok) return;
        const data = await response.json();
        const mode = String(data?.mode || "paper").toLowerCase() === "live" ? "live" : "paper";
        if (!cancelled) {
          setTradingMode(mode);
          window.localStorage.setItem("angie_trading_mode", mode);
        }
      } catch {
        // ignore
      }
    };

    loadMode();
    return () => {
      cancelled = true;
    };
  }, [apiBase]);

  const toggleTradingMode = async () => {
    const next = tradingMode === "live" ? "paper" : "live";
    setTradingMode(next);
    window.localStorage.setItem("angie_trading_mode", next);

    if (!apiBase) return;
    try {
      await fetch(`${apiBase}/order-executor/mode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: next }),
      });
    } catch {
      // ignore network errors for toggle
    }
  };

  const navItems = [
    { path: "/", label: "الرئيسية", icon: "🏠" },
    { path: "/orders", label: "الأوامر", icon: "📋" },
    { path: "/trades", label: "الصفقات", icon: "💼" },
    { path: "/signals", label: "الإشارات", icon: "📡" },
    { path: "/market-data", label: "بيانات السوق", icon: "📊" },
    { path: "/executions", label: "التنفيذات", icon: "⚡" },
    { path: "/angie-logs", label: "سجل Angie", icon: "🧾" },
    { path: "/daily-review", label: "تقرير يومي", icon: "📈" },
    { path: "/sharia", label: "الأسهم الشرعية", icon: "🕌" },
    { path: "/settings", label: "الإعدادات", icon: "⚙️" },
  ];

  const activeItem =
    navItems.find((item) => location.pathname === item.path) ||
    navItems.find((item) => item.path !== "/" && location.pathname.startsWith(item.path)) ||
    navItems[0];

  return (
    <div className="layout">
      <div className="main-content">
        <header className="topbar">
          <div className="topbar-left">
            <div>
              <h2 style={{ fontSize: "18px", fontWeight: "600" }}>منصة تداول ANGIE</h2>
              <div className="card-subtitle" style={{ margin: 0 }}>
                الصفحة الحالية: {activeItem.icon} {activeItem.label}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap", justifyContent: "flex-end" }}>
            <button
              type="button"
              onClick={toggleTradingMode}
              style={{
                borderRadius: "999px",
                padding: "6px 14px",
                border: "1px solid var(--border)",
                background:
                  tradingMode === "live"
                    ? "linear-gradient(135deg, #ef4444, #b91c1c)"
                    : "linear-gradient(135deg, #22c55e, #15803d)",
                color: "#fff",
                fontSize: "12px",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              وضع التداول: {tradingMode === "live" ? "LIVE" : "ورقي"}
            </button>
            <span className={`status-badge ${health?.status === "ok" ? "online" : "offline"}`}>
              {health?.status === "ok" ? "Backend متصل" : "Backend غير متصل"}
            </span>
            <span className={`status-badge ${brokerHealth?.status === "connected" ? "online" : "offline"}`}>
              {brokerHealth?.status === "connected" ? "Broker متصل" : "Broker غير متصل"}
            </span>
            <span className={`status-badge ${marketStatus?.tone || "offline"}`}>
              {marketStatus?.label || "السوق غير معروف"}
            </span>
            <div style={{ fontSize: "12px", color: "var(--muted)" }}>
              {new Date().toLocaleDateString("ar-SA", {
                weekday: "long",
                year: "numeric",
                month: "long",
                day: "numeric",
              })}
            </div>
          </div>
        </header>

        <div className="quick-nav">
          {navItems.map((item) => (
            <Link
              key={`quick-${item.path}`}
              to={item.path}
              className={`quick-nav-item ${activeItem.path === item.path ? "active" : ""}`}
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </Link>
          ))}
        </div>

        <main className="content">
          {children}
        </main>
      </div>
    </div>
  );
};

export default Layout;
