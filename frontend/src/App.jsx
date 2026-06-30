import { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import HomePage from "./components/HomePage";
import OrdersPage from "./components/OrdersPage";
import TradesPage from "./components/TradesPage";
import SignalsPage from "./components/SignalsPage";
import MarketDataPage from "./components/MarketDataPage";
import ExecutionsPage from "./components/ExecutionsPage";
import SettingsPage from "./components/SettingsPage";
import AngieLogsPage from "./components/AngieLogsPage";
import ShariaPage from "./components/ShariaPage";
import DailyReviewPage from "./components/DailyReviewPage";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const getUsMarketStatus = () => {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).formatToParts(now);

  const weekday = parts.find((part) => part.type === "weekday")?.value || "Mon";
  const hour = Number(parts.find((part) => part.type === "hour")?.value || 0);
  const minute = Number(parts.find((part) => part.type === "minute")?.value || 0);
  const timeInMinutes = hour * 60 + minute;
  const isWeekend = weekday === "Sat" || weekday === "Sun";

  if (isWeekend) {
    return { code: "closed", label: "السوق مغلق", tone: "offline" };
  }

  const preMarketStart = 4 * 60;
  const regularOpen = 9 * 60 + 30;
  const regularClose = 16 * 60;
  const afterHoursClose = 20 * 60;

  if (timeInMinutes >= regularOpen && timeInMinutes < regularClose) {
    return { code: "open", label: "السوق مفتوح", tone: "online" };
  }
  if (timeInMinutes >= preMarketStart && timeInMinutes < regularOpen) {
    return { code: "premarket", label: "قبل الافتتاح", tone: "warning" };
  }
  if (timeInMinutes >= regularClose && timeInMinutes < afterHoursClose) {
    return { code: "afterhours", label: "بعد الإغلاق", tone: "warning" };
  }

  return { code: "closed", label: "السوق مغلق", tone: "offline" };
};

export default function App() {
  const [health, setHealth] = useState({ status: "unknown" });
  const [brokerHealth, setBrokerHealth] = useState({ status: "unknown" });
  const [marketStatus, setMarketStatus] = useState(getUsMarketStatus());

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const [backendResponse, brokerResponse] = await Promise.all([
          fetch(`${API_BASE}/health`),
          fetch(`${API_BASE}/ib-connection-test`),
        ]);

        if (backendResponse.ok) {
          setHealth(await backendResponse.json());
        } else {
          setHealth({ status: "error" });
        }

        if (brokerResponse.ok) {
          const brokerData = await brokerResponse.json();
          setBrokerHealth({ status: brokerData.status || "unknown", error: brokerData.error || null });
        } else {
          setBrokerHealth({ status: "failed" });
        }
      } catch (error) {
        setHealth({ status: "offline" });
        setBrokerHealth({ status: "failed" });
      }
    };

    checkHealth();
    setMarketStatus(getUsMarketStatus());
    const interval = setInterval(checkHealth, 5000);
    const marketInterval = setInterval(() => setMarketStatus(getUsMarketStatus()), 60000);
    return () => {
      clearInterval(interval);
      clearInterval(marketInterval);
    };
  }, []);

  return (
    <BrowserRouter>
      <Layout
        health={health}
        brokerHealth={brokerHealth}
        marketStatus={marketStatus}
        apiBase={API_BASE}
      >
        <Routes>
          <Route path="/" element={<HomePage apiBase={API_BASE} />} />
          <Route path="/orders" element={<OrdersPage apiBase={API_BASE} />} />
          <Route path="/trades" element={<TradesPage apiBase={API_BASE} />} />
          <Route path="/signals" element={<SignalsPage apiBase={API_BASE} />} />
          <Route path="/market-data" element={<MarketDataPage apiBase={API_BASE} />} />
          <Route path="/executions" element={<ExecutionsPage apiBase={API_BASE} />} />
          <Route path="/angie-logs" element={<AngieLogsPage apiBase={API_BASE} />} />
          <Route path="/daily-review" element={<DailyReviewPage apiBase={API_BASE} />} />
          <Route path="/sharia" element={<ShariaPage apiBase={API_BASE} />} />
          <Route path="/settings" element={<SettingsPage apiBase={API_BASE} />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
