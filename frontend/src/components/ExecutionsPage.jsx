import { useEffect, useState } from "react";

const normalizeSide = (value) => String(value || "").toUpperCase();
const oppositeSide = (value) => (normalizeSide(value) === "BUY" ? "SELL" : "BUY");

const formatPnlDelta = (value) => {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return "";
  const absValue = Math.abs(numeric);
  const fractionDigits = absValue > 0 && absValue < 0.01 ? 4 : 2;
  const sign = numeric >= 0 ? "+" : "";
  return `${sign}$${numeric.toFixed(fractionDigits)}`;
};

const annotateSellOutcomes = (rows) => {
  const inventoryBySymbol = new Map();
  const ordered = [...rows].sort((left, right) => String(left.time || "").localeCompare(String(right.time || "")));

  const annotated = ordered.map((row) => {
    const side = normalizeSide(row.side);
    const symbol = String(row.symbol || "").toUpperCase();
    const quantity = Math.max(Number(row.quantity || 0), 0);
    const price = Number(row.price || 0);
    const inventory = inventoryBySymbol.get(symbol) || { qty: 0, cost: 0 };

    if (side === "BUY" && quantity > 0 && price > 0) {
      inventory.qty += quantity;
      inventory.cost += quantity * price;
      inventoryBySymbol.set(symbol, inventory);
      return { ...row, avgCost: price, pnlDelta: null, pnlPct: null, pnlState: "na" };
    }

    if (side === "SELL" && quantity > 0 && price > 0) {
      const avgCost = inventory.qty > 0 ? inventory.cost / inventory.qty : 0;
      const matchedQty = Math.min(quantity, inventory.qty);
      const pnlDelta = matchedQty > 0 && avgCost > 0 ? (price - avgCost) * matchedQty : null;
      const pnlPct = matchedQty > 0 && avgCost > 0 ? ((price - avgCost) / avgCost) * 100 : null;

      if (matchedQty > 0) {
        inventory.qty -= matchedQty;
        inventory.cost -= avgCost * matchedQty;
        if (inventory.qty <= 0.000001) {
          inventory.qty = 0;
          inventory.cost = 0;
        }
        inventoryBySymbol.set(symbol, inventory);
      }

      let pnlState = "na";
      if (pnlDelta !== null) {
        if (pnlDelta > 0.000001) pnlState = "profit";
        else if (pnlDelta < -0.000001) pnlState = "loss";
        else pnlState = "flat";
      }

      return { ...row, avgCost, pnlDelta, pnlPct, pnlState };
    }

    return { ...row, avgCost: null, pnlDelta: null, pnlPct: null, pnlState: "na" };
  });

  return annotated.sort((left, right) => String(right.time || "").localeCompare(String(left.time || "")));
};

