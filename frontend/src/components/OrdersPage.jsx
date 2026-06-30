import { useEffect, useMemo, useState } from "react";

const SYMBOLS = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN", "META", "GOOGL"];

// --- Helper Functions ---
const mapOrderStatusToArabic = (status) => {
  const normalized = String(status || "").trim().toLowerCase();
  if (normalized === "pendingcancel") return "قيد الإلغاء";
  if (normalized === "cancelled" || normalized === "apicancelled") return "ملغي";
  if (normalized === "submitted") return "مفتوح";
  if (normalized === "presubmitted") return "بانتظار الإرسال";
  if (normalized === "apipending") return "بانتظار تأكيد الوسيط";
  if (normalized === "pendingsubmit") return "قيد الإرسال";
  return status || "-";
};

const orderStatusBadgeClass = (status) => {
  const normalized = String(status || "").trim().toLowerCase();
  if (normalized === "pendingcancel") return "warning";
  if (normalized === "cancelled" || normalized === "apicancelled") return "ghost";
  if (["submitted", "presubmitted", "apipending", "pendingsubmit"].includes(normalized)) {
    return "success";
  }
  return "ghost";
};

const formatPrice = (value) => {
  const numeric = Number(value);
  if (!Number.isFinite(numeric) || numeric <= 0) return "-";
  return numeric.toLocaleString(undefined, { maximumFractionDigits: 4 });
};

const parseAnalystRecommendation = (rawText) => {
  const text = String(rawText || "");
  const symbolMatch = text.match(/\$([A-Za-z][A-Za-z0-9._-]{0,14})/);
  const aboveMatch = text.match(/فوق\s*([0-9]*\.?[0-9]+)/i);
  const resistanceMatch = text.match(/مقاومة\s*(?:عند|على)?\s*([0-9]*\.?[0-9]+)/i);
  const noBreakMatch = text.match(/لا\s*يكسر\s*([0-9]*\.?[0-9]+)/i);

  const toNumber = (match) => {
    if (!match || !match[1]) return null;
    const value = Number(match[1]);
    return Number.isFinite(value) ? value : null;
  };

  return {
    symbol: symbolMatch?.[1]?.toUpperCase() || "",
    aboveLevel: toNumber(aboveMatch),
    resistanceLevel: toNumber(resistanceMatch),
    noBreakLevel: toNumber(noBreakMatch),
  };
};

