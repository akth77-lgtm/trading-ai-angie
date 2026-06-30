import { useEffect, useState } from "react";

const BROKER_SYMBOLS_SENTINEL = "__BROKER__";

const reasonToArabic = (reason) => {
  const key = String(reason || "").trim().toLowerCase();
  const map = {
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
    outside_market_hours: "خارج ساعات السوق",
    insufficient_funds: "سيولة الحساب غير كافية",
    broker_funds_unavailable: "تم منع الشراء: تعذر قراءة الرصيد الحقيقي من الوسيط",
    sharia_category_riba: "تم منع الشراء: السهم ضمن قائمة الربا",
    sharia_category_alcohol: "تم منع الشراء: السهم ضمن قائمة الخمور",
    sharia_category_pork: "تم منع الشراء: السهم ضمن قائمة لحم الخنزير",
    sharia_unknown_strict: "تم منع الشراء: التصنيف الشرعي غير معروف",
    sharia_unknown_warn: "التصنيف الشرعي غير معروف وتم السماح بالوضع المرن",
    sharia_reject_strict_mode: "تم منع الشراء: السهم غير موجود في القائمة الشرعية (Strict Mode)",
    not_in_sharia_list: "السهم غير موجود في القائمة الشرعية وتم السماح به (Flexible Mode)",
    sharia_screener_debt_equity: "تم منع الشراء: Debt/Equity تجاوز الحد الشرعي",
    sharia_screener_interest_sales: "تم منع الشراء: Interest/Sales تجاوز الحد الشرعي",
    sharia_screener_receivables_market_cap: "تم منع الشراء: Trade Receivables تجاوز الحد الشرعي",
    sharia_screener_fail: "تم منع الشراء: السهم فشل في معايير Shariah Screener",
    sharia_category_non_compliant: "تم منع الشراء: السهم غير متوافق شرعياً",
  };

  if (key.startsWith("error:")) {
    return `خطأ نظام: ${reason}`;
  }
  return map[key] || reason || "-";
};

const actionToArabic = (action) => {
  const key = String(action || "").trim().toLowerCase();
  if (key === "buy") return "شراء";
  if (key === "sell") return "بيع";
  if (key === "hold") return "انتظار";
  return action || "-";
};

const withPriorityMarker = (symbol, index) => (index === 0 ? `🔥 ${symbol}` : symbol);

const blockerToArabic = (value) => {
  const key = String(value || "").trim().toLowerCase();
  if (key === "database_unavailable") return "قاعدة البيانات غير متاحة";
  if (key === "settings_missing") return "إعدادات النظام غير موجودة";
  if (key === "ibkr_unavailable") return "اتصال IBKR غير متاح";
  return value || "حاجز غير معروف";
};

const alertSeverityToArabic = (value) => {
  const key = String(value || "").trim().toLowerCase();
  if (key === "danger") return "حرج";
  if (key === "warning") return "تحذير";
  return "معلومة";
};

const alertMessageToArabic = (alert) => {
  const id = String(alert?.id || "").trim().toLowerCase();
  if (id === "readiness-fails") return "تم رصد حالات فشل في جاهزية ANGIE";
  if (id === "autopilot-cycle-errors") {
    const error = String(alert?.error || "").trim();
    return error ? `تم رصد خطأ حالي داخل دورات ANGIE: ${error}` : "تم رصد أخطاء داخل دورات ANGIE";
  }
  if (id === "order-api-server-errors") return "تم رصد أخطاء خادمية في Order API";
  if (id === "order-api-client-errors") return "تم رصد أخطاء طلبات في Order API";
  if (id === "order-api-latency") return "متوسط زمن استجابة Order API مرتفع";
  if (id === "order-api-slowest-route") return `تم رصد مسار بطيء في Order API${alert?.route ? `: ${alert.route}` : ""}`;
  return alert?.message || "تنبيه غير معروف";
};

const SETTINGS_SECTIONS = [
  { id: "autopilot", label: "التشغيل الآلي" },
  { id: "monitoring", label: "المراقبة" },
  { id: "sharia", label: "الفلتر الشرعي" },
  { id: "account", label: "ملخص الحساب" },
  { id: "risk-controls", label: "ضبط المخاطر" },
];

const normalizeSymbolListText = (value) => value
  .split(",")
  .map((item) => item.trim().toUpperCase())
  .filter(Boolean)
  .join(", ");

