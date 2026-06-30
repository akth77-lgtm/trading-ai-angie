import { useEffect, useMemo, useState } from "react";

const blockerReasons = [
  "rsi_overbought_block",
  "atr_too_low",
  "atr_too_high",
  "bollinger_upper_block",
  "vwap_premium_block",
];

const reasonLabelMap = {
  ok: "إشارة صالحة",
  insufficient_market_data: "بيانات السوق غير كافية",
  invalid_previous_price: "السعر السابق غير صالح",
  invalid_price: "السعر غير صالح",
  low_volatility: "تذبذب منخفض",
  waiting_dip: "بانتظار هبوط مناسب",
  dip_entry: "فرصة شراء بعد هبوط",
  dip_buy_submitted: "تم إرسال أمر شراء بعد الهبوط",
  waiting_rebound: "بانتظار ارتداد صاعد",
  rebound_exit: "إشارة بيع عند الارتداد",
  rebound_sell_submitted: "تم إرسال أمر بيع عند الارتداد",
  no_open_trade: "لا توجد صفقة مفتوحة",
  max_positions_reached: "تم الوصول للحد الأقصى للمراكز",
  quantity_exceeds_limit: "الكمية تتجاوز الحد المسموح",
  settings_not_found: "إعدادات التداول غير موجودة",
  invalid_jump_threshold: "قيمة القفزة غير صالحة",
  below_sma50: "السعر أسفل متوسط 50 يوم",
  sharp_drop_block: "هبوط حاد - تم منع الشراء",
  low_volume: "سيولة منخفضة",
  wide_spread: "سبريد واسع",
  time_stop_exit: "خروج زمني تلقائي",
  rsi_overbought_block: "تم منع الشراء بسبب تشبع الشراء (RSI مرتفع)",
  atr_too_low: "تم منع الشراء: تذبذب ضعيف جداً",
  atr_too_high: "تم منع الشراء: تذبذب عنيف جداً",
  bollinger_upper_block: "تم منع الشراء: السعر فوق نطاق بولنجر العلوي (مخاطرة عالية)",
  vwap_premium_block: "تم منع الشراء: السعر أعلى كثيراً من VWAP (مطاردة سعرية)",
  outside_market_hours: "خارج ساعات السوق",
  insufficient_funds: "سيولة الحساب غير كافية",
  broker_funds_unavailable: "تم منع الشراء: تعذر قراءة الرصيد الحقيقي من الوسيط",
  sharia_unknown_strict: "تم منع الشراء: التصنيف الشرعي غير معروف",
  sharia_unknown_warn: "التصنيف الشرعي غير معروف وتم السماح بالوضع المرن",
  sharia_reject_strict_mode: "تم منع الشراء: السهم غير موجود في القائمة الشرعية (Strict Mode)",
  not_in_sharia_list: "السهم غير موجود في القائمة الشرعية وتم السماح به (Flexible Mode)",
  sharia_screener_debt_equity: "تم منع الشراء: Debt/Equity تجاوز الحد الشرعي",
  sharia_screener_interest_sales: "تم منع الشراء: Interest/Sales تجاوز الحد الشرعي",
  sharia_screener_receivables_market_cap: "تم منع الشراء: Trade Receivables تجاوز الحد الشرعي",
  sharia_screener_fail: "تم منع الشراء: السهم فشل في معايير Shariah Screener",
  learning_guard_blocked: "تم منع الشراء: أداء سابق ضعيف لنفس النمط",
};

const sideLabelMap = {
  buy: "شراء",
  sell: "بيع",
};

const parseDetails = (value) => {
  if (!value) return null;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
};

const toIsoDate = (value) => {
  if (!value) return null;
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return null;
  return dt.toISOString().slice(0, 10);
};

const average = (values) => {
  const nums = values.filter((v) => typeof v === "number" && Number.isFinite(v));
  if (!nums.length) return null;
  const sum = nums.reduce((acc, v) => acc + v, 0);
  return sum / nums.length;
};

const formatNumber = (value, { percent = false } = {}) => {
  if (value == null || Number.isNaN(value)) return "-";
  const v = percent ? value * 100 : value;
  return Number(v).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  });
};

