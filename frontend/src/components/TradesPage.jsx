import { useCallback, useEffect, useState } from "react";

const isClosedTrade = (trade) => trade?.status === "closed" && trade?.closed_at && trade?.exit_price !== null;
const isOpenTrade = (trade) => String(trade?.status || "").toLowerCase() === "open";
const calculateTradePnl = (trade) => ((trade?.exit_price || 0) - (trade?.entry_price || 0)) * (trade?.qty || 0);
const getTradeSourceLabel = (source) => (String(source || "").toLowerCase() === "ibkr" ? "IBKR Sync" : "System");
const getTradeSourceBadge = (source) => (String(source || "").toLowerCase() === "ibkr" ? "warning" : "ghost");
const formatTrailingStopPct = (value) => {
  const numeric = Number(value);
  if (!Number.isFinite(numeric) || numeric <= 0) {
    return "-";
  }
  return `${numeric.toFixed(2)}%`;
};

const getLivePriceAndStyle = (trade, livePrices) => {
  const symbol = String(trade?.symbol || "").trim().toUpperCase();
  const price = livePrices[symbol];
  if (typeof price !== "number") {
    return { label: "-", style: { color: "var(--muted)" } };
  }

  const entry = trade?.entry_price;
  if (typeof entry !== "number") {
    return { label: `$${price.toFixed(4)}`, style: { color: "var(--muted)" } };
  }

  const side = String(trade?.side || "").toLowerCase();
  const diff = side === "sell" ? entry - price : price - entry;

  let color = "var(--muted)";
  if (diff > 0) {
    color = "var(--success)";
  } else if (diff < 0) {
    color = "var(--danger)";
  }

  return {
    label: `$${price.toFixed(4)}`,
    style: { color, fontWeight: 600 },
  };
};