const ExecutionsPage = ({ apiBase }) => {
  const [executions, setExecutions] = useState([]);
  const [openOrders, setOpenOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [symbolFilter, setSymbolFilter] = useState("");
  const [stats, setStats] = useState({
    totalExecutions: 0,
    buyCount: 0,
    sellCount: 0,
    totalValue: 0,
    totalProfit: 0,
    totalLoss: 0,
    netAfterLoss: 0,
    pendingOrders: 0,
    pendingBuyCount: 0,
    pendingSellCount: 0,
    pendingQuantity: 0,
  });

  useEffect(() => {
    const fetchExecutions = async () => {
      try {
        const [executionsResponse, ordersResponse, tradesResponse] = await Promise.all([
          fetch(`${apiBase}/order-executor/executions`),
          fetch(`${apiBase}/order-executor/orders`),
          fetch(`${apiBase}/database/trades?limit=200&offset=0`),
        ]);

        const executionData = executionsResponse.ok ? await executionsResponse.json() : [];
        const ordersData = ordersResponse.ok ? await ordersResponse.json() : [];
        const tradesData = tradesResponse.ok ? await tradesResponse.json() : [];

        const exeArray = Array.isArray(executionData) ? executionData : [];
        const ordersArray = Array.isArray(ordersData) ? ordersData : [];

        let normalizedExecutions = exeArray
          .map((execution) => ({
            ...execution,
            side: normalizeSide(execution.side),
            quantity: Math.max(Math.floor(Number(execution.quantity ?? execution.shares ?? execution.filled_qty ?? 0)), 0),
            price: Number(execution.price ?? execution.avg_price ?? 0),
            source: execution.source || "ibkr",
          }));

        const tradesArray = Array.isArray(tradesData) ? tradesData : [];
        if (normalizedExecutions.length === 0 && tradesArray.length > 0) {
          normalizedExecutions = tradesArray.flatMap((trade) => {
            const side = normalizeSide(trade.side);
            const quantity = Math.max(Math.floor(Number(trade.qty || 0)), 0);
            const entryRow = {
              exec_id: trade.entry_execution_id || `TRADE-${trade.id}-ENTRY`,
              order_id: trade.id,
              broker_order_id: trade.broker_order_id || null,
              symbol: trade.symbol,
              side,
              quantity,
              price: Number(trade.entry_price || 0),
              time: trade.created_at,
              source: trade.source || "system",
            };

            if (trade.status !== "closed" || trade.exit_price === null || trade.closed_at === null) {
              return [entryRow];
            }

            const exitRow = {
              exec_id: trade.exit_execution_id || `TRADE-${trade.id}-EXIT`,
              order_id: trade.id,
              broker_order_id: trade.broker_order_id || null,
              symbol: trade.symbol,
              side: oppositeSide(side),
              quantity,
              price: Number(trade.exit_price || 0),
              time: trade.closed_at,
              source: trade.source || "system",
            };

            return [entryRow, exitRow];
          });
        }

        normalizedExecutions = annotateSellOutcomes(normalizedExecutions);

        const normalizedOrders = ordersArray.map((order) => ({
          ...order,
          quantity: Math.max(Math.floor(Number(order.quantity || 0)), 0),
        }));

        setExecutions(normalizedExecutions);
        setOpenOrders(normalizedOrders);

        const buys = normalizedExecutions.filter((e) => normalizeSide(e.side) === "BUY");
        const sells = normalizedExecutions.filter((e) => normalizeSide(e.side) === "SELL");
        const total = normalizedExecutions.reduce((sum, e) => sum + (e.price * e.quantity || 0), 0);
        const totalProfit = normalizedExecutions.reduce((sum, e) => {
          const pnl = Number(e.pnlDelta);
          if (Number.isFinite(pnl) && pnl > 0) {
            return sum + pnl;
          }
          return sum;
        }, 0);
        const totalLoss = normalizedExecutions.reduce((sum, e) => {
          const pnl = Number(e.pnlDelta);
          if (Number.isFinite(pnl) && pnl < 0) {
            return sum + Math.abs(pnl);
          }
          return sum;
        }, 0);
        const netAfterLoss = total + totalProfit - totalLoss;

        const pendingBuys = normalizedOrders.filter((o) => o.action === "BUY");
        const pendingSells = normalizedOrders.filter((o) => o.action === "SELL");
        const pendingQuantity = normalizedOrders.reduce((sum, order) => sum + (order.quantity || 0), 0);

        setStats({
          totalExecutions: normalizedExecutions.length,
          buyCount: buys.length,
          sellCount: sells.length,
          totalValue: total,
          totalProfit,
          totalLoss,
          netAfterLoss,
          pendingOrders: normalizedOrders.length,
          pendingBuyCount: pendingBuys.length,
          pendingSellCount: pendingSells.length,
          pendingQuantity,
        });
      } catch (error) {
        console.error("Failed to fetch executions:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchExecutions();
    const interval = setInterval(fetchExecutions, 5000);
    return () => clearInterval(interval);
  }, [apiBase]);

  const normalizedSymbolFilter = String(symbolFilter || "").trim().toUpperCase();
  const filteredExecutions = normalizedSymbolFilter
    ? executions.filter((exe) => String(exe.symbol || "").toUpperCase().includes(normalizedSymbolFilter))
    : executions;
  const filteredOpenOrders = normalizedSymbolFilter
    ? openOrders.filter((order) => String(order.symbol || "").toUpperCase().includes(normalizedSymbolFilter))
    : openOrders;

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">⚡ سجل التنفيذات</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "32px" }}>التنفيذات</h1>

      {stats.totalExecutions === 0 && stats.pendingOrders > 0 && !loading && (
        <div
          className="card"
          style={{
            marginBottom: "24px",
            background: "rgba(255, 165, 0, 0.08)",
            borderColor: "rgba(255, 165, 0, 0.35)",
          }}
        >
          <div className="card-title">⏳ لا توجد تنفيذات فعلية بعد</div>
          <div style={{ color: "var(--muted)", lineHeight: 1.8 }}>
            توجد حالياً <strong style={{ color: "var(--warning)" }}>{stats.pendingOrders}</strong> أوامر معلقة في IBKR.
            سيتم ظهورها هنا تلقائياً بعد تحول حالتها من <strong>PreSubmitted / Submitted</strong> إلى تنفيذ فعلي <strong>Filled</strong>.
          </div>
        </div>
      )}

      <div className="card-grid">
        <div className="card">
          <div className="card-subtitle">إجمالي التنفيذات</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--accent)", marginTop: "8px" }}>
            {stats.totalExecutions}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">عمليات الشراء</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--success)", marginTop: "8px" }}>
            {stats.buyCount}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">عمليات البيع</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--danger)", marginTop: "8px" }}>
            {stats.sellCount}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">القيمة الإجمالية</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--accent-2)", marginTop: "8px" }}>
            ${stats.totalValue.toFixed(2)}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">إجمالي الربح</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--success)", marginTop: "8px" }}>
            ${stats.totalProfit.toFixed(2)}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">إجمالي الخسارة</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--danger)", marginTop: "8px" }}>
            ${stats.totalLoss.toFixed(2)}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">الصافي (إجمالي الصفقات)</div>
          <div
            style={{
              fontSize: "40px",
              fontWeight: "700",
              color: stats.netAfterLoss >= 0 ? "var(--success)" : "var(--danger)",
              marginTop: "8px",
            }}
          >
            ${stats.netAfterLoss.toFixed(2)}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">الأوامر المعلقة</div>
          <div style={{ fontSize: "40px", fontWeight: "700", color: "var(--warning)", marginTop: "8px" }}>
            {stats.pendingOrders}
          </div>
        </div>
      </div>

      {stats.pendingOrders > 0 && (
        <div className="card" style={{ marginTop: "-8px", marginBottom: "32px" }}>
          <div className="card-title">📌 ملخص العمليات الحالية</div>
          <div className="card-grid" style={{ marginBottom: 0 }}>
            <div className="metric">
              <div className="metric-label">شراءات معلقة</div>
              <div className="metric-value" style={{ color: "var(--success)" }}>{stats.pendingBuyCount}</div>
            </div>
            <div className="metric">
              <div className="metric-label">بيوع معلقة</div>
              <div className="metric-value" style={{ color: "var(--danger)" }}>{stats.pendingSellCount}</div>
            </div>
            <div className="metric">
              <div className="metric-label">إجمالي الكمية المعلقة</div>
              <div className="metric-value" style={{ color: "var(--warning)" }}>{stats.pendingQuantity}</div>
            </div>
          </div>
        </div>
      )}

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">📈 تفاصيل التنفيذات</div>
        <div style={{ marginTop: "12px", marginBottom: "12px" }}>
          <input
            type="text"
            value={symbolFilter}
            onChange={(e) => {
              const lettersOnly = String(e.target.value || "")
                .toUpperCase()
                .replace(/[^A-Z]/g, "");
              setSymbolFilter(lettersOnly);
            }}
            pattern="[A-Za-z]*"
            inputMode="text"
            placeholder="فلترة برمز الشركة (مثال: AAPL)"
            style={{
              textAlign: "center",
              width: "10%",
              padding: "10px 12px",
              borderRadius: "8px",
              background: "var(--surface)",
              color: "var(--text)",
              border: "1px solid var(--border)",
              fontSize: "14px",
            }}
          />
        </div>

        {loading ? (
          <div style={{ textAlign: "center", padding: "48px" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : filteredExecutions.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>النوع</th>
                  <th>سعر الشراء</th>
                  <th>السعر</th>
                  <th>الكمية</th>
                  <th>الإجمالي</th>
                  
                  <th>نتيجة البيع</th>
                  <th>الوقت</th>
                  <th>Execution ID</th>
                </tr>
              </thead>
              <tbody>
                {filteredExecutions.map((exe, idx) => (
                  <tr key={`${exe.exec_id || exe.order_id || idx}-${idx}`}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>{exe.symbol}</td>
                    <td>
                      <span className={`badge ${exe.side === "BUY" ? "success" : "danger"}`}>
                        {normalizeSide(exe.side) === "BUY" ? "شراء" : "بيع"}
                      </span>
                    </td>
                    <td style={{ color: normalizeSide(exe.side) === "SELL" ? "var(--warning)" : "var(--muted)", fontWeight: normalizeSide(exe.side) === "SELL" ? "600" : "400" }}>
                      {Number.isFinite(Number(exe.avgCost)) ? `$${Number(exe.avgCost).toFixed(4)}` : "-"}
                    </td>
                    <td>${Number(exe.price || 0).toFixed(4)}</td>
                    <td>{Math.max(Math.floor(Number(exe.quantity || 0)), 0)}</td>
                    <td style={{ fontWeight: "600", color: "#fff" }}>
                      ${(Number(exe.price || 0) * Number(exe.quantity || 0)).toFixed(4)}
                    </td>
                  
                    <td>
                      {normalizeSide(exe.side) === "SELL" && exe.pnlState !== "na" ? (
                        <span
                          className={`badge ${exe.pnlState === "profit" ? "success" : exe.pnlState === "loss" ? "danger" : "ghost"}`}
                          title={exe.pnlPct !== null ? `${exe.pnlPct.toFixed(2)}%` : ""}
                        >
                          {exe.pnlState === "profit" ? "▲ ربح" : exe.pnlState === "loss" ? "▼ خسارة" : "• تعادل"}
                          {exe.pnlDelta !== null ? ` ${formatPnlDelta(exe.pnlDelta)}` : ""}
                        </span>
                      ) : "-"}
                    </td>
                    <td style={{ fontSize: "12px", color: "var(--muted)" }}>
                      {exe.time ? new Date(exe.time).toLocaleString("ar-SA") : "-"}
                    </td>
                    <td style={{ fontFamily: "monospace", fontSize: "12px", color: "var(--muted)" }}>
                      {exe.exec_id || "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : filteredOpenOrders.length > 0 ? (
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
                {filteredOpenOrders.map((order, idx) => (
                  <tr key={`${order.broker_order_id || order.order_id || idx}-${idx}`}>
                    <td style={{ fontWeight: "600", color: "var(--accent)" }}>{order.symbol}</td>
                    <td>
                      <span className={`badge ${order.action === "BUY" ? "success" : "danger"}`}>
                        {order.action === "BUY" ? "شراء" : "بيع"}
                      </span>
                    </td>
                    <td>{Math.max(Math.floor(Number(order.quantity || 0)), 0)}</td>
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
            <p>{normalizedSymbolFilter ? "لا توجد نتائج للرمز المحدد" : "لا توجد تنفيذات"}</p>
          </div>
        )}
      </div>
    </div>
  );
};

export default ExecutionsPage;