const OrdersPage = ({ apiBase }) => {
  // --- States ---
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [symbol, setSymbol] = useState("AAPL");
  const [side, setSide] = useState("buy");
  const [quantity, setQuantity] = useState(1);
  const [orderType, setOrderType] = useState("market");
  const [executionPrice, setExecutionPrice] = useState("");
  const [stopLossPct, setStopLossPct] = useState("");
  const [trailingStopPct, setTrailingStopPct] = useState("5");
  const [recommendationText, setRecommendationText] = useState(
    "$SGN\nثبات فوق 0.80\nمقاومة عند 0.85\nلا يكسر 0.70"
  );
  const [recommendationNote, setRecommendationNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [cancellingOrderId, setCancellingOrderId] = useState(null);
  const [cancellingAll, setCancellingAll] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [availableBalance, setAvailableBalance] = useState(0);
  const [balanceSource, setBalanceSource] = useState("local");

  // --- Logic ---
  const recommendation = useMemo(() => parseAnalystRecommendation(recommendationText), [recommendationText]);

  useEffect(() => {
    const fetchOrders = async () => {
      try {
        const response = await fetch(`${apiBase}/order-executor/orders`);
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const data = await response.json();
        setOrders(Array.isArray(data) ? data : []);
      } catch (error) {
        console.error("Failed to fetch open orders:", error);
        setOrders([]);
      } finally {
        setLoading(false);
      }
    };

    const fetchBrokerAccount = async () => {
      try {
        const response = await fetch(`${apiBase}/order-executor/account-summary`);
        const data = await response.json();
        const funds = Number(data?.available_funds ?? data?.buying_power);
        if (Number.isFinite(funds) && funds >= 0) {
          setAvailableBalance(funds);
          setBalanceSource("broker");
        } else {
          setBalanceSource("local");
        }
      } catch {
        setBalanceSource("local");
      }
    };
    fetchOrders();
    fetchBrokerAccount();
    const ordersInterval = setInterval(fetchOrders, 5000);
    const interval = setInterval(fetchBrokerAccount, 5000);
    return () => {
      clearInterval(interval);
      clearInterval(ordersInterval);
    };
  }, [apiBase]);

  const applyRecommendationToOrder = () => {
    if (!recommendation.symbol) return;
    setSymbol(recommendation.symbol);
    setOrderType("limit");
    const entryPrice = recommendation.aboveLevel || 0;
    setExecutionPrice(entryPrice);

    if (recommendation.noBreakLevel && entryPrice > 0) {
      const pct = ((entryPrice - recommendation.noBreakLevel) / entryPrice) * 100;
      setStopLossPct(pct.toFixed(2));
      setTrailingStopPct("");
      setRecommendationNote(`✅ تم التعبئة: دخول ${entryPrice} | وقف ${pct.toFixed(2)}%`);
    } else {
      setRecommendationNote(`✅ تم تعبئة الرمز والسعر: ${entryPrice}`);
    }
  };

  const placeOrder = async () => {
    const normalizedSymbol = String(symbol || "").trim().toUpperCase();
    const numericQty = Math.floor(Number(quantity));
    const numericLimit = Number(executionPrice);
    const numericStopLossPct = Number(stopLossPct);
    const numericTrailingStop = Number(trailingStopPct);

    if (!normalizedSymbol) {
      setLastResult({ ok: false, error: "الرمز مطلوب" });
      return;
    }
    if (!Number.isFinite(numericQty) || numericQty <= 0) {
      setLastResult({ ok: false, error: "الكمية غير صالحة" });
      return;
    }
    if (orderType === "limit" && (!Number.isFinite(numericLimit) || numericLimit <= 0)) {
      setLastResult({ ok: false, error: "سعر التنفيذ مطلوب لأوامر Limit" });
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        symbol: normalizedSymbol,
        side,
        quantity: numericQty,
        order_type: orderType,
        limit_price: orderType === "limit" ? numericLimit : null,
        stop_loss_pct: Number.isFinite(numericStopLossPct) && numericStopLossPct > 0 ? numericStopLossPct : null,
        trailing_stop: Number.isFinite(numericTrailingStop) && numericTrailingStop > 0 ? numericTrailingStop : null,
        time_in_force: "day",
      };

      const response = await fetch(`${apiBase}/order-executor/order`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data?.detail || data?.message || `HTTP ${response.status}`);
      }

      setLastResult({ ok: true, data });

      const refresh = await fetch(`${apiBase}/order-executor/orders`);
      if (refresh.ok) {
        const list = await refresh.json();
        setOrders(Array.isArray(list) ? list : []);
      }
    } catch (error) {
      setLastResult({ ok: false, error: String(error?.message || error) });
    } finally {
      setSubmitting(false);
    }
  };

  const cancelOrder = async (order) => {
    const brokerOrderId = String(order?.broker_order_id || "").trim();
    const orderId = String(order?.order_id || "").trim();
    if (!brokerOrderId && !orderId) {
      setLastResult({ ok: false, error: "لا يوجد معرف صالح للإلغاء" });
      return;
    }

    setCancellingOrderId(brokerOrderId || orderId || "pending");
    try {
      const response = await fetch(`${apiBase}/order-executor/orders/cancel`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          broker_order_id: brokerOrderId || null,
          order_id: orderId || null,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || data?.cancelled === false) {
        throw new Error(data?.message || data?.detail || `HTTP ${response.status}`);
      }

      setLastResult({ ok: true, data });
      const refresh = await fetch(`${apiBase}/order-executor/orders`);
      if (refresh.ok) {
        const list = await refresh.json();
        setOrders(Array.isArray(list) ? list : []);
      }
    } catch (error) {
      setLastResult({ ok: false, error: String(error?.message || error) });
    } finally {
      setCancellingOrderId(null);
    }
  };

  const cancelAllOrders = async () => {
    setCancellingAll(true);
    try {
      const response = await fetch(`${apiBase}/order-executor/orders/cancel-all`, {
        method: "POST",
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data?.message || data?.detail || `HTTP ${response.status}`);
      }

      const isFullCancel = data?.status === "cancelled" || data?.status === "no_open_orders";
      setLastResult({
        ok: isFullCancel,
        data,
        error: isFullCancel ? "" : (data?.message || "تم إرسال طلب الإلغاء لكن بعض الأوامر ما زالت نشطة."),
      });

      // IBKR may take a moment to mark orders as cancelled; refresh a few times.
      for (let i = 0; i < 4; i += 1) {
        const refresh = await fetch(`${apiBase}/order-executor/orders`);
        if (refresh.ok) {
          const list = await refresh.json();
          const normalized = Array.isArray(list) ? list : [];
          setOrders(normalized);
          if (normalized.length === 0) {
            break;
          }
        }
        await new Promise((resolve) => setTimeout(resolve, 900));
      }
    } catch (error) {
      setLastResult({ ok: false, error: String(error?.message || error) });
    } finally {
      setCancellingAll(false);
    }
  };

  return (
    <div className="animate-fadeUp" dir="rtl" style={{ background: 'var(--bg)', minHeight: '100vh', padding: '20px' }}>
      <div className="card-subtitle" style={{ fontSize: 18, marginBottom: 8 }}>📋 إدارة الأوامر</div>
      <h1 style={{ fontSize: 36, fontWeight: 700, marginBottom: 28 }}>الأوامر</h1>

      {/* 🧠 توصية محلل */}
      <div className="card" style={{ marginBottom: 28, padding: 20, borderRadius: 12, border: '1px solid var(--border)' }}>
        <div className="card-title" style={{ fontSize: 20, marginBottom: 15 }}>👩🏻 توصيات حصة (إدراج سريع)</div>
        <textarea
          value={recommendationText}
          onChange={(e) => setRecommendationText(e.target.value)}
          rows={4}
          style={{ width: "auto", height: "120px", padding: 15, background: "var(--surface)", color: "var(--text)", border: "1px solid var(--border)", borderRadius: 8, marginBottom: 15,fontSize: 14, fontFamily: 'inherit', resize: 'vertical' }}
        />

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))', gap: 12, marginBottom: 15 }}>
          <div className="metric">
            <div className="metric-label">الرمز</div>
            <div className="metric-value">{recommendation.symbol || "-"}</div>
          </div>
          <div className="metric">
            <div className="metric-label">دخول</div>
            <div className="metric-value">{recommendation.aboveLevel ?? "-"}</div>
          </div>
          <div className="metric">
            <div className="metric-label">وقف</div>
            <div className="metric-value" style={{ color: "var(--danger)" }}>{recommendation.noBreakLevel ?? "-"}</div>
          </div>
        </div>

        <button className="btn btn-secondary" onClick={applyRecommendationToOrder}>
          📌 تعبئة النموذج من التوصية
        </button>
        {recommendationNote && <span style={{ marginRight: 15, color: "var(--success)", fontSize: 13 }}>{recommendationNote}</span>}
      </div>