const DailyReviewPage = ({ apiBase }) => {
  const [logs, setLogs] = useState([]);
  const [trades, setTrades] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState(() => new Date().toISOString().slice(0, 10));

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [logsResponse, tradesResponse] = await Promise.all([
          fetch(`${apiBase}/database/angie-logs?limit=1000&offset=0`),
          fetch(`${apiBase}/database/trades?limit=1000&offset=0`),
        ]);

        if (logsResponse.ok) {
          const data = await logsResponse.json();
          setLogs(Array.isArray(data) ? data : []);
        }

        if (tradesResponse.ok) {
          const data = await tradesResponse.json();
          setTrades(Array.isArray(data) ? data : []);
        }
      } catch (error) {
        console.error("Failed to fetch Angie logs for daily review:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [apiBase]);

  const { dailyLogs, dailyTrades, stats } = useMemo(() => {
    const dayLogs = logs.filter((item) => toIsoDate(item.created_at) === selectedDate);
    const dayTrades = trades.filter((trade) => toIsoDate(trade.closed_at || trade.created_at) === selectedDate);

    let cycles = 0;
    let dipSignals = 0;
    let executedTrades = 0;
    const blocks = Object.fromEntries(blockerReasons.map((reason) => [reason, 0]));
    const otherBlocks = {};
    const buyRsi = [];
    const buyAtr = [];
    const buyVwapPremium = [];

    for (const item of dayLogs) {
      const details = parseDetails(item.details);
      const eventType = item.event_type;

      if (eventType === "cycle_end") {
        cycles += 1;
      }

      if (eventType === "trade_opened") {
        executedTrades += 1;
      }

      if (eventType === "symbol_result" && details && typeof details === "object") {
        const action = details.action;
        const reason = details.reason;

        if (reason === "dip_entry") {
          dipSignals += 1;
          if (action === "buy") {
            if (typeof details.rsi === "number") buyRsi.push(details.rsi);
            if (typeof details.atr_pct === "number") buyAtr.push(details.atr_pct);
            if (typeof details.vwap_premium_pct === "number") buyVwapPremium.push(details.vwap_premium_pct);
          }
        }

        if (action === "hold") {
          if (blockerReasons.includes(reason)) {
            blocks[reason] = (blocks[reason] || 0) + 1;
          } else if (reason) {
            otherBlocks[reason] = (otherBlocks[reason] || 0) + 1;
          }
        }
      }

      if (eventType === "trade_blocked" && details && typeof details === "object") {
        const blockedReason = details.reason || details.blocked_reason;
        if (blockedReason) {
          otherBlocks[blockedReason] = (otherBlocks[blockedReason] || 0) + 1;
        }
      }
    }

    const totalBlockEvents = Object.values(blocks).reduce((acc, v) => acc + (v || 0), 0);
    const potentialBuySignals = dipSignals + totalBlockEvents;
    const totalOtherBlockEvents = Object.values(otherBlocks).reduce((acc, v) => acc + (v || 0), 0);

    const closedTrades = dayTrades.filter((trade) => trade.closed_at && typeof trade.exit_price === "number");
    let wins = 0;
    let losses = 0;
    const pnlPercents = [];

    for (const trade of closedTrades) {
      if (typeof trade.entry_price === "number" && typeof trade.exit_price === "number" && trade.entry_price > 0) {
        const pnlPct = (trade.exit_price - trade.entry_price) / trade.entry_price;
        pnlPercents.push(pnlPct);
        if (pnlPct > 0) wins += 1;
        else if (pnlPct < 0) losses += 1;
      }
    }

    const winPnls = pnlPercents.filter((v) => v > 0);
    const lossPnls = pnlPercents.filter((v) => v < 0);

    return {
      dailyLogs: dayLogs,
      dailyTrades: dayTrades,
      stats: {
        cycles,
        dipSignals,
        executedTrades,
        blocks,
        totalBlockEvents,
          otherBlocks,
          totalOtherBlockEvents,
          potentialBuySignals,
        buyRsiAvg: average(buyRsi),
        buyAtrPctAvg: average(buyAtr),
        buyVwapPremiumAvg: average(buyVwapPremium),
        closedTrades: closedTrades.length,
        wins,
        losses,
        winRate: closedTrades.length ? (wins / closedTrades.length) : null,
        avgWinPct: average(winPnls),
        avgLossPct: average(lossPnls),
      },
    };
  }, [logs, trades, selectedDate]);

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">📈 تقرير Angie اليومي</div>
      <h1 style={{ fontSize: "32px", fontWeight: "700", marginBottom: "16px" }}>تقرير الأداء اليومي</h1>
      <p style={{ color: "var(--muted)", marginBottom: "24px" }}>
        يقدّم ملخّصًا رقميًا لأداء Angie خلال يوم واحد، مع عدد الدورات، إشارات الشراء، وأسباب المنع.
      </p>

      <div className="card" style={{ marginBottom: "24px", display: "flex", gap: "16px", flexWrap: "wrap" }}>
        <div>
          <div className="card-subtitle" style={{ marginBottom: "6px" }}>التاريخ</div>
          <input
            type="date"
            value={selectedDate}
            onChange={(event) => setSelectedDate(event.target.value)}
            style={{
              padding: "10px 12px",
              backgroundColor: "rgba(255,255,255,0.05)",
              border: "1px solid var(--border)",
              color: "white",
              borderRadius: "8px",
            }}
          />
        </div>
        <div style={{ alignSelf: "flex-end", color: "var(--muted)", fontSize: "13px" }}>
          السجلات المحلّلة لهذا اليوم: {dailyLogs.length} سجل (والصفقات: {dailyTrades.length})
        </div>
      </div>

      {loading ? (
        <div className="card" style={{ textAlign: "center", padding: "40px" }}>
          <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
        </div>
      ) : (
        <>
          <div className="card" style={{ marginBottom: "16px" }}>
            <div className="card-subtitle">1) حجم نشاط Autopilot</div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "24px", marginTop: "8px" }}>
              <div>
                <div className="card-subtitle">عدد دورات Autopilot</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.cycles}</div>
              </div>
              <div>
                <div className="card-subtitle">إشارات الشراء (dip_entry)</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.dipSignals}</div>
              </div>
              <div>
                <div className="card-subtitle">الصفقات المنفذة (buy)</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.executedTrades}</div>
              </div>
            </div>
          </div>

          <div className="card" style={{ marginBottom: "16px" }}>
            <div className="card-subtitle">2) تأثير فلاتر المنع على الشراء</div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: "16px", marginTop: "8px" }}>
              <div>
                <div className="card-subtitle">RSI Overbought</div>
                <div style={{ fontSize: "18px", fontWeight: "700" }}>{stats.blocks.rsi_overbought_block || 0}</div>
              </div>
              <div>
                <div className="card-subtitle">ATR منخفض جدًا</div>
                <div style={{ fontSize: "18px", fontWeight: "700" }}>{stats.blocks.atr_too_low || 0}</div>
              </div>
              <div>
                <div className="card-subtitle">ATR مرتفع جدًا</div>
                <div style={{ fontSize: "18px", fontWeight: "700" }}>{stats.blocks.atr_too_high || 0}</div>
              </div>
              <div>
                <div className="card-subtitle">Bollinger (فوق الحد العلوي)</div>
                <div style={{ fontSize: "18px", fontWeight: "700" }}>{stats.blocks.bollinger_upper_block || 0}</div>
              </div>
              <div>
                <div className="card-subtitle">VWAP (مطاردة سعرية)</div>
                <div style={{ fontSize: "18px", fontWeight: "700" }}>{stats.blocks.vwap_premium_block || 0}</div>
              </div>
            </div>
            <div style={{ marginTop: "12px", color: "var(--muted)", fontSize: "13px" }}>
              إجمالي مرات المنع بهذا اليوم: {stats.totalBlockEvents} من أصل {stats.potentialBuySignals || 0} إشارة شراء محتملة.
            </div>
          </div>

          <div className="card" style={{ marginBottom: "16px" }}>
            <div className="card-subtitle">2 مكرر) أسباب منع أخرى (من اللوج)</div>
            {Object.keys(stats.otherBlocks || {}).length === 0 ? (
              <div style={{ marginTop: "8px", color: "var(--muted)", fontSize: "13px" }}>
                لا توجد أسباب منع أخرى مسجّلة لهذا اليوم.
              </div>
            ) : (
              <>
                <div style={{ marginTop: "8px", color: "var(--muted)", fontSize: "13px" }}>
                  يشمل هذا القسم كل أسباب المنع الأخرى سواء من symbol_result (إشارات hold) أو من أحداث trade_blocked
                  مثل: low_volatility, low_volume, below_sma50, outside_market_hours, sharia, learning_guard_blocked، وغيرها.
                </div>
                <div style={{ marginTop: "12px", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: "12px" }}>
                  {Object.entries(stats.otherBlocks)
                    .sort(([, a], [, b]) => (b || 0) - (a || 0))
                    .map(([reason, count]) => (
                      <div key={reason} style={{ padding: "8px 10px", backgroundColor: "rgba(255,255,255,0.03)", borderRadius: "8px" }}>
                        <div className="card-subtitle" style={{ fontSize: "13px" }}>
                          {reasonLabelMap[reason] ? `${reasonLabelMap[reason]} ` : ""}
                          <span style={{ color: "var(--muted)", fontSize: "12px" }}>({reason})</span>
                        </div>
                        <div style={{ fontSize: "18px", fontWeight: "700" }}>{count}</div>
                      </div>
                    ))}
                </div>
                <div style={{ marginTop: "12px", color: "var(--muted)", fontSize: "13px" }}>
                  إجمالي مرات المنع الأخرى بهذا اليوم: {stats.totalOtherBlockEvents}.
                </div>
              </>
            )}
          </div>

          <div className="card" style={{ marginBottom: "16px" }}>
            <div className="card-subtitle">3) جودة الصفقات المسموح بها (عينة)</div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "24px", marginTop: "8px" }}>
              <div>
                <div className="card-subtitle">متوسط RSI عند الدخول</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.buyRsiAvg)}</div>
              </div>
              <div>
                <div className="card-subtitle">متوسط ATR% عند الدخول</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.buyAtrPctAvg, { percent: true })}%</div>
              </div>
              <div>
                <div className="card-subtitle">متوسط المسافة عن VWAP عند الدخول</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.buyVwapPremiumAvg, { percent: true })}%</div>
              </div>
              <div style={{ maxWidth: "320px", fontSize: "13px", color: "var(--muted)", marginTop: "8px" }}>
                يتم احتساب هذه القيم من إشارات symbol_result التي كان سببها dip_entry وتم اتخاذ قرار شراء فعلي عليها.
              </div>
            </div>
          </div>

          <div className="card" style={{ marginBottom: "16px" }}>
            <div className="card-subtitle">4) نسبة الربح/الخسارة من سجل الصفقات</div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "24px", marginTop: "8px" }}>
              <div>
                <div className="card-subtitle">عدد الصفقات المغلقة</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.closedTrades}</div>
              </div>
              <div>
                <div className="card-subtitle">عدد الصفقات الرابحة</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.wins}</div>
              </div>
              <div>
                <div className="card-subtitle">عدد الصفقات الخاسرة</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{stats.losses}</div>
              </div>
              <div>
                <div className="card-subtitle">نسبة الربح (Win Rate)</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.winRate, { percent: true })}%</div>
              </div>
              <div>
                <div className="card-subtitle">متوسط ربح الصفقة الرابحة</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.avgWinPct, { percent: true })}%</div>
              </div>
              <div>
                <div className="card-subtitle">متوسط خسارة الصفقة الخاسرة</div>
                <div style={{ fontSize: "20px", fontWeight: "700" }}>{formatNumber(stats.avgLossPct, { percent: true })}%</div>
              </div>
            </div>
            {stats.closedTrades > 0 && (
              <div className="table-container" style={{ marginTop: "16px" }}>
                <table>
                  <thead>
                    <tr>
                      <th>الرمز</th>
                      <th>الجهة</th>
                      <th>سعر الدخول</th>
                      <th>سعر الخروج</th>
                      <th>الكمية</th>
                      <th>الربح/الخسارة %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {dailyTrades
                      .filter((trade) => trade.closed_at && typeof trade.exit_price === "number" && typeof trade.entry_price === "number" && trade.entry_price > 0)
                      .map((trade) => {
                        const pnlPct = (trade.exit_price - trade.entry_price) / trade.entry_price;
                        return (
                          <tr key={trade.id}>
                            <td style={{ fontWeight: "600" }}>{trade.symbol}</td>
                            <td>{sideLabelMap[trade.side] || trade.side || "-"}</td>
                            <td>{Number(trade.entry_price).toFixed(2)}</td>
                            <td>{Number(trade.exit_price).toFixed(2)}</td>
                            <td>{Number(trade.qty || 0).toFixed(2)}</td>
                            <td style={{ color: pnlPct > 0 ? "var(--success)" : pnlPct < 0 ? "var(--danger)" : "var(--muted)" }}>
                              {(pnlPct * 100).toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="card">
            <div className="card-subtitle">5) ملاحظات نوعية لليوم</div>
            <p style={{ color: "var(--muted)", fontSize: "13px", marginTop: "8px" }}>
              استخدم هذه المساحة لتسجيل ملاحظاتك اليدوية حول اليوم (مثل أمثلة من اللوج، رموز معيّنة، أو إحساسك العام بجودة الإشارات).
            </p>
            <textarea
              rows={4}
              style={{
                width: "100%",
                marginTop: "8px",
                padding: "10px 12px",
                backgroundColor: "rgba(255,255,255,0.03)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                resize: "vertical",
              }}
              placeholder="مثال: اليوم تم منع عدة صفقات كانت تبدو مطاردة حادة بعد شموع قوية بالقرب من بولنجر العلوي..."
            />
          </div>
        </>
      )}
    </div>
  );
};

export default DailyReviewPage;
