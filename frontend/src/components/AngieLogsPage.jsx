import { useEffect, useMemo, useState } from "react";

const levelLabel = {
  info: "معلومة",
  warning: "تحذير",
  error: "خطأ",
};

const eventLabel = {
  cycle_start: "بداية دورة",
  cycle_end: "نهاية دورة",
  symbol_result: "نتيجة سهم",
  symbol_error: "خطأ سهم",
  trade_skip: "تخطي صفقة",
  trade_blocked: "منع صفقة",
  order_submitted: "إرسال أمر",
  trade_opened: "فتح صفقة",
  trade_closed: "إغلاق صفقة",
};

const actionLabel = {
  buy: "شراء",
  sell: "بيع",
  hold: "انتظار",
};

const reasonLabel = {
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
  time_stop_skipped_on_profit: "تجاهل الخروج الزمني لأن الصفقة رابحة",
  hold_below_profit_target: "الاحتفاظ بالصفقة لأن الربح أقل من الهدف",
  trailing_profit_lock: "تفعيل الوقف المتحرك لحماية الأرباح",
  trailing_active_hold: "الاحتفاظ مع وقف متحرك فعّال",
  hard_stop_loss_exit: "خروج بسبب وقف الخسارة الثابت",
  trailing_stop_exit: "خروج بسبب وقف الخسارة المتحرك",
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
};

const detailKeyLabel = {
  action: "الإجراء",
  reason: "السبب",
  confidence: "الثقة",
  price: "السعر",
  previous_price: "السعر السابق",
  jump_pct: "نسبة القفزة",
  quantity: "الكمية",
  requested_qty: "الكمية المطلوبة",
  approved_qty: "الكمية المعتمدة",
  max_position_qty: "الحد الأعلى للكمية",
  side: "الجهة",
  order_id: "رقم الأمر",
  status: "الحالة",
  event_type: "نوع الحدث",
  symbol: "الرمز",
  symbol_source: "مصدر الرموز",
  monitoring_mode: "نمط المراقبة",
  horizon: "الأفق",
  lookback_points: "نقاط المقارنة",
  interval_seconds: "الفاصل الزمني (ث)",
  blocked_reason: "سبب المنع",
  blocker: "الحاجز",
  available_funds: "الرصيد المتاح",
  buying_power: "القوة الشرائية",
  net_liquidation: "صافي القيمة",
  db_connected: "اتصال قاعدة البيانات",
  settings_exists: "وجود الإعدادات",
  ib_connected: "اتصال IBKR",
  ib_enabled: "تفعيل IBKR",
  error: "الخطأ",
  rsi: "RSI",
  atr_pct: "ATR%",
  volatility_pct: "التذبذب",
  minute_volume: "حجم الدقيقة",
  vwap: "متوسط السعر المرجح بالحجم (VWAP)",
};

const badgeClass = (level) => {
  if (level === "error") return "danger";
  if (level === "warning") return "ghost";
  return "success";
};

const parseDetails = (value) => {
  if (!value) return null;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
};

const translateDetailValue = (key, value) => {
  if (value == null) return "-";

  if (typeof value === "boolean") {
    return value ? "نعم" : "لا";
  }

  const normalizedKey = String(key || "").trim().toLowerCase();
  const normalizedValue = typeof value === "string" ? value.trim().toLowerCase() : "";

  if (normalizedKey === "action" && actionLabel[normalizedValue]) {
    return actionLabel[normalizedValue];
  }

  if ((normalizedKey === "reason" || normalizedKey === "blocked_reason") && reasonLabel[normalizedValue]) {
    return reasonLabel[normalizedValue];
  }

  if (normalizedKey === "event_type" && eventLabel[normalizedValue]) {
    return eventLabel[normalizedValue];
  }

  if (normalizedKey === "level" && levelLabel[normalizedValue]) {
    return levelLabel[normalizedValue];
  }

  if (Array.isArray(value)) {
    return value.map((item) => String(item)).join("، ");
  }

  if (typeof value === "number") {
    return Number(value).toLocaleString("en-US", {
      minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
      maximumFractionDigits: 4,
    });
  }

  if (typeof value === "object") {
    return JSON.stringify(value);
  }

  return String(value);
};

