import { useEffect, useState } from "react";

const isClosedTrade = (trade) => trade?.status === "closed" && trade?.closed_at && trade?.exit_price !== null;
const calculateTradePnl = (trade) => ((trade?.exit_price || 0) - (trade?.entry_price || 0)) * (trade?.qty || 0);
const formatTradeSide = (side) => (String(side || "").toLowerCase() === "buy" ? "شراء" : "بيع");
const getTradeSourceLabel = (source) => (String(source || "").toLowerCase() === "ibkr" ? "IBKR Sync" : "System");
const getTradeSourceBadge = (source) => (String(source || "").toLowerCase() === "ibkr" ? "warning" : "ghost");
const formatLearningReason = (reason) => ({
  dip_entry: "شراء بعد هبوط",
  rebound_exit: "خروج عند الارتداد",
  time_stop_exit: "خروج زمني",
  trailing_stop_exit: "خروج بالوقف المتحرك",
  unknown: "غير معروف",
}[String(reason || "").trim().toLowerCase()] || reason || "-");

const HomePage = ({ apiBase }) => {
  const [statistics, setStatistics] = useState({
    totalTrades: 0,
    winRate: 0,
    profitLoss: 0,
    activePositions: 0,
  });
  const [brokerStatistics, setBrokerStatistics] = useState({
    pendingOrders: 0,
    executions: 0,
    totalExecutionValue: 0,
  });
  const [learningSummary, setLearningSummary] = useState({
    totalRecords: 0,
    closedRecords: 0,
    profitableRecords: 0,
    losingRecords: 0,
    avgPnl: 0,
    avgPnlPct: 0,
    bestEntryReason: null,
    worstEntryReason: null,
    byEntryReason: [],
    bySymbol: [],
  });

  const [recentActivity, setRecentActivity] = useState([]);
  const [recentBrokerActivity, setRecentBrokerActivity] = useState([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [summaryResponse, learningResponse, tradesResponse, ordersResponse, executionsResponse] = await Promise.all([
          fetch(`${apiBase}/database/trades/summary`),
          fetch(`${apiBase}/database/trades/learning-summary`),
          fetch(`${apiBase}/database/trades?limit=5&offset=0`),
          fetch(`${apiBase}/order-executor/orders`),
          fetch(`${apiBase}/order-executor/executions`),
        ]);

        const summary = summaryResponse.ok ? await summaryResponse.json() : null;
        const learning = learningResponse.ok ? await learningResponse.json() : null;
        const trades = tradesResponse.ok ? await tradesResponse.json() : [];
        const orders = ordersResponse.ok ? await ordersResponse.json() : [];
        const executions = executionsResponse.ok ? await executionsResponse.json() : [];
        const recentTrades = Array.isArray(trades) ? trades : [];
        const recentOrders = Array.isArray(orders) ? orders : [];
        const recentExecutions = Array.isArray(executions) ? executions : [];

        const normalizedExecutions = recentExecutions.map((execution) => ({
          ...execution,
          quantity: Number(execution.quantity || 0),
          price: Number(execution.price || 0),
        }));

        setStatistics({
          totalTrades: Number(summary?.total_trades || 0),
          winRate: Number(summary?.win_rate || 0),
          profitLoss: Number(summary?.profit_loss || 0),
          activePositions: Number(summary?.active_positions || 0),
        });

        setBrokerStatistics({
          pendingOrders: recentOrders.length,
          executions: normalizedExecutions.length,
          totalExecutionValue: normalizedExecutions.reduce(
            (sum, execution) => sum + (execution.price * execution.quantity || 0),
            0,
          ),
        });

        setLearningSummary({
          totalRecords: Number(learning?.total_records || 0),
          closedRecords: Number(learning?.closed_records || 0),
          profitableRecords: Number(learning?.profitable_records || 0),
          losingRecords: Number(learning?.losing_records || 0),
          avgPnl: Number(learning?.avg_pnl || 0),
          avgPnlPct: Number(learning?.avg_pnl_pct || 0),
          bestEntryReason: learning?.best_entry_reason || null,
          worstEntryReason: learning?.worst_entry_reason || null,
          byEntryReason: Array.isArray(learning?.by_entry_reason) ? learning.by_entry_reason : [],
          bySymbol: Array.isArray(learning?.by_symbol) ? learning.by_symbol : [],
        });

        setRecentActivity(recentTrades);
        setRecentBrokerActivity(
          normalizedExecutions.length > 0
            ? normalizedExecutions.slice(0, 5).map((execution) => ({
                kind: "execution",
                symbol: execution.symbol,
                side: execution.side,
                quantity: execution.quantity,
                price: execution.price,
                total: execution.price * execution.quantity,
                time: execution.time,
                status: "Filled",
              }))
            : recentOrders.slice(0, 5).map((order) => ({
                kind: "order",
                symbol: order.symbol,
                side: order.action,
                quantity: Number(order.quantity || 0),
                price: null,
                total: null,
                time: null,
                status: order.status || "Pending",
              })),
        );
      } catch (error) {
        console.error("Failed to fetch home data:", error);
      }
    };

    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, [apiBase]);

  return (
    <div className="animate-fadeUp">
      <div style={{ marginBottom: "48px" }}>
        <div className="card-subtitle">🎯 أداء النظام</div>
        <h1 style={{ fontSize: "42px", fontWeight: "700", marginBottom: "12px" }}>
          لوحة التحكم الرئيسية
        </h1>
        <p style={{ color: "var(--muted)", fontSize: "16px", maxWidth: "600px" }}>
          مراقبة أداء استراتيجية التداول الآلية وإدارة المحفظة في الوقت الفعلي
        </p>
      </div>

      <div className="card-grid">
        <div className="card">
          <div className="card-subtitle">إجمالي الصفقات المسجلة</div>
          <div style={{ fontSize: "48px", fontWeight: "700", color: "var(--accent)", marginTop: "8px" }}>
            {statistics.totalTrades}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">معدل الفوز</div>
          <div style={{ fontSize: "48px", fontWeight: "700", color: "var(--success)", marginTop: "8px" }}>
            {statistics.winRate.toFixed(1)}%
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">الربح / الخسارة</div>
          <div
            style={{
              fontSize: "48px",
              fontWeight: "700",
              color: statistics.profitLoss >= 0 ? "var(--success)" : "var(--danger)",
              marginTop: "8px",
            }}
          >
            ${statistics.profitLoss.toFixed(2)}
          </div>
        </div>

        <div className="card">
          <div className="card-subtitle">المراكز النشطة</div>
          <div style={{ fontSize: "48px", fontWeight: "700", color: "var(--accent-2)", marginTop: "8px" }}>
            {statistics.activePositions}
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">📡 نشاط الوسيط الحالي</div>
        <div className="card-grid" style={{ marginBottom: 0 }}>
          <div className="metric">
            <div className="metric-label">الأوامر المعلقة في IBKR</div>
            <div className="metric-value" style={{ color: "var(--warning)" }}>{brokerStatistics.pendingOrders}</div>
          </div>
          <div className="metric">
            <div className="metric-label">التنفيذات الفعلية</div>
            <div className="metric-value" style={{ color: "var(--accent-2)" }}>{brokerStatistics.executions}</div>
          </div>
          <div className="metric">
            <div className="metric-label">القيمة الإجمالية للتنفيذات</div>
            <div className="metric-value" style={{ color: "var(--success)" }}>${brokerStatistics.totalExecutionValue.toFixed(2)}</div>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">🧠 تعلّم Angie من الصفقات السابقة</div>
        <div className="card-grid" style={{ marginBottom: learningSummary.byEntryReason.length > 0 ? "24px" : 0 }}>
          <div className="metric">
            <div className="metric-label">سجلات التعلم</div>
            <div className="metric-value" style={{ color: "var(--accent)" }}>{learningSummary.totalRecords}</div>
          </div>
          <div className="metric">
            <div className="metric-label">الصفقات المغلقة المتعلمة</div>
            <div className="metric-value" style={{ color: "var(--accent-2)" }}>{learningSummary.closedRecords}</div>
          </div>
          <div className="metric">
            <div className="metric-label">متوسط الربح لكل صفقة</div>
            <div className="metric-value" style={{ color: learningSummary.avgPnl >= 0 ? "var(--success)" : "var(--danger)" }}>
              ${learningSummary.avgPnl.toFixed(2)}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">متوسط العائد</div>
            <div className="metric-value" style={{ color: learningSummary.avgPnlPct >= 0 ? "var(--success)" : "var(--danger)" }}>
              {learningSummary.avgPnlPct.toFixed(2)}%
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">أفضل سبب دخول</div>
            <div className="metric-value" style={{ color: "var(--success)", fontSize: "18px" }}>
              {formatLearningReason(learningSummary.bestEntryReason)}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">أضعف سبب دخول</div>
            <div className="metric-value" style={{ color: "var(--danger)", fontSize: "18px" }}>
              {formatLearningReason(learningSummary.worstEntryReason)}
            </div>
          </div>
        </div>

        {learningSummary.byEntryReason.length > 0 ? (
          <div className="table-container">
            <table style={{ tableLayout: "fixed", width: "100%", textAlign: "center" }}>
              <colgroup>
                <col style={{ width: "34%" }} />
                <col style={{ width: "16%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "30%" }} />
              </colgroup>
              <thead>
                <tr>
                  <th style={{ textAlign: "center" }}>سبب الدخول</th>
                  <th style={{ textAlign: "center" }}>عدد الصفقات</th>
                  <th style={{ textAlign: "center" }}>معدل الفوز</th>
                  <th style={{ textAlign: "center" }}>متوسط الربح</th>
                </tr>
              </thead>
              <tbody>
                {learningSummary.byEntryReason.map((item) => (
                  <tr key={item.reason}>
                    <td style={{ fontWeight: "600", color: "var(--accent)", textAlign: "center" }}>
                      {formatLearningReason(item.reason)}
                    </td>
                    <td style={{ textAlign: "center" }}>{Number(item.trades || 0)}</td>
                    <td style={{ textAlign: "center", color: Number(item.win_rate || 0) >= 50 ? "var(--success)" : "var(--danger)", fontWeight: "600" }}>
                      {Number(item.win_rate || 0).toFixed(1)}%
                    </td>
                    <td style={{ textAlign: "center", color: Number(item.avg_pnl || 0) >= 0 ? "var(--success)" : "var(--danger)", fontWeight: "600" }}>
                      ${Number(item.avg_pnl || 0).toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ color: "var(--muted)", lineHeight: 1.8 }}>
            لم تتجمع بيانات كافية بعد لعرض أنماط تعلم Angie. ستظهر هنا تلقائياً بعد إغلاق عدد مناسب من الصفقات.
          </div>
        )}
      </div>

      <div className="card" style={{ marginTop: "32px" }}>
        <div className="card-title">🎯 أفضل وأسوأ الرموز أداءً</div>
        {learningSummary.bySymbol.length > 0 ? (
          <div className="table-container">
            <table style={{ tableLayout: "fixed", width: "100%", textAlign: "center" }}>
              <colgroup>
                <col style={{ width: "22%" }} />
                <col style={{ width: "18%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "20%" }} />
              </colgroup>
              <thead>
                <tr>
                  <th style={{ textAlign: "center" }}>الرمز</th>
                  <th style={{ textAlign: "center" }}>عدد الصفقات</th>
                  <th style={{ textAlign: "center" }}>معدل الفوز</th>
                  <th style={{ textAlign: "center" }}>متوسط الربح</th>
                  <th style={{ textAlign: "center" }}>متوسط العائد</th>
                </tr>
              </thead>
              <tbody>
                {learningSummary.bySymbol.slice(0, 8).map((item) => (
                  <tr key={item.symbol}>
                    <td style={{ fontWeight: "600", color: "var(--accent)", textAlign: "center" }}>{item.symbol}</td>
                    <td style={{ textAlign: "center" }}>{Number(item.trades || 0)}</td>
                    <td style={{ textAlign: "center", color: Number(item.win_rate || 0) >= 50 ? "var(--success)" : "var(--danger)", fontWeight: "600" }}>
                      {Number(item.win_rate || 0).toFixed(1)}%
                    </td>
                    <td style={{ textAlign: "center", color: Number(item.avg_pnl || 0) >= 0 ? "var(--success)" : "var(--danger)", fontWeight: "600" }}>
                      ${Number(item.avg_pnl || 0).toFixed(2)}
                    </td>
                    <td style={{ textAlign: "center", color: Number(item.avg_pnl_pct || 0) >= 0 ? "var(--success)" : "var(--danger)", fontWeight: "600" }}>
                      {Number(item.avg_pnl_pct || 0).toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ color: "var(--muted)", lineHeight: 1.8 }}>
            لا توجد بيانات كافية بعد لعرض أداء Angie حسب كل رمز.
          </div>
        )}
      </div>

      {recentActivity.length > 0 && (
        <div className="card" style={{ marginTop: "32px" }}>
          <div className="card-title">📊 النشاط الحديث</div>
          <div className="table-container">
            <table style={{ tableLayout: "fixed", width: "100%", textAlign: "center" }}>
              <colgroup>
                <col style={{ width: "10%" }} />
                <col style={{ width: "12%" }} />
                <col style={{ width: "12%" }} />
                <col style={{ width: "14%" }} />
                <col style={{ width: "14%" }} />
                <col style={{ width: "16%" }} />
                <col style={{ width: "22%" }} />
              </colgroup>
              <thead>
                <tr>
                  <th style={{ textAlign: "center" }}>الرمز</th>
                  <th style={{ textAlign: "center" }}>النوع</th>
                  <th style={{ textAlign: "center" }}>عدد الأسهم</th>
                  <th style={{ textAlign: "center" }}>حالة النشاط</th>
                  <th style={{ textAlign: "center" }}>المصدر</th>
                  <th style={{ textAlign: "center" }}>الربح/الخسارة</th>
                  <th style={{ textAlign: "center" }}>التاريخ</th>
                </tr>
              </thead>
              <tbody>
                {recentActivity.map((trade, idx) => (
                  <tr key={idx}>
                    <td style={{ fontWeight: "600", color: "var(--accent)", textAlign: "center" }}>{trade.symbol}</td>
                    <td>
                      <span className={`badge ${String(trade.side).toLowerCase() === "buy" ? "success" : "danger"}`}>
                        {formatTradeSide(trade.side)}
                      </span>
                    </td>
                    <td style={{ textAlign: "center" }}>{Number(trade.qty || 0).toFixed(2)}</td>
                    <td style={{ textAlign: "center" }}>
                      <span className={`badge ${String(trade.status).toLowerCase() === "closed" ? "success" : "warning"}`}>
                        {String(trade.status).toLowerCase() === "closed" ? "مغلقة" : "مفتوحة"}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${getTradeSourceBadge(trade.source)}`}>
                        {getTradeSourceLabel(trade.source)}
                      </span>
                    </td>
                    <td
                      style={{
                        textAlign: "center",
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
                    <td style={{ fontSize: "12px", color: "var(--muted)", whiteSpace: "nowrap", textAlign: "center" }}>
                      {trade.created_at ? new Date(trade.created_at).toLocaleDateString("ar-SA") : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {recentBrokerActivity.length > 0 && (
        <div className="card" style={{ marginTop: "32px" }}>
          <div className="card-title">⚙️ آخر نشاط من الوسيط</div>
          <div className="table-container">
            <table style={{ tableLayout: "fixed", width: "100%", textAlign: "center" }}>
              <colgroup>
                <col style={{ width: "15%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "20%" }} />
                <col style={{ width: "25%" }} />
              </colgroup>
              <thead>
                <tr>
                  <th style={{ textAlign: "center" }}>الرمز</th>
                  <th style={{ textAlign: "center" }}>النوع</th>
                  <th style={{ textAlign: "center" }}>الكمية</th>
                  <th style={{ textAlign: "center" }}>الحالة</th>
                  <th style={{ textAlign: "center" }}>القيمة</th>
                </tr>
              </thead>
              <tbody>
                {recentBrokerActivity.map((item, idx) => (
                  <tr key={`${item.kind}-${item.symbol}-${idx}`}>
                    <td style={{ fontWeight: "600", color: "var(--accent)", textAlign: "center" }}>{item.symbol}</td>
                    <td>
                      <span className={`badge ${String(item.side).toUpperCase() === "BUY" ? "success" : "danger"}`}>
                        {String(item.side).toUpperCase() === "BUY" ? "شراء" : "بيع"}
                      </span>
                    </td>
                    <td style={{ textAlign: "center" }}>{Number(item.quantity || 0).toFixed(2)}</td>
                    <td>
                      <span className={`badge ${item.kind === "execution" ? "success" : "warning"}`}>
                        {item.status}
                      </span>
                    </td>
                    <td style={{ color: "var(--muted)", textAlign: "center" }}>
                      {typeof item.total === "number" ? `$${item.total.toFixed(2)}` : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export default HomePage;