{/* 🚀 إرسال أمر جديد - تصميم مطور */}
<div className="card"  style={{ marginBottom: 28, padding: 20, borderRadius: 12, border: '1px solid var(--border)' }}>
  <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px' }}>
    <span style={{ fontSize: '24px' }}>🚀</span>
    <h2 style={{ fontSize: '20px', fontWeight: '700', margin: 0 }}>تنفيذ أمر جديد</h2>
  </div>

  <div style={{ 
    display: "grid", 
    gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", 
    gap: "24px", 
    alignItems: "start" 
  }}>
    
    {/* القسم الأول: الرمز والنوع */}
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div>
        <div className="card-subtitle" style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px', color: 'var(--muted)' }}>الرمز</div>
        <input 
          type="text" 
          value={symbol} 
          onChange={(e) => setSymbol(e.target.value.toUpperCase())} 
          placeholder="مثال: AAPL"
          style={{ width: "100%", padding: '10px 12px', borderRadius: '8px', background: "var(--surface)", color: "var(--text)", border: "1px solid var(--border)", fontSize: '14px', outline: 'none' }} 
        />
      </div>

      <div>
        <div className="card-subtitle" style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px', color: 'var(--muted)' }}>النوع</div>
        <div style={{ display: "flex", gap: '8px', background: 'var(--surface)', padding: '4px', borderRadius: '10px', border: '1px solid var(--border)' }}>
          {['buy', 'sell'].map((s) => (
            <button 
              key={s} 
              onClick={() => setSide(s)} 
              style={{ 
                flex: 1, 
                padding: '8px', 
                borderRadius: '7px', 
                background: side === s ? (s === "buy" ? "var(--success)" : "var(--danger)") : "transparent", 
                color: side === s ? "#fff" : "var(--muted)", 
                border: "none", 
                fontWeight: "bold", 
                fontSize: '13px',
                cursor: 'pointer',
                transition: 'all 0.2s ease'
              }}>
              {s === "buy" ? "شراء" : "بيع"}
            </button>
          ))}
        </div>
      </div>
    </div>

    {/* القسم الثاني: الكمية والسعر */}
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      <div>
        <div className="card-subtitle" style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px', color: 'var(--muted)' }}>
          الكمية <span style={{ fontSize: '11px', fontWeight: 'normal' }}>(المتاح: {availableBalance.toFixed(2)}$)</span>
        </div>
        <input 
          type="number" 
          value={quantity} 
          onChange={(e) => {
            // Always keep quantity as integer >= 1
            const val = Math.max(1, Math.floor(Number(e.target.value)) || 1);
            setQuantity(val);
          }} 
          min={1}
          step={1}
          style={{ width: "100%", padding: '10px 12px', borderRadius: '8px', background: "var(--surface)", color: "var(--text)", border: "1px solid var(--border)", fontSize: '14px' }} 
        />
      </div>

      <div>
        <div className="card-subtitle" style={{ fontSize: '13px', fontWeight: '600', marginBottom: '8px', color: 'var(--muted)' }}>سعر التنفيذ (Limit)</div>
        <input 
          type="number" 
          value={executionPrice} 
          disabled={orderType === 'market'} 
          onChange={(e) => setExecutionPrice(e.target.value)} 
          style={{ width: "100%", padding: '10px 12px', borderRadius: '8px', background: orderType === 'market' ? 'var(--surface-muted)' : "var(--surface)", color: "var(--text)", border: "1px solid var(--border)", fontSize: '14px' }} 
        />
      </div>
    </div>

    {/* القسم الثالث: وقف الخسارة */}
    <div style={{ background: 'var(--surface)', padding: '16px', borderRadius: '12px', border: '1px solid var(--border)' }}>
      <div className="card-subtitle" style={{ fontSize: '13px', fontWeight: '600', marginBottom: '12px' }}>🛡️ حماية وقف الخسارة</div>
      <div style={{ display: 'flex', gap: '12px', marginBottom: '12px' }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '17px', cursor: 'pointer' }}>
          <input
            type="radio"
            name="stopType"
            checked={stopLossPct !== ""}
            onChange={() => {
              if (recommendation?.aboveLevel && recommendation?.noBreakLevel) {
                const pct = ((recommendation.aboveLevel - recommendation.noBreakLevel) / recommendation.aboveLevel) * 100;
                setStopLossPct(pct.toFixed(2));
              } else {
                setStopLossPct(stopLossPct === "" ? "1.5" : stopLossPct);
              }
              setTrailingStopPct("");
            }}
          /> ثابت (%)
        </label>
        <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '17px', cursor: 'pointer' }}>
          <input
            type="radio"
            name="stopType"
            checked={trailingStopPct !== ""}
            onChange={() => { setTrailingStopPct(trailingStopPct === "" ? "5" : trailingStopPct); setStopLossPct(""); }}
            
          /> متحرك (%)
        </label>
      </div>

      {stopLossPct !== "" && (
        <input
          type="number"
          value={stopLossPct}
          onChange={e => setStopLossPct(e.target.value)}
          placeholder="نسبة الوقف الثابت"
          style={{ width: '100%', padding: '8px 12px', borderRadius: '6px', background: 'var(--surface)', color: '#fff', border: '1px solid var(--border)', fontSize: '17px' }}
        />
      )}
      {trailingStopPct !== "" && (
        <input
          type="number"
          value={trailingStopPct}
          onChange={e => setTrailingStopPct(e.target.value)}
          placeholder="نسبة الوقف المتحرك"
          style={{ width: '100%', padding: '8px 12px', borderRadius: '6px', background: 'var(--surface)', color: '#fff', border: '1px solid var(--border)', fontSize: '17px' }}
        />
      )}
    </div>
  </div>

  {/* تذييل الكرت: المبلغ والزر */}
  <div style={{ 
    marginTop: '24px', 
    paddingTop: '20px', 
    borderTop: '1px solid var(--border)', 
    display: 'flex', 
    justifyContent: 'space-between', 
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: '16px'
  }}>
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {Number(quantity) > 0 && Number(executionPrice) > 0 ? (
        <>
          <span style={{ fontSize: '12px', fontWeight: 'bold', color: 'var(--muted)' }}>إجمالي القيمة التقديرية</span>
          <span style={{ fontSize: '18px', fontWeight: 'bold', color: 'var(--accent-2)' }}>
            {(Number(quantity) * Number(executionPrice)).toLocaleString(undefined, { maximumFractionDigits: 2 })} $
            <span style={{ fontSize: '18px', color: '#dbd8d8', marginRight: 8 }}>
              (
              {((Number(quantity) * Number(executionPrice)) * 3.75).toLocaleString(undefined, { maximumFractionDigits: 5 })}
              <img src="/images/RS1.ico" alt="ريال سعودي" style={{ height: '1.2em', verticalAlign: 'middle', marginRight: 5, display: 'inline-block' }} />
              )
            </span>
          </span>
        </>
      ) : <span style={{ fontSize: '12px', color: 'var(--muted)' }}>أدخل الكمية والسعر للحساب</span>}
    </div>

    <button
      onClick={placeOrder}
      disabled={submitting || !symbol}
      style={{
        padding: "12px 40px",
        borderRadius: "12px",
        background: side === 'buy' 
          ? 'linear-gradient(135deg, #2ecc71 0%, #27ae60 100%)' 
          : 'linear-gradient(135deg, #e74c3c 0%, #c0392b 100%)',
        color: '#fff',
        border: 'none',
        cursor: submitting ? 'not-allowed' : 'pointer',
        fontWeight: '700',
        fontSize: '16px',
        boxShadow: side === 'buy' ? '0 4px 15px rgba(46, 204, 113, 0.3)' : '0 4px 15px rgba(231, 76, 60, 0.3)',
        transition: 'transform 0.2s, box-shadow 0.2s',
        display: 'flex',
        alignItems: 'center',
        gap: '10px'
      }}
      onMouseOver={(e) => e.currentTarget.style.transform = 'translateY(-2px)'}
      onMouseOut={(e) => e.currentTarget.style.transform = 'translateY(0)'}
    >
      {submitting ? "⏳ جاري المعالجة..." : (
        <>
          <span>{side === 'buy' ? '🛒 تأكيد الشراء' : '💸 تأكيد البيع'}</span>
        </>
      )}
    </button>
  </div>