const SettingsPage = ({ apiBase }) => {
  const PORTFOLIO_BALANCE_KEY = "angie_portfolio_available_balance";
  const DEFAULT_GUARDS_ALLOWLIST = "SPY, QQQ, IWM, NVDA, TSLA, AAPL, MSFT, AMZN, META, GOOGL";

  const normalizeSettings = (data) => ({
    jump_threshold: data?.jump_threshold ?? 0.02,
    stop_loss_pct: data?.stop_loss_pct ?? 1.5,
    trailing_pct: data?.trailing_pct ?? 0.5,
    max_positions: data?.max_positions ?? 3,
    base_order_qty: data?.base_order_qty ?? 1,
    max_position_qty: data?.max_position_qty ?? 10,
    filter_require_above_sma50: data?.filter_require_above_sma50 ?? true,
    filter_max_drop_pct: data?.filter_max_drop_pct ?? 0.05,
    filter_min_volume: data?.filter_min_volume ?? 25000,
    filter_max_spread_pct: data?.filter_max_spread_pct ?? 0.015,
    risk_time_stop_minutes: data?.risk_time_stop_minutes ?? 240,
    trading_allow_after_hours: data?.trading_allow_after_hours ?? false,
    trading_after_hours_allowlist: data?.trading_after_hours_allowlist || DEFAULT_GUARDS_ALLOWLIST,
    sharia_filter_enabled: data?.sharia_filter_enabled ?? true,
    sharia_unknown_mode: data?.sharia_unknown_mode || "warn",
    sharia_use_financial_screener: data?.sharia_use_financial_screener ?? true,
    sharia_debt_equity_max: data?.sharia_debt_equity_max ?? 0.33,
    sharia_interest_sales_max: data?.sharia_interest_sales_max ?? 0.05,
    sharia_receivables_market_cap_max: data?.sharia_receivables_market_cap_max ?? 0.33,
  });

  const normalizeAutopilotDraft = (data, fallback = {}) => ({
    symbolsText: Array.isArray(data?.symbols) && data.symbols.length > 0
      ? data.symbols.join(", ")
      : (fallback.symbolsText ?? ""),
    symbolSource: data?.symbol_source === "broker" ? "broker" : (fallback.symbolSource || "manual"),
    monitoringMode: data?.monitoring_mode || fallback.monitoringMode || "active_first",
    interval_seconds: data?.interval_seconds || fallback.interval_seconds || 30,
    horizon: data?.horizon || fallback.horizon || "intraday",
    lookback_points: data?.lookback_points || fallback.lookback_points || 2,
  });

  const [settings, setSettings] = useState({
    jump_threshold: 0.02,
    stop_loss_pct: 1.5,
    trailing_pct: 0.5,
    max_positions: 3,
    base_order_qty: 1,
    max_position_qty: 10,
    filter_require_above_sma50: true,
    filter_max_drop_pct: 0.05,
    filter_min_volume: 25000,
    filter_max_spread_pct: 0.015,
    risk_time_stop_minutes: 240,
    trading_allow_after_hours: false,
    trading_after_hours_allowlist: DEFAULT_GUARDS_ALLOWLIST,
    sharia_filter_enabled: true,
    sharia_unknown_mode: "warn",
    sharia_use_financial_screener: true,
    sharia_debt_equity_max: 0.33,
    sharia_interest_sales_max: 0.05,
    sharia_receivables_market_cap_max: 0.33,
  });
  const [lastSavedSettings, setLastSavedSettings] = useState(settings);
  const [availableBalance, setAvailableBalance] = useState(100000);
  const [balanceSource, setBalanceSource] = useState("local");
  const [brokerAccount, setBrokerAccount] = useState(null);
  const [autopilot, setAutopilot] = useState({
    running: false,
    symbols: [],
    symbol_source: "broker",
    monitoring_mode: "active_first",
    interval_seconds: 30,
    horizon: "intraday",
    lookback_points: 2,
    last_run_at: null,
    last_error: null,
    iteration_count: 0,
    last_results: [],
  });
  const [autopilotDraft, setAutopilotDraft] = useState({
    symbolsText: "",
    symbolSource: "broker",
    monitoringMode: "active_first",
    interval_seconds: 30,
    horizon: "intraday",
    lookback_points: 2,
  });
  const [lastSyncedAutopilotDraft, setLastSyncedAutopilotDraft] = useState(autopilotDraft);
  const [autopilotDraftDirty, setAutopilotDraftDirty] = useState(false);
  const [brokerActivityPreview, setBrokerActivityPreview] = useState([]);
  const [autopilotHistory, setAutopilotHistory] = useState({
    cycleCount: 0,
    lastRunAt: null,
  });

  const [editMode, setEditMode] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [autopilotBusy, setAutopilotBusy] = useState(false);
  const [autopilotReadiness, setAutopilotReadiness] = useState({
    ready: null,
    db_connected: false,
    settings_exists: false,
    ib_enabled: false,
    ib_connected: null,
    blockers: [],
  });
  const [monitoring, setMonitoring] = useState({
    status: "idle",
    error: "",
    key_metrics: {
      autopilot_cycles_total: 0,
      autopilot_cycle_errors_total: 0,
      trade_blocked_total: 0,
      readiness_fail_total: 0,
      order_api_requests_total: 0,
      order_api_errors_total: 0,
      order_api_client_errors_total: 0,
      order_api_server_errors_total: 0,
      order_api_avg_latency_ms: 0,
      order_api_max_latency_ms: 0,
    },
    alerts: [],
    generated_at: null,
    request_stats: [],
  });

  const hasShariaUnsavedChanges = (() => {
    const lhs = {
      sharia_filter_enabled: Boolean(settings.sharia_filter_enabled),
      sharia_unknown_mode: String(settings.sharia_unknown_mode || "warn"),
      sharia_use_financial_screener: Boolean(settings.sharia_use_financial_screener),
      sharia_debt_equity_max: Number(settings.sharia_debt_equity_max),
      sharia_interest_sales_max: Number(settings.sharia_interest_sales_max),
      sharia_receivables_market_cap_max: Number(settings.sharia_receivables_market_cap_max),
    };

    const rhs = {
      sharia_filter_enabled: Boolean(lastSavedSettings.sharia_filter_enabled),
      sharia_unknown_mode: String(lastSavedSettings.sharia_unknown_mode || "warn"),
      sharia_use_financial_screener: Boolean(lastSavedSettings.sharia_use_financial_screener),
      sharia_debt_equity_max: Number(lastSavedSettings.sharia_debt_equity_max),
      sharia_interest_sales_max: Number(lastSavedSettings.sharia_interest_sales_max),
      sharia_receivables_market_cap_max: Number(lastSavedSettings.sharia_receivables_market_cap_max),
    };

    return JSON.stringify(lhs) !== JSON.stringify(rhs);
  })();

  useEffect(() => {
    const fetchSettings = async () => {
      try {
        const response = await fetch(`${apiBase}/database/settings/current`);
        if (response.ok) {
          const data = await response.json();
          if (data) {
            const normalized = normalizeSettings(data);
            setSettings(normalized);
            setLastSavedSettings(normalized);
            // Restore saved autopilot settings if autopilot is not running
            if (data.autopilot_symbols) {
              const nextDraft = {
                symbolsText: data.autopilot_symbols === BROKER_SYMBOLS_SENTINEL ? "" : data.autopilot_symbols,
                symbolSource: data.autopilot_symbols === BROKER_SYMBOLS_SENTINEL ? "broker" : "manual",
                monitoringMode: data.autopilot_monitoring_mode || "active_first",
                interval_seconds: data.autopilot_interval_seconds || 30,
                horizon: data.autopilot_horizon || "intraday",
                lookback_points: data.autopilot_lookback_points || 2,
              };
              setAutopilotDraft(nextDraft);
              setLastSyncedAutopilotDraft(nextDraft);
            }
          }
        }
      } catch (error) {
        console.error("Failed to fetch settings:", error);
      }
    };

    const fetchAutopilot = async () => {
      try {
        const response = await fetch(`${apiBase}/angie-engine/autopilot/status`);
        if (!response.ok) return;
        const data = await response.json();
        setAutopilot(data);
        if (!autopilotDraftDirty) {
          const nextDraft = normalizeAutopilotDraft(data, autopilotDraft);
          setAutopilotDraft(nextDraft);
          setLastSyncedAutopilotDraft(nextDraft);
        }
      } catch (error) {
        console.error("Failed to fetch autopilot status:", error);
      }
    };

    const fetchAutopilotReadiness = async () => {
      try {
        const response = await fetch(`${apiBase}/angie-engine/autopilot/readiness`);
        if (!response.ok) return;
        const data = await response.json();
        if (!data || typeof data !== "object") return;
        setAutopilotReadiness({
          ready: Boolean(data.ready),
          db_connected: Boolean(data.db_connected),
          settings_exists: Boolean(data.settings_exists),
          ib_enabled: Boolean(data.ib_enabled),
          ib_connected: data.ib_connected == null ? null : Boolean(data.ib_connected),
          blockers: Array.isArray(data.blockers) ? data.blockers : [],
        });
      } catch (error) {
        console.error("Failed to fetch autopilot readiness:", error);
      }
    };

    const fetchMonitoring = async () => {
      try {
        const response = await fetch(`${apiBase}/monitoring/metrics`);
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const data = await response.json();
        if (!data || typeof data !== "object") {
          throw new Error("Invalid monitoring payload");
        }
        const requestStats = Array.isArray(data?.order_request_stats)
          ? data.order_request_stats.map((item) => ({
            route: String(item.route || "-"),
            count: Number(item.count || 0),
            error_count: Number(item.error_count || 0),
            client_error_count: Number(item.client_error_count || 0),
            server_error_count: Number(item.server_error_count || 0),
            avg_latency_ms: Number(item.avg_latency_ms || 0),
            max_latency_ms: Number(item.max_latency_ms || 0),
          }))
          : [];
        setMonitoring({
          status: "ready",
          error: "",
          key_metrics: {
            autopilot_cycles_total: Number(data?.key_metrics?.autopilot_cycles_total || 0),
            autopilot_cycle_errors_total: Number(data?.key_metrics?.autopilot_cycle_errors_total || 0),
            trade_blocked_total: Number(data?.key_metrics?.trade_blocked_total || 0),
            readiness_fail_total: Number(data?.key_metrics?.readiness_fail_total || 0),
            order_api_requests_total: Number(data?.key_metrics?.order_api_requests_total || 0),
            order_api_errors_total: Number(data?.key_metrics?.order_api_errors_total || 0),
            order_api_client_errors_total: Number(data?.key_metrics?.order_api_client_errors_total || 0),
            order_api_server_errors_total: Number(data?.key_metrics?.order_api_server_errors_total || 0),
            order_api_avg_latency_ms: Number(data?.key_metrics?.order_api_avg_latency_ms || 0),
            order_api_max_latency_ms: Number(data?.key_metrics?.order_api_max_latency_ms || 0),
          },
          alerts: Array.isArray(data?.alerts) ? data.alerts : [],
          generated_at: data?.generated_at || null,
          request_stats: requestStats,
        });
      } catch (error) {
        console.error("Failed to fetch monitoring metrics:", error);
        setMonitoring((prev) => ({
          ...prev,
          status: "error",
          error: "تعذر جلب بيانات المراقبة من الخادم.",
        }));
      }
    };

    const fetchBrokerSymbols = async () => {
      try {
        const response = await fetch(`${apiBase}/market-data/broker-activity?limit=20`);
        if (!response.ok) return;
        const data = await response.json();
        setBrokerActivityPreview(Array.isArray(data) ? data : []);
      } catch (error) {
        console.error("Failed to fetch broker symbols:", error);
      }
    };

    const fetchBrokerAccount = async () => {
      try {
        const response = await fetch(`${apiBase}/order-executor/account-summary`);
        if (!response.ok) {
          setBalanceSource("local");
          return;
        }
        const data = await response.json();
        setBrokerAccount(data || null);

        const availableFunds = Number(data?.available_funds);
        if (Number.isFinite(availableFunds) && availableFunds >= 0) {
          setAvailableBalance(availableFunds);
          setBalanceSource("broker");
          return;
        }

        const buyingPower = Number(data?.buying_power);
        if (Number.isFinite(buyingPower) && buyingPower >= 0) {
          setAvailableBalance(buyingPower);
          setBalanceSource("broker");
          return;
        }

        setBalanceSource("local");
      } catch (error) {
        console.error("Failed to fetch broker account summary:", error);
        setBalanceSource("local");
      }
    };

    const fetchAutopilotHistory = async () => {
      try {
        const response = await fetch(`${apiBase}/database/angie-logs?limit=200&offset=0`);
        if (!response.ok) return;
        const data = await response.json();
        const logs = Array.isArray(data) ? data : [];
        const cycleLogs = logs.filter((item) => {
          const eventType = String(item?.event_type || "").trim().toLowerCase();
          return eventType === "cycle_end" || eventType === "cycle_start";
        });
        const completedCycles = logs.filter((item) => String(item?.event_type || "").trim().toLowerCase() === "cycle_end");
        setAutopilotHistory({
          cycleCount: completedCycles.length || cycleLogs.length || 0,
          lastRunAt: cycleLogs[0]?.created_at || null,
        });
      } catch (error) {
        console.error("Failed to fetch autopilot history:", error);
      }
    };

    const storedBalance = Number(localStorage.getItem(PORTFOLIO_BALANCE_KEY));
    if (Number.isFinite(storedBalance) && storedBalance > 0) {
      setAvailableBalance(storedBalance);
    }

    fetchSettings();
    fetchAutopilot();
    fetchAutopilotReadiness();
    fetchMonitoring();
    fetchBrokerAccount();
    fetchBrokerSymbols();
    fetchAutopilotHistory();

    const autopilotInterval = setInterval(fetchAutopilot, 5000);
    const readinessInterval = setInterval(fetchAutopilotReadiness, 5000);
    const monitoringInterval = setInterval(fetchMonitoring, 5000);
    const accountInterval = setInterval(fetchBrokerAccount, 5000);
    const brokerSymbolsInterval = setInterval(fetchBrokerSymbols, 30000);
    const autopilotHistoryInterval = setInterval(fetchAutopilotHistory, 15000);
    return () => {
      clearInterval(autopilotInterval);
      clearInterval(readinessInterval);
      clearInterval(monitoringInterval);
      clearInterval(accountInterval);
      clearInterval(brokerSymbolsInterval);
      clearInterval(autopilotHistoryInterval);
    };
  }, [apiBase, autopilotDraftDirty]);

  const displayedIterationCount = Math.max(
    Number(autopilot.iteration_count || 0),
    Number(monitoring.key_metrics.autopilot_cycles_total || 0),
    Number(autopilotHistory.cycleCount || 0),
  );
  const displayedLastRunAt = autopilot.last_run_at || autopilotHistory.lastRunAt || null;
  const readinessKnown = autopilotReadiness.ready !== null;
  const readinessReady = autopilotReadiness.ready === true;

  const handleChange = (key, value) => {
    setSettings((prev) => ({
      ...prev,
      [key]: Number(value),
    }));
  };

  const setSettingsField = (key, value) => {
    if (!editMode) {
      setEditMode(true);
    }
    setSettings((prev) => ({
      ...prev,
      [key]: value,
    }));
  };

  const handleSave = async () => {
    try {
      setSaveError("");
      const response = await fetch(`${apiBase}/database/settings/current`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          jump_threshold: Number(settings.jump_threshold),
          stop_loss_pct: Number(settings.stop_loss_pct),
          trailing_pct: Number(settings.trailing_pct),
          max_positions: Number(settings.max_positions),
          base_order_qty: Number(settings.base_order_qty),
          max_position_qty: Number(settings.max_position_qty),
          filter_require_above_sma50: Boolean(settings.filter_require_above_sma50),
          filter_max_drop_pct: Number(settings.filter_max_drop_pct),
          filter_min_volume: Number(settings.filter_min_volume),
          filter_max_spread_pct: Number(settings.filter_max_spread_pct),
          risk_time_stop_minutes: Number(settings.risk_time_stop_minutes),
          trading_allow_after_hours: Boolean(settings.trading_allow_after_hours),
          trading_after_hours_allowlist: String(settings.trading_after_hours_allowlist || ""),
          sharia_filter_enabled: Boolean(settings.sharia_filter_enabled),
          sharia_unknown_mode: String(settings.sharia_unknown_mode || "warn"),
          sharia_use_financial_screener: Boolean(settings.sharia_use_financial_screener),
          sharia_debt_equity_max: Number(settings.sharia_debt_equity_max),
          sharia_interest_sales_max: Number(settings.sharia_interest_sales_max),
          sharia_receivables_market_cap_max: Number(settings.sharia_receivables_market_cap_max),
          autopilot_symbols: autopilotDraft.symbolSource === "broker"
            ? BROKER_SYMBOLS_SENTINEL
            : (autopilotDraft.symbolsText.trim() || null),
          autopilot_monitoring_mode: autopilotDraft.monitoringMode || "active_first",
          autopilot_interval_seconds: Number(autopilotDraft.interval_seconds) || 30,
          autopilot_horizon: autopilotDraft.horizon || "intraday",
          autopilot_lookback_points: Number(autopilotDraft.lookback_points) || 2,
        }),
      });

      if (!response.ok) {
        const errorText = await response.text();
        throw new Error(errorText || `HTTP ${response.status}`);
      }

      const data = await response.json();
      const normalized = normalizeSettings(data);
      setSettings(normalized);
      setLastSavedSettings(normalized);
      setLastSyncedAutopilotDraft({ ...autopilotDraft });

      if (balanceSource !== "broker") {
        localStorage.setItem(PORTFOLIO_BALANCE_KEY, String(Number(availableBalance)));
      }
      setAutopilotDraftDirty(false);
      setEditMode(false);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (error) {
      console.error("Failed to save settings:", error);
      setSaveError("فشل حفظ الإعدادات. تحقق من القيم ثم أعد المحاولة.");
    }
  };

  const setAutopilotField = (key, value) => {
    setAutopilotDraftDirty(true);
    setAutopilotDraft((prev) => ({ ...prev, [key]: value }));
  };

  const handleCancelEdit = () => {
    setSettings(lastSavedSettings);
    setAutopilotDraft(lastSyncedAutopilotDraft);
    setAutopilotDraftDirty(false);
    setSaveError("");
    setEditMode(false);
  };

  const buildAutopilotPayload = () => ({
    symbols: autopilotDraft.symbolSource === "broker"
      ? []
      : autopilotDraft.symbolsText
        .split(",")
        .map((value) => value.trim().toUpperCase())
        .filter(Boolean),
    symbol_source: autopilotDraft.symbolSource === "broker" ? "broker" : "manual",
    monitoring_mode: autopilotDraft.monitoringMode || "active_first",
    interval_seconds: Number(autopilotDraft.interval_seconds) || 30,
    horizon: autopilotDraft.horizon || "intraday",
    lookback_points: Number(autopilotDraft.lookback_points) || 2,
  });

  const controlAutopilot = async (action) => {
    if ((action === "start" || action === "run-once") && !readinessReady) {
      return;
    }

    setAutopilotBusy(true);
    try {
      const options = action === "stop"
        ? { method: "POST" }
        : {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(buildAutopilotPayload()),
          };
      const response = await fetch(`${apiBase}/angie-engine/autopilot/${action}`, options);
      const data = await response.json();
      if (response.ok) {
        setAutopilot(data);
        setAutopilotDraftDirty(false);
        setAutopilotDraft((prev) => ({
          ...prev,
          symbolsText: Array.isArray(data.symbols) && data.symbols.length > 0 ? data.symbols.join(", ") : prev.symbolsText,
          symbolSource: data.symbol_source === "broker" ? "broker" : "manual",
          monitoringMode: data.monitoring_mode || prev.monitoringMode,
          interval_seconds: data.interval_seconds || prev.interval_seconds,
          horizon: data.horizon || prev.horizon,
          lookback_points: data.lookback_points || prev.lookback_points,
        }));
      }
    } catch (error) {
      console.error(`Failed to ${action} autopilot:`, error);
    } finally {
      setAutopilotBusy(false);
    }
  };

  return (
    <div className="animate-fadeUp settings-page">
      <div className="settings-hero">
        <div className="settings-hero-copy">
          <div className="card-subtitle">💳 المحفظة الرقمية</div>
          <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "12px" }}>إعدادات المحفظة والتداول</h1>
          <p style={{ color: "var(--muted)", marginBottom: "18px", lineHeight: 1.8 }}>
            ضبط التشغيل الآلي، حواجز الحماية، الفلتر الشرعي، وملخص الحساب من شاشة واحدة أوضح وأسهل للمراجعة.
          </p>
          <div className="settings-hero-pills">
            <span className={`settings-pill ${editMode ? "active" : ""}`}>
              {editMode ? "وضع التعديل مفعل" : "وضع المراجعة"}
            </span>
            <span className={`settings-pill ${!readinessKnown ? "ghost" : readinessReady ? "success" : "danger"}`}>
              {!readinessKnown ? "جاري التحقق من جاهزية ANGIE" : readinessReady ? "ANGIE جاهز" : "ANGIE غير جاهز"}
            </span>
            <span className="settings-pill">
              {balanceSource === "broker" ? "الرصيد من IBKR" : "الرصيد محلي"}
            </span>
          </div>
        </div>

        <div className="settings-hero-panel">
          <div className="settings-panel-label">نظرة سريعة</div>
          <div className="settings-summary-grid">
            <div className="metric">
              <div className="metric-label">جاهزية التشغيل</div>
              <div className="metric-value" style={{ color: !readinessKnown ? "var(--muted)" : readinessReady ? "var(--success)" : "var(--danger)", fontSize: "22px" }}>
                {!readinessKnown ? "جاري التحقق" : readinessReady ? "جاهز" : "معلّق"}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">الحالة الحالية</div>
              <div className="metric-value" style={{ color: autopilot.running ? "var(--success)" : "var(--muted)", fontSize: "22px" }}>
                {autopilot.running ? "تشغيل" : "توقف"}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">المراقبة</div>
              <div className="metric-value" style={{ color: "var(--info)", fontSize: "22px" }}>
                {`الدورات: ${monitoring.key_metrics.autopilot_cycles_total} | الأخطاء: ${monitoring.key_metrics.autopilot_cycle_errors_total} | الحواجز: ${monitoring.key_metrics.trade_blocked_total}`}
              </div>
            </div>
            <div className="metric">
              <div className="metric-label">المراكز المسموح بها</div>
              <div className="metric-value" style={{ fontSize: "22px" }}>
                {settings.max_positions}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="settings-section-nav">
        {SETTINGS_SECTIONS.map((section) => (
          <a key={section.id} href={`#${section.id}`} className="settings-section-link">
            {section.label}
          </a>
        ))}
      </div>

      <div className="settings-action-bar">
        <div>
          <div className="settings-panel-label">إدارة الصفحة</div>
          <div className="settings-action-text">
            {editMode
              ? "أنت في وضع التعديل. احفظ التغييرات بعد مراجعة الحواجز وقيم المخاطر."
              : "الصفحة في وضع آمن للقراءة. انتقل لوضع التعديل فقط عند الحاجة."}
          </div>
        </div>
        <div className="settings-actions">
          {!editMode ? (
            <button
              onClick={() => setEditMode(true)}
              style={{
                padding: "12px 24px",
                backgroundColor: "var(--accent)",
                color: "var(--bg)",
                border: "none",
                borderRadius: "10px",
                fontWeight: "600",
                cursor: "pointer",
                fontSize: "14px",
              }}
            >
              ✏️ تعديل الإعدادات
            </button>
          ) : (
            <>
              <button
                onClick={handleSave}
                style={{
                  padding: "12px 24px",
                  backgroundColor: "var(--success)",
                  color: "var(--bg)",
                  border: "none",
                  borderRadius: "10px",
                  fontWeight: "600",
                  cursor: "pointer",
                  fontSize: "14px",
                }}
              >
                💾 حفظ التغييرات
              </button>
              <button
                onClick={handleCancelEdit}
                style={{
                  padding: "12px 24px",
                  backgroundColor: "rgba(255, 255, 255, 0.1)",
                  color: "white",
                  border: "1px solid var(--border)",
                  borderRadius: "10px",
                  fontWeight: "600",
                  cursor: "pointer",
                  fontSize: "14px",
                }}
              >
                ❌ إلغاء
              </button>
            </>
          )}
        </div>
      </div>

      <div id="autopilot" className="card" style={{ marginBottom: "24px" }}>
        <div className="settings-section-head">
          <div>
            <div className="settings-panel-label">التشغيل الآلي</div>
            <div className="card-title" style={{ marginBottom: "6px" }}>🤖 تشغيل ANGIE التلقائي</div>
            <div className="settings-section-text">يمكنك توجيه المراقبة نحو الأسهم الأكثر نشاطاً أولاً أو تشغيل مراقبة عامة للرموز المتاحة.</div>
          </div>
          <div className={`badge ${autopilot.running ? "success" : "ghost"}`}>
            {autopilot.running ? "قيد التشغيل" : "متوقف"}
          </div>
        </div>

        <div className="card-grid" style={{ marginTop: "20px", marginBottom: "20px" }}>
          <div className="metric">
            <div className="metric-label">الحالة</div>
            <div className="metric-value" style={{ color: autopilot.running ? "var(--success)" : "var(--danger)", fontSize: "22px" }}>
              {autopilot.running ? "يعمل" : "متوقف"}
            </div>
          </div>

          <div className="metric">
            <div className="metric-label">عدد الدورات</div>
            <div className="metric-value" style={{ fontSize: "22px" }}>{displayedIterationCount}</div>
          </div>

          <div className="metric">
            <div className="metric-label">آخر تشغيل</div>
            <div className="metric-value" style={{ fontSize: "18px", color: "var(--accent-2)" }}>
              {displayedLastRunAt ? new Date(displayedLastRunAt).toLocaleString("ar-SA") : "-"}
            </div>
          </div>

          <div className="metric">
            <div className="metric-label">جاهزية التشغيل</div>
            <div
              className="metric-value"
              style={{
                color: !readinessKnown ? "var(--muted)" : readinessReady ? "var(--success)" : "var(--danger)",
                fontSize: "18px",
              }}
            >
              {!readinessKnown ? "جاري التحقق" : readinessReady ? "جاهز" : "غير جاهز"}
            </div>
          </div>
        </div>

        {readinessKnown && !readinessReady && (
          <div className="settings-alert danger" style={{ marginBottom: "14px" }}>
            لا يمكن تشغيل ANGIE الآن بسبب: {autopilotReadiness.blockers.map(blockerToArabic).join("، ")}
          </div>
        )}

        <div className="settings-subsection">
          <div className="settings-subsection-title">مصادر المراقبة وإيقاع التنفيذ</div>
          <div className="settings-subsection-text">هذه المجموعة تحدد مصدر الرموز، وضع المتابعة، والفاصل الزمني الذي يعمل به ANGIE.</div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "16px" }}>
          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>مصدر الرموز</div>
            <select
              value={autopilotDraft.symbolSource}
              onChange={(e) => setAutopilotField("symbolSource", e.target.value)}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="manual">إدخال يدوي</option>
              <option value="broker">الأسهم الأكثر نشاطاً (IBKR)</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>نمط المراقبة</div>
            <select
              value={autopilotDraft.monitoringMode}
              onChange={(e) => setAutopilotField("monitoringMode", e.target.value)}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="active_first">تركيز على الأكثر نشاطاً أولاً</option>
              <option value="general">مراقبة عامة</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>الرموز</div>
            <input
              type="text"
              value={autopilotDraft.symbolsText}
              onChange={(e) => setAutopilotField("symbolsText", e.target.value)}
              disabled={autopilotDraft.symbolSource === "broker"}
              placeholder={autopilotDraft.symbolSource === "broker" ? "سيتم الجلب تلقائياً من IBKR" : "AAPL, TSLA, MSFT"}
              style={{
                padding: "10px 12px",
                backgroundColor: autopilotDraft.symbolSource === "broker" ? "rgba(255, 255, 255, 0.02)" : "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: autopilotDraft.symbolSource === "broker" ? "var(--muted)" : "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
            {autopilotDraft.symbolSource === "broker" && (
              <div style={{ marginTop: "8px", color: "var(--muted)", fontSize: "12px" }}>
                سيتم مراقبة أعلى {brokerActivityPreview.length || autopilot.symbols.length || 0} سهم نشاطاً من IBKR
                {brokerActivityPreview.length > 0
                  ? `: ${brokerActivityPreview
                    .slice(0, 8)
                    .map((item, index) => `${withPriorityMarker(item.symbol, index)} (${Number(item.activity_pct || 0).toFixed(0)}%)`)
                    .join(", ")}${brokerActivityPreview.length > 8 ? "..." : ""}`
                  : ""}
              </div>
            )}
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>الفاصل الزمني (ثانية)</div>
            <input
              type="number"
              min="5"
              value={autopilotDraft.interval_seconds}
              onChange={(e) => setAutopilotField("interval_seconds", Number(e.target.value))}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>الأفق</div>
            <select
              value={autopilotDraft.horizon}
              onChange={(e) => setAutopilotField("horizon", e.target.value)}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="intraday">intraday</option>
              <option value="swing">swing</option>
              <option value="scalp">scalp</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>عدد نقاط المقارنة</div>
            <input
              type="number"
              min="2"
              value={autopilotDraft.lookback_points}
              onChange={(e) => setAutopilotField("lookback_points", Number(e.target.value))}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

        </div>

        <div className="settings-subsection">
          <div className="settings-subsection-title">حواجز الحماية والتنفيذ</div>
          <div className="settings-subsection-text">هذه القيم تمنع الدخول غير الآمن وتتحكم في سياسات التداول خارج ساعات السوق.</div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "16px" }}>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>فلتر متوسط 50 يوم</div>
            <select
              value={settings.filter_require_above_sma50 ? "on" : "off"}
              onChange={(e) => handleChange("filter_require_above_sma50", e.target.value === "on" ? 1 : 0)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="on">مفعّل (منع الشراء أسفل SMA50)</option>
              <option value="off">معطّل</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>حد الهبوط الحاد (%)</div>
            <input
              type="number"
              step="0.1"
              min="0"
              value={Number(settings.filter_max_drop_pct || 0) * 100}
              onChange={(e) => handleChange("filter_max_drop_pct", Number(e.target.value) / 100)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>أدنى سيولة (Volume/دقيقة)</div>
            <input
              type="number"
              min="0"
              value={settings.filter_min_volume}
              onChange={(e) => handleChange("filter_min_volume", e.target.value)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>أقصى سبريد (%)</div>
            <input
              type="number"
              step="0.1"
              min="0"
              value={Number(settings.filter_max_spread_pct || 0) * 100}
              onChange={(e) => handleChange("filter_max_spread_pct", Number(e.target.value) / 100)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>Time Stop (دقيقة)</div>
            <input
              type="number"
              min="0"
              value={settings.risk_time_stop_minutes}
              onChange={(e) => handleChange("risk_time_stop_minutes", e.target.value)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>السماح بالتداول بعد الإغلاق</div>
            <select
              value={settings.trading_allow_after_hours ? "on" : "off"}
              onChange={(e) => handleChange("trading_allow_after_hours", e.target.value === "on" ? 1 : 0)}
              disabled={!editMode}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="off">ممنوع (إلا بيع المراكز المفتوحة والـ allowlist)</option>
              <option value="on">مسموح</option>
            </select>
          </div>

          <div style={{ gridColumn: "1 / -1" }}>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>قائمة استثناءات التداول بعد الإغلاق (رموز مفصولة بفواصل)</div>
            <input
              type="text"
              value={settings.trading_after_hours_allowlist}
              onChange={(e) => setSettings((prev) => ({ ...prev, trading_after_hours_allowlist: e.target.value }))}
              disabled={!editMode}
              placeholder="SPY, QQQ, IWM, NVDA"
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>
        </div>

        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginTop: "20px" }}>
          <button className="btn btn-primary" disabled={autopilotBusy || !readinessReady} onClick={() => controlAutopilot("start")}>
            ▶️ تشغيل تلقائي
          </button>
          <button className="btn btn-secondary" disabled={autopilotBusy || !readinessReady} onClick={() => controlAutopilot("run-once")}>
            🔁 تشغيل دورة واحدة
          </button>
          <button className="btn btn-ghost" disabled={autopilotBusy} onClick={() => controlAutopilot("stop")}>
            ⏹️ إيقاف
          </button>
        </div>

        {autopilot.last_error && (
          <div style={{ marginTop: "16px", color: "var(--danger)", fontSize: "13px" }}>
            آخر خطأ: {autopilot.last_error}
          </div>
        )}

        {Array.isArray(autopilot.last_results) && autopilot.last_results.length > 0 && (
          <div className="table-container" style={{ marginTop: "20px" }}>
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>الإجراء</th>
                  <th>الثقة</th>
                  <th>السعر</th>
                  <th>RSI</th>
                  <th>ATR%</th>
                  <th>التذبذب</th>
                  <th>السبب</th>
                </tr>
              </thead>
              <tbody>
                {autopilot.last_results.map((item, index) => (
                  <tr key={`${item.symbol}-${index}`}>
                    <td style={{ fontWeight: "600", color: index === 0 ? "var(--warning)" : "var(--accent)" }}>
                      {withPriorityMarker(item.symbol, index)}
                    </td>
                    <td>
                      <span className={`badge ${item.action === "buy" ? "success" : item.action === "sell" ? "danger" : "ghost"}`}>
                        {actionToArabic(item.action)}
                      </span>
                    </td>
                    <td>{Number(item.confidence || 0).toFixed(2)}</td>
                    <td>{item.price ? `$${Number(item.price).toFixed(2)}` : "-"}</td>
                    <td>{item.rsi != null ? Number(item.rsi).toFixed(1) : "-"}</td>
                    <td>{item.atr_pct != null ? `${(Number(item.atr_pct) * 100).toFixed(2)}%` : "-"}</td>
                    <td>{item.volatility_pct != null ? `${(Number(item.volatility_pct) * 100).toFixed(2)}%` : "-"}</td>
                    <td style={{ color: "var(--muted)" }}>{reasonToArabic(item.reason)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div id="monitoring" className="card" style={{ marginBottom: "24px" }}>
        <div className="settings-section-head">
          <div>
            <div className="settings-panel-label">المراقبة التشغيلية</div>
            <div className="card-title" style={{ marginBottom: "6px" }}>📈 مراقبة النظام</div>
            <div className="settings-section-text">مؤشرات حية لمسارات التشغيل الأساسية والتنبيهات الفعالة.</div>
          </div>
          <div className={`badge ${monitoring.status === "error" ? "danger" : "ghost"}`}>
            {monitoring.status === "error" ? "اتصال متعثر" : "تحديث مستمر"}
          </div>
        </div>

        <div className="card-grid" style={{ marginTop: "20px", marginBottom: "14px" }}>
          <div className="metric">
            <div className="metric-label">دورات Autopilot</div>
            <div className="metric-value" style={{ fontSize: "20px" }}>
              {monitoring.key_metrics.autopilot_cycles_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">أخطاء الدورات</div>
            <div className="metric-value" style={{ fontSize: "20px", color: monitoring.key_metrics.autopilot_cycle_errors_total > 0 ? "var(--danger)" : "var(--success)" }}>
              {monitoring.key_metrics.autopilot_cycle_errors_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">الصفقات المحجوبة</div>
            <div className="metric-value" style={{ fontSize: "20px" }}>
              {monitoring.key_metrics.trade_blocked_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">فشل الجاهزية</div>
            <div className="metric-value" style={{ fontSize: "20px", color: monitoring.key_metrics.readiness_fail_total > 0 ? "var(--warning)" : "var(--success)" }}>
              {monitoring.key_metrics.readiness_fail_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">طلبات Order API</div>
            <div className="metric-value" style={{ fontSize: "20px" }}>
              {monitoring.key_metrics.order_api_requests_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">أخطاء Order API</div>
            <div className="metric-value" style={{ fontSize: "20px", color: monitoring.key_metrics.order_api_errors_total > 0 ? "var(--danger)" : "var(--success)" }}>
              {monitoring.key_metrics.order_api_errors_total}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">متوسط زمن API (ms)</div>
            <div className="metric-value" style={{ fontSize: "20px", color: monitoring.key_metrics.order_api_avg_latency_ms >= 1500 ? "var(--warning)" : "var(--accent)" }}>
              {monitoring.key_metrics.order_api_avg_latency_ms.toFixed(0)}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">أعلى زمن API (ms)</div>
            <div className="metric-value" style={{ fontSize: "20px", color: monitoring.key_metrics.order_api_max_latency_ms >= 2500 ? "var(--warning)" : "var(--accent-2)" }}>
              {monitoring.key_metrics.order_api_max_latency_ms.toFixed(0)}
            </div>
          </div>
        </div>

        {monitoring.error && (
          <div className="settings-alert danger" style={{ marginBottom: "12px" }}>
            {monitoring.error}
          </div>
        )}

        {Array.isArray(monitoring.alerts) && monitoring.alerts.length > 0 ? (
          <div className="settings-alert-list">
            {monitoring.alerts.map((alert, index) => (
              <div
                key={`${alert.id || "alert"}-${index}`}
                className={`settings-alert ${String(alert.severity || "").toLowerCase() === "danger" ? "danger" : "warning"}`}
              >
                <strong>{alertSeverityToArabic(alert.severity)}</strong>
                {" "}- {alertMessageToArabic(alert)}
                {alert.value != null ? ` (القيمة: ${alert.value})` : ""}
              </div>
            ))}
          </div>
        ) : (
          <div className="settings-alert success" style={{ marginTop: "8px" }}>
            لا توجد تنبيهات فعالة حالياً.
          </div>
        )}

        <div style={{ marginTop: "10px", color: "var(--muted)", fontSize: "12px" }}>
          آخر تحديث: {monitoring.generated_at ? new Date(monitoring.generated_at).toLocaleString("ar-SA") : "-"}
        </div>

        {Array.isArray(monitoring.request_stats) && monitoring.request_stats.length > 0 && (
          <div className="table-container" style={{ marginTop: "18px" }}>
            <table>
              <thead>
                <tr>
                  <th>المسار</th>
                  <th>الطلبات</th>
                  <th>أخطاء 4xx</th>
                  <th>أخطاء 5xx</th>
                  <th>متوسط ms</th>
                  <th>أقصى ms</th>
                </tr>
              </thead>
              <tbody>
                {monitoring.request_stats.map((item) => (
                  <tr key={item.route}>
                    <td style={{ color: "var(--muted)", direction: "ltr", textAlign: "left" }}>{item.route}</td>
                    <td>{item.count}</td>
                    <td style={{ color: item.client_error_count > 0 ? "var(--warning)" : "var(--muted)" }}>{item.client_error_count}</td>
                    <td style={{ color: item.server_error_count > 0 ? "var(--danger)" : "var(--muted)" }}>{item.server_error_count}</td>
                    <td>{item.avg_latency_ms.toFixed(0)}</td>
                    <td>{item.max_latency_ms.toFixed(0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div id="sharia" className="card" style={{ marginBottom: "24px" }}>
        <div className="settings-section-head">
          <div>
            <div className="settings-panel-label">الامتثال الشرعي</div>
            <div className="card-title" style={{ marginBottom: "6px" }}>🕌 الفلتر الشرعي للـ Autopilot</div>
            <div className="settings-section-text">يمنع شراء الأسهم غير الشرعية ضمن قوائم الربا والخمور ولحم الخنزير، مع السماح للوضع المرن للأسهم غير المصنفة.</div>
          </div>
          <div className={`badge ${settings.sharia_filter_enabled ? "success" : "ghost"}`}>
            {settings.sharia_filter_enabled ? "الحماية مفعلة" : "الحماية متوقفة"}
          </div>
        </div>
        {hasShariaUnsavedChanges && (
          <div className="settings-alert warning" style={{ marginTop: "10px", marginBottom: "4px" }}>
            لديك تغييرات غير محفوظة في إعدادات الفلتر الشرعي.
          </div>
        )}

        <div className="card-grid" style={{ marginTop: "20px", marginBottom: "20px" }}>
          <div className="metric">
            <div className="metric-label">حالة الفلتر</div>
            <div className="metric-value" style={{ fontSize: "22px", color: settings.sharia_filter_enabled ? "var(--success)" : "var(--muted)" }}>
              {settings.sharia_filter_enabled ? "مفعّل" : "معطّل"}
            </div>
          </div>
          <div className="metric">
            <div className="metric-label">وضع الأسهم غير المعروفة</div>
            <div className="metric-value" style={{ fontSize: "22px", color: settings.sharia_unknown_mode === "warn" ? "var(--warning)" : "var(--danger)" }}>
              {settings.sharia_unknown_mode === "warn" ? "مرن" : "صارم"}
            </div>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "16px" }}>
          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>تفعيل السياسة الشرعية</div>
            <select
              value={settings.sharia_filter_enabled ? "on" : "off"}
              onChange={(e) => setSettingsField("sharia_filter_enabled", e.target.value === "on")}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="on">مفعّل</option>
              <option value="off">معطّل</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>وضع السهم غير المعروف</div>
            <select
              value={settings.sharia_unknown_mode}
              onChange={(e) => setSettingsField("sharia_unknown_mode", e.target.value)}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="warn">مرن: يسمح مع تحذير</option>
              <option value="strict">صارم: يمنع حتى يتأكد التصنيف</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>استخدام Shariah Screener المالي</div>
            <select
              value={settings.sharia_use_financial_screener ? "on" : "off"}
              onChange={(e) => setSettingsField("sharia_use_financial_screener", e.target.value === "on")}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            >
              <option value="on">مفعّل</option>
              <option value="off">معطّل</option>
            </select>
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>Debt/Equity الحد الأقصى</div>
            <input
              type="number"
              step="0.01"
              min="0"
              value={settings.sharia_debt_equity_max}
              onChange={(e) => setSettingsField("sharia_debt_equity_max", Number(e.target.value))}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>Interest/Sales الحد الأقصى (%)</div>
            <input
              type="number"
              step="0.1"
              min="0"
              value={Number(settings.sharia_interest_sales_max || 0) * 100}
              onChange={(e) => setSettingsField("sharia_interest_sales_max", Number(e.target.value) / 100)}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>Trade Receivables/Market Cap الحد الأقصى</div>
            <input
              type="number"
              step="0.01"
              min="0"
              value={settings.sharia_receivables_market_cap_max}
              onChange={(e) => setSettingsField("sharia_receivables_market_cap_max", Number(e.target.value))}
              style={{
                padding: "10px 12px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "8px",
                width: "100%",
              }}
            />
          </div>

          <div style={{ gridColumn: "1 / -1" }}>
            <div className="card-subtitle" style={{ marginBottom: "6px" }}>قائمة الأسهم المتوافقة شرعياً (اختياري)</div>
            <div style={{ color: "var(--muted)", fontSize: "13px", marginTop: "4px" }}>
              تُدار قوائم الأسهم الشرعية من صفحة <strong>الأسهم الشرعية 🕌</strong> مباشرةً.
            </div>
          </div>
        </div>

        <div style={{ marginTop: "16px", color: "var(--muted)", fontSize: "13px", lineHeight: 1.7 }}>
          ANGIE تتحقق من تصنيف كل سهم في جدول الأسهم الشرعية. في الوضع المرن، إذا لم يُعثر على السهم في الجدول يُسمح بالشراء مع تسجيل تحذير. وعند تفعيل Shariah Screener يتم التحقق من معايير: Debt/Equity, Interest/Sales, Trade Receivables/Market Cap وفق الحدود المحددة.
        </div>
      </div>

      {saved && (
        <div
          className="card"
          style={{
            backgroundColor: "rgba(124, 242, 185, 0.1)",
            borderLeft: "4px solid var(--success)",
            marginBottom: "24px",
          }}
        >
          ✅ تم حفظ إعدادات المحفظة بنجاح
        </div>
      )}

      {saveError && (
        <div
          className="card"
          style={{
            backgroundColor: "rgba(255, 107, 107, 0.1)",
            borderLeft: "4px solid var(--danger)",
            marginBottom: "24px",
            color: "var(--danger)",
          }}
        >
          ⚠️ {saveError}
        </div>
      )}

      <div id="account" className="card" style={{ marginBottom: "24px" }}>
        <div className="settings-section-head" style={{ marginBottom: "20px" }}>
          <div>
            <div className="settings-panel-label">الوضع المالي</div>
            <div className="card-title" style={{ marginBottom: "4px" }}>📊 ملخص الحساب</div>
            <div className="card-subtitle" style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              {brokerAccount?.account_id ? (
                <>
                  <span className="badge success" style={{ fontSize: "11px" }}>IBKR مباشر</span>
                  <span style={{ color: "var(--muted)" }}>{brokerAccount.account_id}</span>
                  {brokerAccount.currency && <span style={{ color: "var(--muted)" }}>· {brokerAccount.currency}</span>}
                </>
              ) : (
                <span className="badge ghost" style={{ fontSize: "11px" }}>غير متصل</span>
              )}
            </div>
            <div className="settings-section-text" style={{ marginTop: "8px" }}>
              هذه القيم مرجعية لاتخاذ القرار، بينما يبقى التحقق النهائي من الوسيط شرطاً قبل فتح أي شراء جديد.
            </div>
          </div>
          <div style={{ textAlign: "left" }}>
            <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--accent)", lineHeight: 1 }}>
              {brokerAccount?.net_liquidation != null
                ? `${Number(brokerAccount.net_liquidation).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
                : "—"}
            </div>
            <div style={{ fontSize: "12px", color: "var(--muted)", marginTop: "4px" }}>
              {brokerAccount?.currency ?? "USD"} — صافي القيمة
            </div>
          </div>
        </div>

        <div style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
          gap: "0",
          borderTop: "1px solid var(--border)",
          borderRight: "1px solid var(--border)",
          borderRadius: "8px",
          overflow: "hidden",
        }}>
          {[
            { label: "المتاح للتداول",        value: brokerAccount?.available_funds,    color: "var(--success)" },
            { label: "القوة الشرائية",         value: brokerAccount?.buying_power,       color: "var(--accent)" },
            { label: "تسوية النقدية",          value: brokerAccount?.total_cash_value,   color: "var(--accent-2)" },
            { label: "السيولة الزائدة",        value: brokerAccount?.excess_liquidity,   color: "var(--accent-2)" },
            { label: "هامش الصيانة",           value: brokerAccount?.maintenance_margin, color: "var(--warning)" },
            { label: "الربح / الخسارة غير المحقق", value: brokerAccount?.unrealized_pnl, color: brokerAccount?.unrealized_pnl >= 0 ? "var(--success)" : "var(--danger)" },
            { label: "الربح / الخسارة المحققة",    value: brokerAccount?.realized_pnl,   color: brokerAccount?.realized_pnl >= 0 ? "var(--success)" : "var(--danger)" },
            { label: "توزيعات الأرباح",        value: brokerAccount?.dividends,          color: "var(--success)" },
          ].map(({ label, value, color }) => (
            <div key={label} style={{
              padding: "14px 18px",
              borderBottom: "1px solid var(--border)",
              borderLeft: "1px solid var(--border)",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "12px",
            }}>
              <span style={{ color: "var(--muted)", fontSize: "13px" }}>{label}</span>
              <span style={{ fontWeight: "600", fontSize: "15px", color: value != null ? color : "var(--muted)" }}>
                {value != null
                  ? Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
                  : "—"}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div id="risk-controls" className="settings-section-head" style={{ marginBottom: "8px" }}>
        <div>
          <div className="settings-panel-label">قيم المخاطر والتنفيذ</div>
          <div className="card-title" style={{ marginBottom: "6px" }}>🎛️ الضبط الأساسي للمحفظة</div>
          <div className="settings-section-text">هنا تضبط أحجام الأوامر، حدود الخسارة، وعدد المراكز المسموح بها في الوقت نفسه.</div>
        </div>
      </div>

      <div className="card-grid">
        <div className="card">
          <div className="card-subtitle">إعداد الشراء الافتراضي (كمية)</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--success)", marginTop: "12px" }}>
            {settings.base_order_qty}
          </div>
          {editMode && (
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={settings.base_order_qty}
              onChange={(e) => handleChange("base_order_qty", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>

        <div className="card">
          <div className="card-subtitle">حد أقصى لحجم الصفقة (بيع/شراء)</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--success)", marginTop: "12px" }}>
            {settings.max_position_qty}
          </div>
          {editMode && (
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={settings.max_position_qty}
              onChange={(e) => handleChange("max_position_qty", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>

        <div className="card">
          <div className="card-subtitle">إيقاف الخسارة (%)</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--danger)", marginTop: "12px" }}>
            {settings.stop_loss_pct}%
          </div>
          {editMode && (
            <input
              type="number"
              step="0.1"
              min="0"
              value={settings.stop_loss_pct}
              onChange={(e) => handleChange("stop_loss_pct", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>

        <div className="card">
          <div className="card-subtitle">الإيقاف المتحرك (%)</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--accent-2)", marginTop: "12px" }}>
            {settings.trailing_pct}%
          </div>
          {editMode && (
            <input
              type="number"
              step="0.1"
              min="0"
              value={settings.trailing_pct}
              onChange={(e) => handleChange("trailing_pct", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>

        <div className="card">
          <div className="card-subtitle">عدد المراكز المسموح</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--warning)", marginTop: "12px" }}>
            {settings.max_positions}
          </div>
          {editMode && (
            <input
              type="number"
              min="1"
              value={settings.max_positions}
              onChange={(e) => handleChange("max_positions", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>

        <div className="card">
          <div className="card-subtitle">حساسية إشارة الشراء/البيع (%)</div>
          <div style={{ fontSize: "32px", fontWeight: "700", color: "var(--accent)", marginTop: "12px" }}>
            {(Number(settings.jump_threshold) * 100).toFixed(2)}%
          </div>
          {editMode && (
            <input
              type="number"
              step="0.001"
              min="0"
              value={settings.jump_threshold}
              onChange={(e) => handleChange("jump_threshold", e.target.value)}
              style={{
                marginTop: "12px",
                padding: "8px",
                backgroundColor: "rgba(255, 255, 255, 0.05)",
                border: "1px solid var(--border)",
                color: "white",
                borderRadius: "6px",
                width: "100%",
              }}
            />
          )}
        </div>
      </div>

    </div>
  );
};

export default SettingsPage;
