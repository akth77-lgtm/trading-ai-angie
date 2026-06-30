import { useEffect, useState, useCallback } from "react";

const COMPLIANCE_OPTIONS = [
  { value: "compliant", label: "متوافق ☪️" },
  { value: "non_compliant", label: "غير متوافق ❌" },
  { value: "doubtful", label: "مشكوك فيه ⚠️" },
];

const complianceBadgeClass = (status) => {
  if (status === "compliant") return "success";
  if (status === "non_compliant") return "danger";
  return "ghost";
};

const complianceLabel = (status) => {
  const found = COMPLIANCE_OPTIONS.find((o) => o.value === status);
  return found ? found.label : (status || "غير محدد");
};

const EMPTY_FORM = {
  symbol: "",
  company_name: "",
  sector: "",
  compliance_status: "compliant",
  debt_equity: "",
  interest_sales: "",
  receivables_market_cap: "",
  notes: "",
  source: "manual",
};

const ShariaPage = ({ apiBase }) => {
  const [profiles, setProfiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filterStatus, setFilterStatus] = useState("all");

  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const [formBusy, setFormBusy] = useState(false);
  const [formError, setFormError] = useState("");

  const [deleteConfirm, setDeleteConfirm] = useState(null); // symbol string
  const [deleteBusy, setDeleteBusy] = useState(false);

  const [bulkText, setBulkText] = useState("");
  const [bulkStatus, setBulkStatus] = useState("compliant");
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkResult, setBulkResult] = useState(null);

  const [syncBusy, setSyncBusy] = useState(false);
  const [syncResult, setSyncResult] = useState(null);

  const fetchProfiles = useCallback(async () => {
    try {
      setLoading(true);
      const res = await fetch(`${apiBase}/database/sharia-screening?limit=1000`);
      if (res.ok) {
        const data = await res.json();
        setProfiles(Array.isArray(data) ? data : []);
      }
    } catch (e) {
      console.error("Failed to fetch sharia profiles", e);
    } finally {
      setLoading(false);
    }
  }, [apiBase]);

  useEffect(() => {
    fetchProfiles();
  }, [fetchProfiles]);

  const filtered = profiles.filter((p) => {
    const matchSearch =
      !search ||
      p.symbol.toUpperCase().includes(search.toUpperCase()) ||
      (p.company_name || "").toLowerCase().includes(search.toLowerCase()) ||
      (p.sector || "").toLowerCase().includes(search.toLowerCase());
    const matchStatus = filterStatus === "all" || p.compliance_status === filterStatus;
    return matchSearch && matchStatus;
  });

  const handleFormChange = (key, value) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const openAddForm = () => {
    setFormData(EMPTY_FORM);
    setFormError("");
    setShowForm(true);
  };

  const openEditForm = (profile) => {
    setFormData({
      symbol: profile.symbol || "",
      company_name: profile.company_name || "",
      sector: profile.sector || "",
      compliance_status: profile.compliance_status || "compliant",
      debt_equity: profile.debt_equity != null ? String(profile.debt_equity) : "",
      interest_sales: profile.interest_sales != null ? String(profile.interest_sales) : "",
      receivables_market_cap: profile.receivables_market_cap != null ? String(profile.receivables_market_cap) : "",
      notes: profile.notes || "",
      source: profile.source || "manual",
    });
    setFormError("");
    setShowForm(true);
  };

  const handleFormSave = async () => {
    if (!formData.symbol.trim()) {
      setFormError("رمز السهم مطلوب");
      return;
    }
    setFormBusy(true);
    setFormError("");
    try {
      const body = {
        symbol: formData.symbol.trim().toUpperCase(),
        company_name: formData.company_name.trim() || null,
        sector: formData.sector.trim() || null,
        compliance_status: formData.compliance_status,
        debt_equity: formData.debt_equity !== "" ? Number(formData.debt_equity) : null,
        interest_sales: formData.interest_sales !== "" ? Number(formData.interest_sales) : null,
        receivables_market_cap: formData.receivables_market_cap !== "" ? Number(formData.receivables_market_cap) : null,
        notes: formData.notes.trim() || null,
        source: formData.source || "manual",
      };
      const res = await fetch(`${apiBase}/database/sharia-screening/${encodeURIComponent(body.symbol)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error(await res.text());
      setShowForm(false);
      await fetchProfiles();
    } catch (e) {
      setFormError(String(e.message || e));
    } finally {
      setFormBusy(false);
    }
  };

  const handleDelete = async (symbol) => {
    setDeleteBusy(true);
    try {
      const res = await fetch(`${apiBase}/database/sharia-screening/${encodeURIComponent(symbol)}`, {
        method: "DELETE",
      });
      if (!res.ok && res.status !== 204) throw new Error(await res.text());
      setDeleteConfirm(null);
      await fetchProfiles();
    } catch (e) {
      console.error("Delete failed", e);
    } finally {
      setDeleteBusy(false);
    }
  };

  const handleBulkAdd = async () => {
    const symbols = bulkText
      .split(/[\n,]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    if (symbols.length === 0) return;

    setBulkBusy(true);
    setBulkResult(null);
    let added = 0;
    let failed = 0;
    for (const symbol of symbols) {
      try {
        const res = await fetch(`${apiBase}/database/sharia-screening/${encodeURIComponent(symbol)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ symbol, compliance_status: bulkStatus, source: "manual" }),
        });
        if (res.ok) added++;
        else failed++;
      } catch {
        failed++;
      }
    }
    setBulkResult({ added, failed, total: symbols.length });
    setBulkText("");
    setBulkBusy(false);
    await fetchProfiles();
  };

  const handleSyncHalalSignalz = async () => {
    setSyncBusy(true);
    setSyncResult(null);
    try {
      const res = await fetch(`${apiBase}/database/sharia-screening/sync/halalsignalz`, { method: "POST" });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setSyncResult(data);
      await fetchProfiles();
    } catch (e) {
      setSyncResult({ error: String(e.message || e) });
    } finally {
      setSyncBusy(false);
    }
  };

  const statsCompliant = profiles.filter((p) => p.compliance_status === "compliant").length;
  const statsNonCompliant = profiles.filter((p) => p.compliance_status === "non_compliant").length;
  const statsDoubtful = profiles.filter((p) => p.compliance_status === "doubtful").length;

  const inputStyle = {
    padding: "9px 12px",
    backgroundColor: "rgba(255,255,255,0.05)",
    border: "1px solid var(--border)",
    color: "white",
    borderRadius: "8px",
    width: "100%",
    fontSize: "14px",
  };

  return (
    <div className="animate-fadeUp">
      <div className="card-subtitle">🕌 الفلتر الشرعي</div>
      <h1 style={{ fontSize: "36px", fontWeight: "700", marginBottom: "12px" }}>إدارة الأسهم الشرعية</h1>
      <p style={{ color: "var(--muted)", marginBottom: "24px" }}>
        أضف أو احذف أو عدّل تصنيف الأسهم — متوافق / غير متوافق / مشكوك فيه.
      </p>

      {/* Stats */}
      <div className="card-grid" style={{ marginBottom: "24px" }}>
        <div className="metric">
          <div className="metric-label">إجمالي الأسهم</div>
          <div className="metric-value" style={{ fontSize: "28px" }}>{profiles.length}</div>
        </div>
        <div className="metric">
          <div className="metric-label">متوافق ☪️</div>
          <div className="metric-value" style={{ fontSize: "28px", color: "var(--success)" }}>{statsCompliant}</div>
        </div>
        <div className="metric">
          <div className="metric-label">غير متوافق ❌</div>
          <div className="metric-value" style={{ fontSize: "28px", color: "var(--danger)" }}>{statsNonCompliant}</div>
        </div>
        <div className="metric">
          <div className="metric-label">مشكوك فيه ⚠️</div>
          <div className="metric-value" style={{ fontSize: "28px", color: "var(--warning)" }}>{statsDoubtful}</div>
        </div>
      </div>

      {/* Actions bar */}
      <div className="card" style={{ marginBottom: "24px" }}>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "center" }}>
          <button className="btn btn-primary" onClick={openAddForm}>➕ إضافة سهم</button>
          <button
            className="btn btn-secondary"
            onClick={handleSyncHalalSignalz}
            disabled={syncBusy}
          >
            {syncBusy ? "⏳ جارٍ المزامنة..." : "🔄 مزامنة HalalSignalz"}
          </button>
        </div>

        {syncResult && (
          <div style={{ marginTop: "12px", fontSize: "13px", color: syncResult.error ? "var(--danger)" : "var(--success)" }}>
            {syncResult.error
              ? `خطأ في المزامنة: ${syncResult.error}`
              : `✅ تمت مزامنة ${syncResult.synced} رمز من ${syncResult.source_url}`}
          </div>
        )}

        {/* Bulk add */}
        <div style={{ marginTop: "20px", borderTop: "1px solid var(--border)", paddingTop: "16px" }}>
          <div className="card-subtitle" style={{ marginBottom: "8px" }}>إضافة جماعية (رموز مفصولة بفاصلة أو سطر جديد)</div>
          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "flex-start" }}>
            <textarea
              value={bulkText}
              onChange={(e) => setBulkText(e.target.value)}
              placeholder={"AAPL, MSFT\nTSLA\nNVDA"}
              rows={3}
              style={{ ...inputStyle, width: "320px", resize: "vertical", fontFamily: "monospace" }}
            />
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <select
                value={bulkStatus}
                onChange={(e) => setBulkStatus(e.target.value)}
                style={{ ...inputStyle, width: "180px" }}
              >
                {COMPLIANCE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
              <button
                className="btn btn-primary"
                onClick={handleBulkAdd}
                disabled={bulkBusy || !bulkText.trim()}
              >
                {bulkBusy ? "⏳ جارٍ الإضافة..." : "📥 إضافة الجميع"}
              </button>
            </div>
          </div>
          {bulkResult && (
            <div style={{ marginTop: "8px", fontSize: "13px", color: bulkResult.failed === 0 ? "var(--success)" : "var(--warning)" }}>
              تمت إضافة {bulkResult.added} / {bulkResult.total} رمز
              {bulkResult.failed > 0 ? ` (فشل ${bulkResult.failed})` : ""}
            </div>
          )}
        </div>
      </div>

      {/* Filter & Search */}
      <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginBottom: "16px", alignItems: "center" }}>
        <input
          type="text"
          placeholder="بحث برمز، اسم الشركة، أو القطاع..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ ...inputStyle, width: "260px" }}
        />
        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          style={{ ...inputStyle, width: "180px" }}
        >
          <option value="all">كل الحالات</option>
          {COMPLIANCE_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <span style={{ color: "var(--muted)", fontSize: "13px" }}>
          {filtered.length} نتيجة
        </span>
      </div>

      {/* Table */}
      <div className="card" style={{ padding: 0 }}>
        {loading ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>جارٍ التحميل...</div>
        ) : filtered.length === 0 ? (
          <div style={{ padding: "40px", textAlign: "center", color: "var(--muted)" }}>لا توجد نتائج</div>
        ) : (
          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>الرمز</th>
                  <th>الشركة</th>
                  <th>القطاع</th>
                  <th>الحالة</th>
                  <th>D/E</th>
                  <th>Int/Sales</th>
                  <th>Recv/MC</th>
                  <th>المصدر</th>
                  <th>إجراءات</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((p) => (
                  <tr key={p.symbol}>
                    <td style={{ fontWeight: "700", color: "var(--accent)", fontSize: "15px" }}>{p.symbol}</td>
                    <td style={{ color: "var(--muted)", fontSize: "13px" }}>{p.company_name || "—"}</td>
                    <td style={{ color: "var(--muted)", fontSize: "12px" }}>{p.sector || "—"}</td>
                    <td>
                      <span className={`badge ${complianceBadgeClass(p.compliance_status)}`}>
                        {complianceLabel(p.compliance_status)}
                      </span>
                    </td>
                    <td style={{ textAlign: "center" }}>
                      {p.debt_equity != null ? Number(p.debt_equity).toFixed(2) : "—"}
                    </td>
                    <td style={{ textAlign: "center" }}>
                      {p.interest_sales != null ? `${(Number(p.interest_sales) * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td style={{ textAlign: "center" }}>
                      {p.receivables_market_cap != null ? Number(p.receivables_market_cap).toFixed(2) : "—"}
                    </td>
                    <td style={{ color: "var(--muted)", fontSize: "12px" }}>{p.source || "—"}</td>
                    <td>
                      <div style={{ display: "flex", gap: "6px" }}>
                        <button
                          onClick={() => openEditForm(p)}
                          style={{
                            padding: "4px 10px",
                            backgroundColor: "rgba(255,255,255,0.08)",
                            border: "1px solid var(--border)",
                            color: "white",
                            borderRadius: "6px",
                            cursor: "pointer",
                            fontSize: "12px",
                          }}
                        >
                          ✏️
                        </button>
                        <button
                          onClick={() => setDeleteConfirm(p.symbol)}
                          style={{
                            padding: "4px 10px",
                            backgroundColor: "rgba(255,107,107,0.12)",
                            border: "1px solid rgba(255,107,107,0.3)",
                            color: "var(--danger)",
                            borderRadius: "6px",
                            cursor: "pointer",
                            fontSize: "12px",
                          }}
                        >
                          🗑️
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Modal */}
      {showForm && (
        <div
          style={{
            position: "fixed", inset: 0, backgroundColor: "rgba(0,0,0,0.6)",
            display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000,
          }}
          onClick={(e) => { if (e.target === e.currentTarget) setShowForm(false); }}
        >
          <div
            style={{
              backgroundColor: "var(--card-bg, #1a1f2e)", border: "1px solid var(--border)",
              borderRadius: "12px", padding: "28px", width: "100%", maxWidth: "480px",
              maxHeight: "90vh", overflowY: "auto",
            }}
          >
            <h2 style={{ marginBottom: "20px", fontSize: "20px", fontWeight: "700" }}>
              {profiles.find((p) => p.symbol === formData.symbol.trim().toUpperCase()) ? "تعديل سهم" : "إضافة سهم جديد"}
            </h2>

            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div>
                <div className="card-subtitle" style={{ marginBottom: "6px" }}>رمز السهم *</div>
                <input type="text" value={formData.symbol}
                  onChange={(e) => handleFormChange("symbol", e.target.value.toUpperCase())}
                  placeholder="AAPL" style={inputStyle} />
              </div>

              <div>
                <div className="card-subtitle" style={{ marginBottom: "6px" }}>اسم الشركة</div>
                <input type="text" value={formData.company_name}
                  onChange={(e) => handleFormChange("company_name", e.target.value)}
                  placeholder="Apple Inc." style={inputStyle} />
              </div>

              <div>
                <div className="card-subtitle" style={{ marginBottom: "6px" }}>القطاع</div>
                <input type="text" value={formData.sector}
                  onChange={(e) => handleFormChange("sector", e.target.value)}
                  placeholder="Technology" style={inputStyle} />
              </div>

              <div>
                <div className="card-subtitle" style={{ marginBottom: "6px" }}>حالة التوافق</div>
                <select value={formData.compliance_status}
                  onChange={(e) => handleFormChange("compliance_status", e.target.value)}
                  style={inputStyle}>
                  {COMPLIANCE_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "10px" }}>
                <div>
                  <div className="card-subtitle" style={{ marginBottom: "6px" }}>Debt/Equity</div>
                  <input type="number" step="0.01" min="0" value={formData.debt_equity}
                    onChange={(e) => handleFormChange("debt_equity", e.target.value)}
                    placeholder="0.33" style={inputStyle} />
                </div>
                <div>
                  <div className="card-subtitle" style={{ marginBottom: "6px" }}>Int/Sales (0-1)</div>
                  <input type="number" step="0.001" min="0" max="1" value={formData.interest_sales}
                    onChange={(e) => handleFormChange("interest_sales", e.target.value)}
                    placeholder="0.05" style={inputStyle} />
                </div>
                <div>
                  <div className="card-subtitle" style={{ marginBottom: "6px" }}>Recv/MC</div>
                  <input type="number" step="0.01" min="0" value={formData.receivables_market_cap}
                    onChange={(e) => handleFormChange("receivables_market_cap", e.target.value)}
                    placeholder="0.33" style={inputStyle} />
                </div>
              </div>

              <div>
                <div className="card-subtitle" style={{ marginBottom: "6px" }}>ملاحظات</div>
                <input type="text" value={formData.notes}
                  onChange={(e) => handleFormChange("notes", e.target.value)}
                  placeholder="ملاحظة اختيارية" style={inputStyle} />
              </div>

              {formError && (
                <div style={{ color: "var(--danger)", fontSize: "13px" }}>⚠️ {formError}</div>
              )}

              <div style={{ display: "flex", gap: "12px", marginTop: "4px" }}>
                <button
                  onClick={handleFormSave}
                  disabled={formBusy}
                  style={{
                    flex: 1, padding: "11px", backgroundColor: "var(--success)",
                    color: "var(--bg)", border: "none", borderRadius: "8px",
                    fontWeight: "700", cursor: "pointer", fontSize: "14px",
                  }}
                >
                  {formBusy ? "⏳ جارٍ الحفظ..." : "💾 حفظ"}
                </button>
                <button
                  onClick={() => setShowForm(false)}
                  style={{
                    padding: "11px 20px", backgroundColor: "rgba(255,255,255,0.08)",
                    color: "white", border: "1px solid var(--border)", borderRadius: "8px",
                    cursor: "pointer", fontSize: "14px",
                  }}
                >
                  إلغاء
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Delete confirmation modal */}
      {deleteConfirm && (
        <div
          style={{
            position: "fixed", inset: 0, backgroundColor: "rgba(0,0,0,0.65)",
            display: "flex", alignItems: "center", justifyContent: "center", zIndex: 1000,
          }}
        >
          <div style={{
            backgroundColor: "var(--card-bg, #1a1f2e)", border: "1px solid var(--border)",
            borderRadius: "12px", padding: "28px", width: "100%", maxWidth: "360px", textAlign: "center",
          }}>
            <div style={{ fontSize: "40px", marginBottom: "12px" }}>🗑️</div>
            <h3 style={{ marginBottom: "8px" }}>تأكيد الحذف</h3>
            <p style={{ color: "var(--muted)", marginBottom: "20px" }}>
              هل أنت متأكد من حذف <strong>{deleteConfirm}</strong> من قاعدة البيانات؟
            </p>
            <div style={{ display: "flex", gap: "12px", justifyContent: "center" }}>
              <button
                onClick={() => handleDelete(deleteConfirm)}
                disabled={deleteBusy}
                style={{
                  padding: "10px 24px", backgroundColor: "var(--danger)",
                  color: "white", border: "none", borderRadius: "8px",
                  fontWeight: "700", cursor: "pointer",
                }}
              >
                {deleteBusy ? "⏳ جارٍ الحذف..." : "حذف"}
              </button>
              <button
                onClick={() => setDeleteConfirm(null)}
                style={{
                  padding: "10px 24px", backgroundColor: "rgba(255,255,255,0.08)",
                  color: "white", border: "1px solid var(--border)", borderRadius: "8px",
                  cursor: "pointer",
                }}
              >
                إلغاء
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ShariaPage;
