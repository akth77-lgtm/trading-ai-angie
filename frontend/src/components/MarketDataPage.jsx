import { useEffect, useRef, useState } from "react";

const DEFAULT_WATCHLIST = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN", "META", "GOOGL"];
const REFRESH_INTERVAL_MS = 30000;
const MAX_SYMBOLS_PER_CYCLE = 12;

const resolveCompanyName = async (apiBase, symbol, fallback, cache = {}) => {
  const normalized = String(symbol || "").trim().toUpperCase();
  if (cache[normalized]) {
    return cache[normalized];
  }
  try {
    const companyResp = await fetch(
      `${apiBase}/market-data/company/${encodeURIComponent(normalized)}`
    );
    if (companyResp.ok) {
      const companyData = await companyResp.json();
      const resolved = companyData.name || fallback;
      cache[normalized] = resolved;
      return resolved;
    }
  } catch {
    // Keep fallback if company lookup fails.
  }
  cache[normalized] = fallback;
  return fallback;
};

const fetchQuote = async (apiBase, symbol, companyCache = {}) => {
  const normalized = String(symbol || "").trim().toUpperCase();
  if (!normalized) {
    throw new Error("أدخل رمز السهم أولاً");
  }

  const response = await fetch(
    `${apiBase}/market-data/live/${encodeURIComponent(normalized)}?save=false`
  );
  if (response.ok) {
    const payload = await response.json();
    const companyName = await resolveCompanyName(apiBase, normalized, payload.symbol, companyCache);
    return {
      symbol: payload.symbol,
      company_name: companyName,
      current_price: payload.price,
      source: payload.source,
      timestamp: payload.timestamp,
    };
  }

  const snapshotResponse = await fetch(
    `${apiBase}/market-data/snapshot/${encodeURIComponent(normalized)}`
  );
  if (!snapshotResponse.ok) {
    throw new Error("تعذر جلب بيانات هذا السهم");
  }
  const snapshot = await snapshotResponse.json();
  const companyName = await resolveCompanyName(apiBase, normalized, snapshot.symbol, companyCache);
  return {
    symbol: snapshot.symbol,
    company_name: companyName,
    current_price: snapshot.price,
    source: "snapshot",
    timestamp: snapshot.timestamp,
  };
};