</div>

      {lastResult && (
        <div
          className="card"
          style={{
            marginTop: 16,
            marginBottom: 16,
            borderLeft: `4px solid ${lastResult.ok ? "var(--success)" : "var(--danger)"}`,
            backgroundColor: lastResult.ok ? "rgba(124, 242, 185, 0.1)" : "rgba(255, 107, 107, 0.1)",
          }}
        >
          {lastResult.ok ? (
            <div>
              ✅ تم إرسال الأمر بنجاح
              {lastResult?.data?.broker_order_id ? ` (Broker ID: ${lastResult.data.broker_order_id})` : ""}
            </div>
          ) : (
            <div>⚠️ فشل التنفيذ: {lastResult.error || "حدث خطأ غير معروف"}</div>
          )}
        </div>
      )}



      {/* 📊 الجدول */}
      <div className="card" style={{ marginTop: 32, padding: 20 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, marginBottom: 12 }}>
          <div className="card-title">📊 الأوامر المفتوحة</div>
          <button className="btn btn-ghost" onClick={cancelAllOrders} disabled={cancellingAll || orders.length === 0}>
            {cancellingAll ? "⏳ جاري إلغاء الكل..." : "🧹 إلغاء جميع الأوامر"}
          </button>
        </div>
        {loading ? <p>جاري التحميل...</p> : (
          <div className="table-container">
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ textAlign: 'right', borderBottom: '1px solid var(--border)' }}>
                  <th style={{ padding: 12 }}>الرمز</th>
                  <th style={{ padding: 12 }}>النوع</th>
                  <th style={{ padding: 12 }}>الكمية</th>
                  <th style={{ padding: 12 }}>سعر السهم الحالي</th>
                  <th style={{ padding: 12 }}>سعر أمر الشراء</th>
                  <th style={{ padding: 12 }}>الحالة</th>
                  <th style={{ padding: 12 }}>إجراء</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((order, idx) => (
                  <tr key={idx} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: 12 }}>{order.symbol}</td>
                    <td style={{ padding: 12 }}>{order.action}</td>
                    <td style={{ padding: 12 }}>{order.quantity}</td>
                    <td style={{ padding: 12 }}>{formatPrice(order.current_price)}</td>
                    <td style={{ padding: 12 }}>
                      {String(order.action || "").toUpperCase() === "BUY" ? formatPrice(order.order_price) : "-"}
                    </td>
                    <td style={{ padding: 12 }}>
                      <span className={`badge ${orderStatusBadgeClass(order.status)}`}>
                        {mapOrderStatusToArabic(order.status)}
                      </span>
                    </td>
                    <td style={{ padding: 12 }}>
                      <button className="btn-danger" disabled={cancellingOrderId != null} onClick={() => cancelOrder(order)}>
                        {cancellingOrderId ? "⏳" : "إلغاء"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default OrdersPage;