const TradesPage = ({ apiBase = "http://localhost:8000" }) => {
  const [trades, setTrades] = useState([]);
  const [livePrices, setLivePrices] = useState({});
  const [executions, setExecutions] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [closingTradeId, setClosingTradeId] = useState(null);
  const [actionMessage, setActionMessage] = useState(null);
  const [stats, setStats] = useState({
    totalTrades: 0,
    winRate: 0,
    totalPnL: 0,
  });
  const [brokerStats, setBrokerStats] = useState({
    pendingOrders: 0,
    executions: 0,
    totalExecutionValue: 0,
  });

  const fetchTrades = useCallback(async () => {
    try {
      const [summaryResp, dbResp, execResp, ordersResp] = await Promise.all([
        fetch(`${apiBase}/database/trades/summary`),
        fetch(`${apiBase}/database/trades?limit=100&offset=0`),
        fetch(`${apiBase}/order-executor/executions`),
        fetch(`${apiBase}/order-executor/orders`),
      ]);

      const summaryData = summaryResp.ok ? await summaryResp.json() : null;
      const dbData = dbResp.ok ? await dbResp.json() : [];
      const execData = execResp.ok ? await execResp.json() : [];
      const ordersData = ordersResp.ok ? await ordersResp.json() : [];

      const dbTrades = Array.isArray(dbData) ? dbData : [];
      const ibExecutions = Array.isArray(execData) ? execData : [];
      const ibOrders = Array.isArray(ordersData) ? ordersData : [];

      const normalizedExecutions = ibExecutions
        .map((execution) => ({
          ...execution,
          quantity: Number(execution.quantity || 0),
          price: Number(execution.price || 0),
        }))
        .sort((left, right) => String(right.time || "").localeCompare(String(left.time || "")));

      const normalizedOrders = ibOrders.map((order) => ({
        ...order,
        quantity: Number(order.quantity || 0),
      }));

      setTrades(dbTrades);

      // جلب أسعار السوق الحالية للرموز المفتوحة
      const symbols = Array.from(new Set(dbTrades.map((t) => String(t.symbol || "").trim().toUpperCase()).filter(Boolean)));
      if (symbols.length > 0) {
        const priceEntries = await Promise.all(
          symbols.map(async (symbol) => {
            try {
              const resp = await fetch(`${apiBase}/market-data/live/${symbol}?save=false`);
              if (!resp.ok) return [symbol, null];
              const data = await resp.json();
              const price = Number(data?.price ?? null);
              return [symbol, Number.isFinite(price) ? price : null];
            } catch {
              return [symbol, null];
            }
          }),
        );
        const nextPrices = {};
        for (const [symbol, price] of priceEntries) {
          nextPrices[symbol] = price;
        }
        setLivePrices(nextPrices);
      } else {
        setLivePrices({});
      }
      setExecutions(normalizedExecutions);
      setOrders(normalizedOrders);

      setStats({
        totalTrades: Number(summaryData?.total_trades || 0),
        winRate: Number(summaryData?.win_rate || 0),
        totalPnL: Number(summaryData?.profit_loss || 0),
      });

      setBrokerStats({
        pendingOrders: normalizedOrders.length,
        executions: normalizedExecutions.length,
        totalExecutionValue: normalizedExecutions.reduce(
          (sum, execution) => sum + (execution.price * execution.quantity || 0),
          0,
        ),
      });
    } catch (error) {
      console.error("Failed to fetch trades:", error);
    } finally {
      setLoading(false);
    }
  }, [apiBase]);

  const handleManualClose = useCallback(async (trade) => {
    if (!trade?.id || !isOpenTrade(trade)) {
      return;
    }

    setClosingTradeId(trade.id);
    setActionMessage(null);

    try {
      const normalizedSymbol = String(trade.symbol || "").trim().toUpperCase();
      const numericQty = Math.max(1, Math.floor(Number(trade.qty || 0)));
      if (!normalizedSymbol || !Number.isFinite(numericQty) || numericQty <= 0) {
        throw new Error("لا يمكن تنفيذ بيع يدوي بسبب بيانات صفقة غير صالحة.");
      }

      const closeSide = String(trade.side || "").toLowerCase() === "sell" ? "buy" : "sell";
      const closePriceCandidate = Number(livePrices[normalizedSymbol]);
      const closePrice = Number.isFinite(closePriceCandidate) ? closePriceCandidate : Number(trade.entry_price || 0);

      const orderResp = await fetch(`${apiBase}/order-executor/order`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          symbol: normalizedSymbol,
          side: closeSide,
          quantity: numericQty,
          order_type: "market",
          time_in_force: "day",
        }),
      });

      const orderData = await orderResp.json().catch(() => ({}));
      if (!orderResp.ok) {
        throw new Error(orderData?.detail || orderData?.message || `HTTP ${orderResp.status}`);
      }

      const patchResp = await fetch(`${apiBase}/database/trades/${trade.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          status: "closed",
          exit_price: Number.isFinite(closePrice) && closePrice > 0 ? closePrice : null,
          closed_at: new Date().toISOString(),
        }),
      });

      const patchData = await patchResp.json().catch(() => ({}));
      if (!patchResp.ok) {
        throw new Error(patchData?.detail || patchData?.message || `HTTP ${patchResp.status}`);
      }

      setActionMessage({
        tone: "success",
        text: `تم تنفيذ إغلاق يدوي للصفقة ${normalizedSymbol} بنجاح.`,
      });

      await fetchTrades();
    } catch (error) {
      setActionMessage({
        tone: "danger",
        text: String(error?.message || "فشل تنفيذ الإغلاق اليدوي للصفقة."),
      });
    } finally {
      setClosingTradeId(null);
    }
  }, [apiBase, fetchTrades, livePrices]);

  useEffect(() => {

    fetchTrades();
    const interval = setInterval(fetchTrades, 5000);
    return () => clearInterval(interval);
  }, [fetchTrades]);

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">💼 سجل الصفقات</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "32px" }}>الصفقات</h1>

      <div className="card-grid">
        <div className="card">
          <div className="card-subtitle">إجمالي الصفقات المسجلة</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--accent)", marginTop: "8px" }}>
            {stats.totalTrades}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">معدل الفوز</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--success)", marginTop: "8px" }}>
            {stats.winRate.toFixed(1)}%
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">إجمالي الربح/الخسارة المحققة</div>
          <div
            style={{
              fontSize: "40px",
              fontWeight: "700",
              color: stats.totalPnL >= 0 ? "var(--success)" : "var(--danger)",
              marginTop: "8px",
            }}
          >
            ${stats.totalPnL.toFixed(2)}
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "24px" }}>
        <div className="card-title">📡 نشاط الوسيط الحي</div>
        <div className="card-grid" style={{ marginBottom: 0 }}>
          <div className="metric">
            <div className="metric-label">الأوامر المعلقة</div>
            <div className="metric-value" style={{ color: "var(--warning)" }}>{brokerStats.pendingOrders}</div>
          </div>
          <div className="metric">
            <div className="metric-label">التنفيذات الفعلية</div>
            <div className="metric-value" style={{ color: "var(--accent-2)" }}>{brokerStats.executions}</div>
          </div>
          <div className="metric">
            <div className="metric-label">القيمة الإجمالية للتنفيذات</div>
            <div className="metric-value" style={{ color: "var(--success)" }}>${brokerStats.totalExecutionValue.toFixed(2)}</div>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">📊 الصفقات المسجلة</div>

        {actionMessage && (
          <div
            className={`badge ${actionMessage.tone === "success" ? "success" : "danger"}`}
            style={{ marginTop: "12px", marginBottom: "16px", textTransform: "none", letterSpacing: 0, fontSize: "12px" }}
          >
            {actionMessage.text}
          </div>
        )}

        {loading ? (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : trades.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>النوع</th>
                  <th>المصدر</th>
                  <th>الكمية</th>
                  <th>سعر الدخول</th>
                  <th>سعر السوق الآن</th>
                  <th>التريلينغ الحالي</th>
                  <th>سعر الخروج</th>
                  <th>الربح/الخسارة</th>
                  <th>تدخل يدوي</th>
                </tr>
              </thead>
              <tbody>
                {trades.map((trade, idx) => (
                  <tr key={idx}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>{trade.symbol}</td>
                    <td>{trade.side === "buy" ? "شراء" : "بيع"}</td>
                    <td>
                      <span className={`badge ${getTradeSourceBadge(trade.source)}`}>
                        {getTradeSourceLabel(trade.source)}
                      </span>
                    </td>
                    <td>{trade.qty}</td>
                    <td>${Number(trade.entry_price || 0).toFixed(4)}</td>
                    {(() => {
                      const { label, style } = getLivePriceAndStyle(trade, livePrices);
                      return <td style={style}>{label}</td>;
                    })()}
                    <td>
                      {formatTrailingStopPct(trade.trailing_stop) === "-" ? (
                        "-"
                      ) : (
                        <span className="badge warning">{formatTrailingStopPct(trade.trailing_stop)}</span>
                      )}
                    </td>
                    <td>{typeof trade.exit_price === "number" ? `$${trade.exit_price.toFixed(4)}` : "-"}</td>
                    <td
                      style={{
                        color: !isClosedTrade(trade)
                          ? "var(--muted)"
                          : calculateTradePnl(trade) >= 0
                            ? "var(--success)"
                            : "var(--danger)",
                        fontWeight: "600",
                      }}
                    >
                      {isClosedTrade(trade) ? `$${calculateTradePnl(trade).toFixed(2)}` : "-"}
                    </td>
                    <td>
                      {isOpenTrade(trade) ? (
                        <button
                          className="btn btn-small"
                          type="button"
                          onClick={() => handleManualClose(trade)}
                          disabled={closingTradeId === trade.id}
                          style={{
                            background: "rgba(255, 122, 143, 0.18)",
                            color: "var(--danger)",
                            border: "1px solid rgba(255, 122, 143, 0.4)",
                            opacity: closingTradeId === trade.id ? 0.6 : 1,
                            cursor: closingTradeId === trade.id ? "not-allowed" : "pointer",
                          }}
                        >
                          {closingTradeId === trade.id ? "جارٍ التنفيذ..." : "بيع المركز"}
                        </button>
                      ) : (
                        <span className="badge ghost">مغلق</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <p>لا توجد صفقات مسجلة في قاعدة البيانات</p>
          </div>
        )}
      </div>

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">⚡ نشاط IBKR المباشر</div>

        {loading ? (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : executions.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>النوع</th>
                  <th>الكمية</th>
                  <th>السعر</th>
                  <th>الوقت</th>
                  <th>Execution ID</th>
                </tr>
              </thead>
              <tbody>
                {executions.map((exe, idx) => (
                  <tr key={`${exe.exec_id}-${idx}`}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>{exe.symbol}</td>
                    <td>
                      <span className={`badge ${exe.side === "BUY" ? "success" : "danger"}`}>
                        {exe.side === "BUY" ? "شراء" : "بيع"}
                      </span>
                    </td>
                    <td>{exe.quantity}</td>
                    <td>${Number(exe.price || 0).toFixed(2)}</td>
                    <td>{exe.time ? new Date(exe.time).toLocaleString() : "-"}</td>
                    <td style={{ fontFamily: "monospace", fontSize: "12px", color: "var(--muted)" }}>
                      {exe.exec_id || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : orders.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>النوع</th>
                  <th>الكمية</th>
                  <th>الحالة</th>
                  <th>رقم الوسيط</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order, idx) => (
                  <tr key={`${order.broker_order_id || order.order_id || idx}-${idx}`}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>{order.symbol}</td>
                    <td>
                      <span className={`badge ${order.action === "BUY" ? "success" : "danger"}`}>
                        {order.action === "BUY" ? "شراء" : "بيع"}
                      </span>
                    </td>
                    <td>{Number(order.quantity || 0).toFixed(2)}</td>
                    <td><span className="badge warning">{order.status || "Pending"}</span></td>
                    <td style={{ fontFamily: "monospace", fontSize: "12px", color: "var(--muted)" }}>
                      {order.broker_order_id || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            <p>لا توجد تنفيذات أو أوامر معلقة</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default TradesPage;
