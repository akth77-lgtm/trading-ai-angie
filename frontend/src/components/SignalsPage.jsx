import { useEffect, useState } from "react";

const WATCHLIST = ["AAPL", "TSLA", "MSFT"];

const toArabicAction = (action) => {
  if (action === "buy") return "شراء";
  if (action === "sell") return "بيع";
  return "انتظار";
};

const ConfidencePill = ({ value }) => {
  const pct = (value || 0) * 100;
  const bg = pct >= 75 ? "rgba(124,242,185,0.12)" : pct >= 40 ? "rgba(244,184,96,0.12)" : "rgba(255,255,255,0.06)";
  const color = pct >= 75 ? "var(--success)" : pct >= 40 ? "var(--warning)" : "var(--muted)";
  return (
    <span style={{ display: "inline-block", minWidth: "52px", padding: "3px 8px", borderRadius: "20px", fontSize: "12px", fontWeight: "600", backgroundColor: bg, color }}>
      {pct.toFixed(1)}%
    </span>
  );
};

const SignalTable = ({ rows, showDate = true }) => {
  const showIndicators = !showDate;
  const formatPercent = (value, digits = 2) => {
    if (value == null) return "—";
    const pct = Number(value) * 100;
    if (!Number.isFinite(pct)) return "—";
    return `${pct.toFixed(digits)}%`;
  };

  return (
    <div className="table-container">
      <table style={{ tableLayout: "fixed", width: "100%", textAlign: "center" }}>
        <colgroup>
          <col style={{ width: "10%" }} />
          <col style={{ width: "11%" }} />
          <col style={{ width: showDate ? "30%" : "30%" }} />
          <col style={{ width: "12%" }} />
          <col style={{ width: showIndicators ? "10%" : "11%" }} />
          {showIndicators && <col style={{ width: "9%" }} />}
          {showIndicators && <col style={{ width: "9%" }} />}
          {showIndicators && <col style={{ width: "9%" }} />}
          {showDate && <col style={{ width: "20%" }} />}
        </colgroup>
        <thead>
          <tr>
            <th style={{ textAlign: "center" }}>الرمز</th>
            <th style={{ textAlign: "center" }}>الإشارة</th>
            <th style={{ textAlign: "center" }}>السبب</th>
            <th style={{ textAlign: "center" }}>الثقة</th>
            <th style={{ textAlign: "center" }}>السعر</th>
            {showIndicators && <th style={{ textAlign: "center" }}>RSI</th>}
            {showIndicators && <th style={{ textAlign: "center" }}>ATR%</th>}
            {showIndicators && <th style={{ textAlign: "center" }}>التذبذب</th>}
            {showDate && <th style={{ textAlign: "center" }}>التاريخ</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((signal, idx) => (
            <tr key={idx}>
              <td style={{ fontWeight: "700", color: "var(--accent)", fontSize: "14px", textAlign: "center" }}>{signal.symbol}</td>
              <td style={{ textAlign: "center" }}>
                <span className={`badge ${signal.action === "buy" ? "success" : signal.action === "sell" ? "danger" : "ghost"}`}>
                  {toArabicAction(signal.action)}
                </span>
              </td>
              <td style={{ fontSize: "13px", color: "var(--muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", textAlign: "center" }}>
                {signal.reason || "—"}
              </td>
              <td style={{ textAlign: "center" }}><ConfidencePill value={signal.confidence} /></td>
              <td style={{ textAlign: "center", fontSize: "13px", color: "var(--accent-2)" }}>
                {signal.price != null ? `$${Number(signal.price).toFixed(2)}` : "—"}
              </td>
              {showIndicators && (
                <>
                  <td style={{ fontSize: "13px", color: "var(--text)", textAlign: "center" }}>
                    {signal.rsi != null ? Number(signal.rsi).toFixed(1) : "—"}
                  </td>
                  <td style={{ fontSize: "13px", color: "var(--text)", textAlign: "center" }}>
                    {formatPercent(signal.atr_pct)}
                  </td>
                  <td style={{ fontSize: "13px", color: "var(--text)", textAlign: "center" }}>
                    {formatPercent(signal.volatility_pct)}
                  </td>
                </>
              )}
              {showDate && (
                <td style={{ fontSize: "12px", color: "var(--muted)", whiteSpace: "nowrap", textAlign: "center" }}>
                  {signal.created_at ? new Date(signal.created_at).toLocaleString("ar-SA") : "—"}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

const SignalsPage = ({ apiBase }) => {
  const [signals, setSignals] = useState([]);
  const [loading, setLoading] = useState(true);

  const [scanResults, setScanResults] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState(null);
  const [scanTopN, setScanTopN] = useState(10);
  const [scanOnlyActionable, setScanOnlyActionable] = useState(true);

  useEffect(() => {
    const fetchSignals = async () => {
      try {
        const symbolsResponse = await fetch(`${apiBase}/market-data/symbols`);
        let symbols = WATCHLIST;
        if (symbolsResponse.ok) {
          const dbSymbols = await symbolsResponse.json();
          if (Array.isArray(dbSymbols) && dbSymbols.length > 0) {
            symbols = dbSymbols;
          }
        }

        // Refresh live snapshots, then generate strategy signals for watchlist symbols.
        await Promise.all(
          symbols.map(async (symbol) => {
            try {
              await fetch(`${apiBase}/market-data/live/${encodeURIComponent(symbol)}?save=true`);
              await fetch(`${apiBase}/angie-engine/signal`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ symbol, horizon: "intraday", lookback_points: 2 }),
              });
            } catch {
              // Ignore per-symbol failures to keep page responsive.
            }
          })
        );

        const response = await fetch(`${apiBase}/database/signals?limit=50&offset=0`);
        if (response.ok) {
          const data = await response.json();
          setSignals(Array.isArray(data) ? data : []);
        }
      } catch (error) {
        console.error("Failed to fetch signals:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchSignals();
    const interval = setInterval(fetchSignals, 5000);
    return () => clearInterval(interval);
  }, [apiBase]);

  const runMarketScan = async () => {
    setScanning(true);
    setScanError(null);
    setScanResults(null);
    try {
      const params = new URLSearchParams({
        top_n: scanTopN,
        only_actionable: scanOnlyActionable,
      });
      const res = await fetch(`${apiBase}/angie-engine/market-scan?${params}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setScanResults(data);
    } catch (err) {
      setScanError(err.message || "فشل المسح");
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">📡 إشارات التداول</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "32px" }}>الإشارات</h1>

      {/* ── Market Scanner ── */}
      <div className="card" style={{ marginBottom: "24px" }}>
        <div className="card-title">🔍 مسح السوق</div>
        <div className="card-subtitle" style={{ marginBottom: "20px" }}>
          يمسح ~80 سهماً أمريكياً بالتوازي ويُرجع الأعلى ثقةً حسب استراتيجية الإشارة الحالية.
        </div>

        <div style={{ display: "flex", gap: "16px", flexWrap: "wrap", alignItems: "flex-end", marginBottom: "20px" }}>
          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>عدد النتائج</div>
            <select
              value={scanTopN}
              onChange={(e) => setScanTopN(Number(e.target.value))}
              style={{ padding: "9px 12px", backgroundColor: "rgba(255,255,255,0.05)", border: "1px solid var(--border)", color: "white", borderRadius: "8px" }}
            >
              {[5, 10, 15, 20].map((n) => <option key={n} value={n}>أعلى {n}</option>)}
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>نوع الإشارة</div>
            <select
              value={scanOnlyActionable ? "actionable" : "all"}
              onChange={(e) => setScanOnlyActionable(e.target.value === "actionable")}
              style={{ padding: "9px 12px", backgroundColor: "rgba(255,255,255,0.05)", border: "1px solid var(--border)", color: "white", borderRadius: "8px" }}
            >
              <option value="actionable">شراء / بيع فقط</option>
              <option value="all">جميع الإشارات</option>
            </select>
          </div>

          <button
            className="btn btn-primary"
            onClick={runMarketScan}
            disabled={scanning}
            style={{ minWidth: "140px" }}
          >
            {scanning ? "⏳ جارٍ المسح..." : "🔍 ابدأ المسح"}
          </button>
        </div>

        {scanError && (
          <div style={{ color: "var(--danger)", fontSize: "13px", marginBottom: "12px" }}>
            ⚠️ {scanError}
          </div>
        )}

        {scanning && (
          <div style={{ textAlign: "center", padding: "40px", color: "var(--muted)" }}>
            <div className="pulse" style={{ fontSize: "28px", marginBottom: "12px" }}>⏳</div>
            <div style={{ fontSize: "13px" }}>يتم جلب بيانات ~80 سهم من IBKR… قد يستغرق 30-60 ثانية</div>
          </div>
        )}

        {scanResults && !scanning && (
          <>
            <div style={{ display: "flex", gap: "20px", marginBottom: "16px", flexWrap: "wrap" }}>
              <span style={{ fontSize: "13px", color: "var(--muted)" }}>
                تم مسح <strong style={{ color: "var(--text)" }}>{scanResults.scanned}</strong> سهم
              </span>
              <span style={{ fontSize: "13px", color: "var(--muted)" }}>
                إشارات نشطة <strong style={{ color: "var(--success)" }}>{scanResults.results.length}</strong>
              </span>
              {scanResults.errors > 0 && (
                <span style={{ fontSize: "13px", color: "var(--warning)" }}>
                  ⚠️ {scanResults.errors} سهم بدون بيانات
                </span>
              )}
            </div>
            {scanResults.results.length > 0
              ? <SignalTable rows={scanResults.results} showDate={false} />
              : <div style={{ textAlign: "center", padding: "32px", color: "var(--muted)", fontSize: "14px" }}>لا توجد إشارات تلبي المعايير الحالية</div>
            }
          </>
        )}
      </div>

      {/* ── Active Signals ── */}
      <div className="card">
        <div className="card-title">🎯 إشارات نشطة</div>

        {loading ? (
          <div style={{ textAlign: "center", padding: "48px" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : signals.length > 0 ? (
          <SignalTable rows={signals} showDate={true} />
        ) : (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <p>لا توجد إشارات حالياً</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default SignalsPage;
