import { useEffect, useState } from "react";

const strategyMetrics = [
  { label: "حد القفزة", value: "2.0%" },
  { label: "وقف الخسارة", value: "5.0%" },
  { label: "وقف متحرك", value: "3.0%" },
  { label: "الصفقات القصوى", value: "5" },
];

const performanceSeries = [120.4, 121.1, 120.8, 123.6, 124.2, 123.4, 125.9, 126.7, 125.8, 128.2, 129.1, 128.7];
const volumeSeries = [3, 4, 2, 5, 6, 3, 4, 5, 3, 6, 7, 4];

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const TRADING_MODE = (import.meta.env.VITE_TRADING_MODE || "live").toLowerCase();

const mapOrderStatusKey = (status) => {
  const normalized = (status || "").toLowerCase();
  if (normalized.includes("filled")) return "filled";
  if (normalized.includes("submit") || normalized.includes("open")) return "open";
  if (normalized.includes("pending")) return "queued";
  if (normalized.includes("cancel") || normalized.includes("reject")) return "error";
  return "open";
};

export default function App() {
  const [health, setHealth] = useState({ status: "unknown" });
  const [liveOrders, setLiveOrders] = useState([]);
  const [liveTrades, setLiveTrades] = useState([]);
  const [liveSettings, setLiveSettings] = useState(null);
  const [liveExecutions, setLiveExecutions] = useState([]);
  const [liveSignals, setLiveSignals] = useState([]);

  useEffect(() => {
    let isActive = true;
    const fetchJson = async (path) => {
      const response = await fetch(`${API_BASE}${path}`);
      if (!response.ok) {
        throw new Error(`Request failed: ${path}`);
      }
      return response.json();
    };

    const load = async () => {
      try {
        const [
          healthData,
          ordersData,
          tradesData,
          settingsData,
          executionsData,
          signalsData,
        ] = await Promise.all([
          fetchJson("/health"),
          fetchJson("/order-executor/orders"),
          fetchJson("/database/trades?limit=50&offset=0"),
          fetchJson("/database/settings/current"),
          fetchJson("/order-executor/executions"),
          fetchJson("/database/signals?limit=50&offset=0"),
        ]);

        if (!isActive) return;
        setHealth(healthData);
        setLiveOrders(Array.isArray(ordersData) ? ordersData : []);
        setLiveTrades(Array.isArray(tradesData) ? tradesData : []);
        setLiveSettings(settingsData || null);
        setLiveExecutions(Array.isArray(executionsData) ? executionsData : []);
        setLiveSignals(Array.isArray(signalsData) ? signalsData : []);
      } catch (error) {
        if (isActive) {
          setHealth({ status: "offline" });
        }
      }
    };

    load();
    const intervalId = setInterval(load, 15000);
    return () => {
      isActive = false;
      clearInterval(intervalId);
    };
  }, []);

  const isLive = TRADING_MODE === "live";
  const modeLabel = isLive ? "تداول مباشر" : "تداول تجريبي";
  const brokerLabel = isLive ? "IB Gateway (Live)" : "IB Gateway (Paper)";
  const apiStatusLabel = health?.status === "ok" ? "متصل" : "غير متصل";

  const ordersView = liveOrders.map((order, index) => {
    const action = (order.action || "").toLowerCase();
    return {
      id: order.order_id ? `#${order.order_id}` : `#IB-${index + 1}`,
      symbol: order.symbol || "--",
      side: action === "sell" ? "بيع" : "شراء",
      sideKey: action === "sell" ? "sell" : "buy",
      qty: order.quantity || 0,
      type: "سوق",
      status: order.status || "open",
      statusKey: mapOrderStatusKey(order.status),
    };
  });

  const openTrades = liveTrades.filter((trade) => trade.status === "open");
  const positionsView = openTrades.map((trade) => ({
    symbol: trade.symbol,
    qty: trade.qty,
    pnl: "+0.0%",
    entry: trade.entry_price,
    stop: trade.stop_loss || trade.entry_price,
    last: trade.entry_price,
  }));

  const strategyView = liveSettings
    ? [
        { label: "حد القفزة", value: `${(liveSettings.jump_threshold * 100).toFixed(1)}%` },
        { label: "وقف الخسارة", value: `${(liveSettings.stop_loss_pct * 100).toFixed(1)}%` },
        { label: "وقف متحرك", value: `${(liveSettings.trailing_pct * 100).toFixed(1)}%` },
        { label: "الصفقات القصوى", value: `${liveSettings.max_positions}` },
      ]
    : [];

  const signalsView = liveSignals.map((signal) => {
    const action = (signal.action || "").toLowerCase();
    return {
      time: signal.created_at ? new Date(signal.created_at).toLocaleTimeString("ar-EG", { hour: "2-digit", minute: "2-digit" }) : "--",
      symbol: signal.symbol || "--",
      action: action === "sell" ? "بيع" : action === "buy" ? "شراء" : "انتظار",
      actionKey: action || "hold",
      confidence: signal.confidence?.toFixed(2) || "0.00",
      note: signal.reason || "--",
    };
  });

  const executionView = liveExecutions.slice(0, 6).map((execution) => {
    const side = (execution.side || "").toLowerCase();
    return {
      time: execution.time || "--",
      text: `${side === "sell" ? "بيع" : "شراء"} · ${execution.symbol} @ ${execution.price}`,
      status: side === "sell" ? "error" : "success",
    };
  });

  const openPositionsCount = positionsView.length;
  const riskPercent = (entry, stop) => {
    if (!entry || !stop) return 0;
    return Math.min(Math.abs(((entry - stop) / entry) * 100), 15);
  };

  const makePoints = (values, width, height, padding) => {
    const max = Math.max(...values);
    const min = Math.min(...values);
    const range = max - min || 1;

    return values
      .map((value, index) => {
        const x = padding + (index / (values.length - 1)) * (width - padding * 2);
        const y = height - padding - ((value - min) / range) * (height - padding * 2);
        return `${x},${y}`;
      })
      .join(" ");
  };

  const chartWidth = 520;
  const chartHeight = 180;
  const chartPadding = 18;
  const performancePoints = makePoints(
    performanceSeries,
    chartWidth,
    chartHeight,
    chartPadding
  );
  const areaPoints = `${performancePoints} ${chartWidth - chartPadding},${
    chartHeight - chartPadding
  } ${chartPadding},${chartHeight - chartPadding}`;

  return (
    <div className="app">
      <header className="hero">
        <div className="hero__text">
          <p className="eyebrow">ذكاء تداول لحظي</p>
          <h1>
            KramCo AI
            <span>قفزات لحظية، مخاطر مضبوطة، وتنفيذ حاسم.</span>
          </h1>
          <div className="hero__badges">
            <span className="badge">محرك الذكاء v0.1</span>
            <span className="badge ghost">تجريبي</span>
            <span className="badge">زمن الاستجابة 132 ms</span>
          </div>
          <div className="hero__stats">
            <div>
              <span className="label">القيمة الكلية</span>
              <strong>$125,430</strong>
            </div>
            <div>
              <span className="label">أرباح اليوم</span>
              <strong className="positive">+$1,240</strong>
            </div>
            <div>
              <span className="label">صفقات مفتوحة</span>
              <strong>{openPositionsCount}</strong>
            </div>
          </div>
        </div>
        <div className="hero__card">
          <div className="status">
            <span className="status__dot" />
            KramCo نشطة · {modeLabel}
          </div>
          <div className="gauge">
            <div className="gauge__label">استخدام المخاطر</div>
            <div className="gauge__bar">
              <span style={{ width: "62%" }} />
            </div>
            <div className="gauge__meta">
              <span>{openPositionsCount} / 5 صفقات</span>
              <span>أقصى تراجع 2.8%</span>
            </div>
          </div>
          <div className="pills">
            <button type="button" className="pill active">
              بث الأسعار
            </button>
            <button type="button" className="pill">
              إيقاف المحرك
            </button>
            <button type="button" className="pill">
              تشديد الوقف
            </button>
          </div>
          <div className="hero__spark">
            <div className="spark__row">
              <span className="spark__label">الزخم</span>
              <div className="spark__bar">
                <span style={{ width: "78%" }} />
              </div>
            </div>
            <div className="spark__row">
              <span className="spark__label">التذبذب</span>
              <div className="spark__bar muted">
                <span style={{ width: "54%" }} />
              </div>
            </div>
          </div>
        </div>
      </header>

      <main className="grid">
        <section className="panel">
          <div className="panel__header">
            <h2>الصفقات المفتوحة</h2>
            <span className="chip">مباشر</span>
          </div>
          <div className="positions__summary">
            <div>
              <p className="label">التعرض الصافي</p>
              <strong>$42,780</strong>
            </div>
            <div>
              <p className="label">متوسط الربح/الخسارة</p>
              <strong className="positive">+1.2%</strong>
            </div>
          </div>
          <div className="positions">
            {positionsView.map((pos) => (
              <article key={pos.symbol} className="position">
                <div className="position__main">
                  <div className="position__title">
                    <h3>{pos.symbol}</h3>
                    <span className="tag">الكمية {pos.qty}</span>
                  </div>
                  <div className="meta-row">
                    <p>دخول ${pos.entry}</p>
                    <p>آخر ${pos.last}</p>
                    <p>وقف ${pos.stop}</p>
                  </div>
                  <div className="meter">
                    <span style={{ width: `${riskPercent(pos.entry, pos.stop)}%` }} />
                  </div>
                </div>
                <div className="position__side">
                  <span className={pos.pnl.startsWith("+") ? "positive" : "negative"}>
                    {pos.pnl}
                  </span>
                  <small>مخاطرة {riskPercent(pos.entry, pos.stop).toFixed(1)}%</small>
                </div>
              </article>
            ))}
            {positionsView.length === 0 && (
              <p className="empty">لا توجد صفقات مفتوحة حاليًا.</p>
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel__header">
            <h2>سجل الإشارات</h2>
            <span className="chip ghost">آلي</span>
          </div>
          <ul className="signals">
            {signalsView.map((sig) => (
              <li key={`${sig.time}-${sig.symbol}`} className="signal">
                <div className="signal__left">
                  <span className="time">{sig.time}</span>
                  <span className="symbol">{sig.symbol}</span>
                  <span className="note">{sig.note}</span>
                </div>
                <div className="signal__right">
                  <span className={`action ${sig.actionKey}`}>{sig.action}</span>
                  <span className="confidence">{sig.confidence}</span>
                </div>
              </li>
            ))}
            {signalsView.length === 0 && (
              <li className="signal empty">لا توجد إشارات مسجلة بعد.</li>
            )}
          </ul>
        </section>

        <section className="panel wide">
          <div className="panel__header">
            <h2>الأوامر</h2>
            <span className="chip">اليوم</span>
          </div>
          <div className="table">
            <div className="table__row table__head">
              <span>الأمر</span>
              <span>الرمز</span>
              <span>الاتجاه</span>
              <span>الكمية</span>
              <span>النوع</span>
              <span>الحالة</span>
            </div>
            {ordersView.map((order) => (
              <div key={order.id} className="table__row">
                <span>{order.id}</span>
                <span>{order.symbol}</span>
                <span className={`side ${order.sideKey}`}>{order.side}</span>
                <span>{order.qty}</span>
                <span>{order.type}</span>
                <span className={`chip ghost ${order.statusKey}`}>{order.status}</span>
              </div>
            ))}
            {ordersView.length === 0 && (
              <div className="table__row empty">
                <span>لا توجد أوامر مفتوحة.</span>
                <span />
                <span />
                <span />
                <span />
                <span />
              </div>
            )}
          </div>
          <div className="table__footer">
            <div>
              <p className="label">منفذ</p>
              <strong>7</strong>
            </div>
            <div>
              <p className="label">قيد الانتظار</p>
              <strong>2</strong>
            </div>
            <div>
              <p className="label">مرفوض</p>
              <strong>0</strong>
            </div>
          </div>
        </section>

        <section className="panel wide performance">
          <div className="panel__header">
            <h2>الأداء</h2>
            <div className="panel__actions">
              <span className="chip ghost">يوم</span>
              <span className="chip">أسبوع</span>
              <span className="chip ghost">شهر</span>
            </div>
          </div>
          <div className="performance__stats">
            <div>
              <p className="label">العائد الصافي</p>
              <strong className="positive">+4.3%</strong>
            </div>
            <div>
              <p className="label">نسبة شارب</p>
              <strong>1.82</strong>
            </div>
            <div>
              <p className="label">أقصى تراجع</p>
              <strong className="negative">-1.6%</strong>
            </div>
          </div>
          <div className="performance__chart">
            <svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} role="img">
              <defs>
                <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="rgba(244, 184, 96, 0.4)" />
                  <stop offset="100%" stopColor="rgba(244, 184, 96, 0)" />
                </linearGradient>
              </defs>
              <polygon points={areaPoints} fill="url(#area)" />
              <polyline className="chart__line" points={performancePoints} />
              <g className="chart__bars">
                {volumeSeries.map((value, index) => {
                  const barWidth = (chartWidth - chartPadding * 2) / volumeSeries.length;
                  const height = (value / Math.max(...volumeSeries)) * 40;
                  const x = chartPadding + index * barWidth + barWidth * 0.2;
                  const y = chartHeight - chartPadding - height;
                  return (
                    <rect
                      key={`bar-${index}`}
                      x={x}
                      y={y}
                      width={barWidth * 0.6}
                      height={height}
                      rx="4"
                    />
                  );
                })}
              </g>
            </svg>
          </div>
          <div className="performance__legend">
            <div>
              <span className="dot equity" />
              منحنى الرصيد
            </div>
            <div>
              <span className="dot volume" />
              نشاط التداول
            </div>
          </div>
        </section>

        <section className="panel">
          <div className="panel__header">
            <h2>إعدادات الاستراتيجية</h2>
            <span className="chip ghost">قابل للتعديل</span>
          </div>
          <div className="strategy__grid">
            {strategyView.map((metric) => (
              <div key={metric.label} className="metric-card">
                <p>{metric.label}</p>
                <strong>{metric.value}</strong>
              </div>
            ))}
            {strategyView.length === 0 && (
              <p className="empty">لم يتم ضبط إعدادات الاستراتيجية بعد.</p>
            )}
          </div>
          <form className="form">
            <label>
              حد القفزة
              <input type="number" defaultValue="0.02" step="0.01" />
              <small>إصدار إشارة عندما تتجاوز القفزة هذا الحد.</small>
            </label>
            <label>
              نسبة وقف الخسارة
              <input type="number" defaultValue="0.05" step="0.01" />
              <small>وقف ثابت لكل صفقة مفتوحة.</small>
            </label>
            <label>
              نسبة الوقف المتحرك
              <input type="number" defaultValue="0.03" step="0.01" />
              <small>تأمين الأرباح مع تقدم الزخم.</small>
            </label>
            <label>
              الحد الأقصى للصفقات
              <input type="number" defaultValue="5" />
              <small>تقييد عدد الصفقات لتقليل التعرض.</small>
            </label>
            <div className="form__actions">
              <button type="button" className="primary">
                تحديث الاستراتيجية
              </button>
              <button type="button" className="ghost">
                إعادة ضبط
              </button>
            </div>
          </form>
        </section>

        <section className="panel">
          <div className="panel__header">
            <h2>مراقبة التنفيذ</h2>
            <span className="chip">الوسيط</span>
          </div>
          <div className="execution">
            <div>
              <p>الوسيط</p>
              <strong>{brokerLabel}</strong>
              <small className="muted">{apiStatusLabel}</small>
            </div>
            <div>
              <p>زمن الاستجابة</p>
              <strong>132 ms</strong>
              <small className="positive">مستقر</small>
            </div>
            <div>
              <p>آخر تنفيذ</p>
              <strong>TSLA 09:17</strong>
              <small className="muted">$2,140 قيمة</small>
            </div>
          </div>
          <div className="execution__timeline">
            {executionView.map((entry) => (
              <div key={`${entry.time}-${entry.text}`} className={`timeline ${entry.status}`}>
                <span className="dot" />
                <div>
                  <p>{entry.text}</p>
                  <small>{entry.time}</small>
                </div>
              </div>
            ))}
            {executionView.length === 0 && (
              <div className="timeline empty">
                <span className="dot" />
                <div>
                  <p>لا توجد تنفيذات بعد.</p>
                  <small>---</small>
                </div>
              </div>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}