const renderDetails = (details, rawDetails) => {
  if (!details || typeof details !== "object" || Array.isArray(details)) {
    return rawDetails || "-";
  }

  const entries = Object.entries(details);
  if (entries.length === 0) return rawDetails || "-";

  return (
    <div style={{ display: "grid", gap: "4px", textAlign: "right" }}>
      {entries.map(([key, value]) => {
        const label = detailKeyLabel[key] || key;
        const translated = translateDetailValue(key, value);
        return (
          <div key={key}>
            <span style={{ color: "var(--text)", fontWeight: "600" }}>{label}:</span>{" "}
            <span>{translated}</span>
          </div>
        );
      })}
    </div>
  );
};

const AngieLogsPage = ({ apiBase }) => {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [levelFilter, setLevelFilter] = useState("all");
  const [symbolFilter, setSymbolFilter] = useState("");

  useEffect(() => {
    const fetchLogs = async () => {
      try {
        const response = await fetch(`${apiBase}/database/angie-logs?limit=200&offset=0`);
        if (!response.ok) return;
        const data = await response.json();
        setLogs(Array.isArray(data) ? data : []);
      } catch (error) {
        console.error("Failed to fetch Angie logs:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchLogs();
    const interval = setInterval(fetchLogs, 5000);
    return () => clearInterval(interval);
  }, [apiBase]);

  const filteredLogs = useMemo(() => {
    const normalizedSymbol = String(symbolFilter || "").trim().toUpperCase();
    return logs.filter((item) => {
      if (levelFilter !== "all" && item.level !== levelFilter) return false;
      if (normalizedSymbol && String(item.symbol || "").toUpperCase() !== normalizedSymbol) return false;
      return true;
    });
  }, [logs, levelFilter, symbolFilter]);

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">🧾 سجل Angie</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "16px" }}>سجل Angie التشغيلي</h1>
      <p style={{ color: "var(--muted)", marginBottom: "24px" }}>
        يعرض أحداث الأوتوبايلوت الفعلية: بدء الدورة، نتائج الأسهم، المنع، إرسال الأوامر، والأخطاء.
      </p>

      <div className="card" style={{ marginBottom: "24px" }}>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "end" }}>
          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>المستوى</div>
            <select
              value={levelFilter}
              onChange={(event) => setLevelFilter(event.target.value)}
              style={{ padding: "10px 12px", backgroundColor: "rgba(255,255,255,0.05)", border: "1px solid var(--border)", color: "white", borderRadius: "8px" }}
            >
              <option value="all">الكل</option>
              <option value="info">معلومات</option>
              <option value="warning">تحذيرات</option>
              <option value="error">أخطاء</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>الرمز</div>
            <input
              type="text"
              value={symbolFilter}
              onChange={(event) => setSymbolFilter(event.target.value.toUpperCase())}
              placeholder="مثال: NVDA"
              style={{ padding: "10px 12px", backgroundColor: "rgba(255,255,255,0.05)", border: "1px solid var(--border)", color: "white", borderRadius: "8px" }}
            />
          </div>

          <div style={{ color: "var(--muted)", fontSize: "13px" }}>
            عدد السجلات المعروضة: {filteredLogs.length}
          </div>
        </div>
      </div>

      <div className="card">
        {loading ? (
          <div style={{ textAlign: "center", padding: "48px" }}>
            <div className="pulse" style={{ fontSize: "32px" }}>⏳</div>
          </div>
        ) : filteredLogs.length > 0 ? (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>الوقت</th>
                  <th>المستوى</th>
                  <th>الحدث</th>
                  <th>الرسالة</th>
                  <th>التفاصيل</th>
                </tr>
              </thead>
              <tbody>
                {filteredLogs.map((item) => {
                  const details = parseDetails(item.details);
                  return (
                    <tr key={item.id}>
                      <td style={{ color: "var(--accent)", fontWeight: "600" }}>{item.symbol || "-"}</td>
                      <td style={{ whiteSpace: "nowrap", fontSize: "12px", color: "var(--muted)" }}>
                        {item.created_at ? new Date(item.created_at).toLocaleString("ar-SA") : "-"}
                      </td>
                      <td>
                        <span className={`badge ${badgeClass(item.level)}`}>
                          {levelLabel[item.level] || item.level}
                        </span>
                      </td>
                      <td>{eventLabel[item.event_type] || item.event_type}</td>
                      <td>{item.message}</td>
                      <td style={{ fontSize: "12px", color: "var(--muted)", maxWidth: "360px" }}>
                        {renderDetails(details, item.details)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div style={{ textAlign: "center", padding: "48px", color: "var(--muted)" }}>
            لا توجد سجلات Angie مطابقة للفلاتر الحالية.
          </div>
        )}
      </div>
    </div>
  );
};

export default AngieLogsPage;