const MarketDataPage = ({ apiBase }) => {
  const [marketData, setMarketData] = useState([]);
  const [mostActiveSymbols, setMostActiveSymbols] = useState([]);
  const [activityBySymbol, setActivityBySymbol] = useState({});
  const [shariaSymbols, setShariaSymbols] = useState([]);
  const companyCacheRef = useRef({});
  const [loading, setLoading] = useState(true);
  const [searchSymbol, setSearchSymbol] = useState("");
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [searchResult, setSearchResult] = useState(null);

  useEffect(() => {
    const fetchMarketData = async () => {
      try {
        const response = await fetch(`${apiBase}/market-data/dashboard?limit=${MAX_SYMBOLS_PER_CYCLE}&save=false`);
        if (!response.ok) {
          throw new Error("Failed to load dashboard quotes");
        }

        const rows = await response.json();
        if (!Array.isArray(rows)) {
          setMarketData([]);
          setMostActiveSymbols([]);
          setActivityBySymbol({});
          setShariaSymbols([]);
          return;
        }

        const normalizedRows = rows.map((row) => ({
          symbol: String(row?.symbol || "").trim().toUpperCase(),
          company_name: String(row?.company_name || row?.symbol || "").trim() || String(row?.symbol || "").trim().toUpperCase(),
          current_price: Number(row?.current_price || 0),
          source: row?.source || "-",
          timestamp: row?.timestamp,
          activity_pct: Number(row?.activity_pct || 0),
          is_most_active: Boolean(row?.is_most_active),
          is_sharia: Boolean(row?.is_sharia),
        })).filter((row) => row.symbol);

        setMarketData(normalizedRows);

        const activityMap = normalizedRows.reduce((acc, row) => {
          acc[row.symbol] = row.activity_pct;
          return acc;
        }, {});
        setActivityBySymbol(activityMap);
        setMostActiveSymbols(normalizedRows.filter((row) => row.is_most_active).map((row) => row.symbol));
        setShariaSymbols(normalizedRows.filter((row) => row.is_sharia).map((row) => row.symbol));
      } catch (error) {
        console.error("Failed to fetch market data:", error);
        setMarketData([]);
      } finally {
        setLoading(false);
      }
    };

    fetchMarketData();
    const interval = setInterval(fetchMarketData, REFRESH_INTERVAL_MS);
    return () => clearInterval(interval);
  }, [apiBase]);

  const handleSearch = async () => {
    setSearchLoading(true);
    setSearchError("");
    try {
      const localCompanyCache = companyCacheRef.current;
      const quote = await fetchQuote(apiBase, searchSymbol, localCompanyCache);
      setSearchResult(quote);
    } catch (error) {
      setSearchResult(null);
      setSearchError(error.message || "فشل البحث عن السهم");
    } finally {
      setSearchLoading(false);
    }
  };

  const getActivityPercent = (symbol) => {
    const normalized = String(symbol || "").toUpperCase();
    return Number(activityBySymbol[normalized] || 0);
  };

  const isShariaSymbol = (symbol) => {
    const normalized = String(symbol || "").toUpperCase();
    return shariaSymbols.includes(normalized);
  };

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">📊 أسعار السوق</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "32px" }}>بيانات السوق</h1>

      <div className="card" style={{ marginBottom: "24px" }}>
        <div className="card-title">🔎 البحث عن سهم</div>
        <div className="card-subtitle" style={{ marginBottom: "16px" }}>
          اكتب رمز السهم مثل `AAPL` أو `NVDA` لجلب السعر الحالي مباشرة.
        </div>

        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "center" }}>
          <input
            type="text"
            value={searchSymbol}
            onChange={(event) => setSearchSymbol(event.target.value.toUpperCase())}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !searchLoading) {
                handleSearch();
              }
            }}
            placeholder="مثال: AMD"
            style={{
              minWidth: "220px",
              padding: "10px 12px",
              backgroundColor: "rgba(255, 255, 255, 0.05)",
              border: "1px solid var(--border)",
              color: "white",
              borderRadius: "10px",
            }}
          />
          <button className="btn btn-primary" onClick={handleSearch} disabled={searchLoading}>
            {searchLoading ? "⏳ جارٍ البحث..." : "بحث"}
          </button>
        </div>

        {searchError && (
          <div style={{ marginTop: "12px", color: "var(--danger)", fontSize: "13px" }}>
            {searchError}
          </div>
        )}

        {searchResult && (
          <div
            style={{
              marginTop: "18px",
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: "12px",
            }}
          >
            <div className="metric">
              <div className="metric-label">الرمز</div>
              <div className="metric-value" style={{ color: "var(--accent)", fontSize: "24px" }}>
                {searchResult.symbol}
                {isShariaSymbol(searchResult.symbol) && (
                  <span style={{ color: "var(--success)", marginInlineStart: "8px" }}>☽</span>
                )}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">اسم الشركة</div>
              <div className="metric-value" style={{ fontSize: "18px" }}>
                {searchResult.company_name || searchResult.symbol}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">السعر الحالي</div>
              <div className="metric-value" style={{ fontSize: "24px", color: "var(--success)" }}>
                ${Number(searchResult.current_price || 0).toFixed(2)}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">المصدر</div>
              <div className="metric-value" style={{ fontSize: "18px", color: "var(--accent-2)" }}>
                {searchResult.source || "-"}
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-title">💹 الأسعار الحالية</div>

        {loading ? (
          <div style={{ textAlign: "center", padding: "48px" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : marketData.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>نسبة النشاط</th>
                  <th>اسم الشركة</th>
                  <th>السعر الحالي</th>
                  <th>المصدر</th>
                  <th>الوقت</th>
                </tr>
              </thead>
              <tbody>
                {marketData.map((item, idx) => (
                  <tr key={idx}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>
                      {mostActiveSymbols.includes(item.symbol) ? `🔥 ${item.symbol}` : item.symbol}
                      {isShariaSymbol(item.symbol) && (
                        <span style={{ color: "var(--success)", marginInlineStart: "8px" }}>☽</span>
                      )}
                    </td>
                    <td style={{ fontWeight: "600", color: getActivityPercent(item.symbol) >= 60 ? "var(--success)" : "var(--muted)" }}>
                      {getActivityPercent(item.symbol)}%
                    </td>
                    <td>
                      {item.company_name || item.symbol}
                    </td>
                    <td style={{ fontSize: "16px", fontWeight: "600" }}>
                      ${item.current_price?.toFixed(2)}
                    </td>
                    <td style={{ color: "var(--success)", textTransform: "uppercase" }}>
                      {item.source || "-"}
                    </td>
                    <td style={{ fontSize: "12px", color: "var(--muted)" }}>
                      {item.timestamp ? new Date(item.timestamp).toLocaleTimeString("ar-SA") : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <p>لا توجد بيانات سوق</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default MarketDataPage;
