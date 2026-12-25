import React, { useEffect, useMemo, useState } from "react";

const API = "/api";

async function request(path, options = {}) {
  const response = await fetch(API + path, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    throw new Error(
      typeof data === "string" ? data : JSON.stringify(data, null, 2)
    );
  }
  return data;
}

function money(value) {
  if (value === null || value === undefined || value === "") return "—";
  const number = Number(value);
  return Number.isFinite(number)
    ? new Intl.NumberFormat("fr-FR", {
        style: "currency",
        currency: "EUR"
      }).format(number)
    : String(value);
}

function displayDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value)
    : date.toLocaleDateString("fr-FR");
}

function rowsFrom(data) {
  if (Array.isArray(data)) return data;
  if (!data || typeof data !== "object") return [];
  for (const key of ["items", "results", "transports", "customers", "groups", "data"]) {
    if (Array.isArray(data[key])) return data[key];
  }
  return [data];
}

function DataTable({ data, empty = "No records found.", onSelect }) {
  const rows = rowsFrom(data);
  const columns = useMemo(() => {
    const keys = new Set();
    rows.slice(0, 30).forEach(row => {
      if (row && typeof row === "object") {
        Object.keys(row).forEach(key => {
          if (!["stages", "validation_errors"].includes(key)) keys.add(key);
        });
      }
    });
    return [...keys].slice(0, 9);
  }, [data]);

  if (!rows.length) return <div className="empty">{empty}</div>;

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map(col => <th key={col}>{col.replaceAll("_", " ")}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.id ?? index} onClick={() => onSelect?.(row)}>
              {columns.map(col => {
                let value = row?.[col];
                if (value && typeof value === "object") value = JSON.stringify(value);
                if (col.includes("date")) value = displayDate(value);
                if (col === "amount_ht") value = money(value);
                if (typeof value === "boolean") value = value ? "Yes" : "No";
                return <td key={col}>{String(value ?? "—").slice(0, 160)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Notice({ notice }) {
  if (!notice) return null;
  return <div className={`notice ${notice.type || "info"}`}>{notice.text}</div>;
}

function App() {
  const [page, setPage] = useState("Dashboard");
  const [health, setHealth] = useState("Checking");
  const [notice, setNotice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [financial, setFinancial] = useState(null);
  const [transports, setTransports] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [groups, setGroups] = useState([]);
  const [reviews, setReviews] = useState([]);
  const [selected, setSelected] = useState(null);
  const [importFile, setImportFile] = useState(null);
  const [importResult, setImportResult] = useState(null);
  const [importId, setImportId] = useState("");
  const [year, setYear] = useState(new Date().getFullYear());
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [vat, setVat] = useState(20);
  const [reportResult, setReportResult] = useState(null);
  const [apiSpec, setApiSpec] = useState(null);
  const [apiPath, setApiPath] = useState("/health");
  const [apiMethod, setApiMethod] = useState("GET");
  const [apiBody, setApiBody] = useState("{}");
  const [apiResult, setApiResult] = useState(null);
  const [editJson, setEditJson] = useState("{}");
  const [selectedTransport, setSelectedTransport] = useState(null);

  const notify = (text, type = "info") => setNotice({ text, type });

  async function loadHealth() {
    try {
      await request("/health");
      setHealth("Online");
    } catch {
      setHealth("Offline");
    }
  }

  async function loadFinancial() {
    try {
      const result = await request(
        `/financial/monthly?year=${year}&month=${month}&vat_rate=${vat}`
      );
      setFinancial(result);
    } catch (error) {
      setFinancial(null);
      notify("Financial report: " + error.message, "error");
    }
  }

  async function loadTransports() {
    try {
      const data = await request("/transports/");
      setTransports(data);
    } catch (error) {
      notify("Could not load transports: " + error.message, "error");
    }
  }

  async function loadCustomers() {
    try {
      setCustomers(await request("/customers/"));
    } catch (error) {
      notify("Could not load customers: " + error.message, "error");
    }
  }

  async function loadGroups() {
    try {
      setGroups(await request("/groups/"));
    } catch (error) {
      notify("Could not load groups: " + error.message, "error");
    }
  }

  async function loadReviews() {
    try {
      setReviews(await request("/validation/review"));
    } catch (error) {
      notify("Could not load validation queue: " + error.message, "error");
    }
  }

  async function loadSpec() {
    try {
      setApiSpec(await request("/openapi.json"));
    } catch {
      setApiSpec(null);
    }
  }

  async function refreshAll() {
    setLoading(true);
    await Promise.all([
      loadHealth(),
      loadFinancial(),
      loadTransports(),
      loadCustomers(),
      loadGroups(),
      loadReviews(),
      loadSpec()
    ]);
    setLoading(false);
  }

  useEffect(() => {
    refreshAll();
  }, []);

  useEffect(() => {
    loadFinancial();
  }, [year, month, vat]);

  async function uploadImport(event) {
    event.preventDefault();
    if (!importFile) return notify("Choose a file first.", "error");

    setLoading(true);
    setImportResult(null);
    try {
      const form = new FormData();
      const schema = apiSpec?.paths?.["/imports/upload"]?.post?.requestBody;
      const ref = schema?.content?.["multipart/form-data"]?.schema?.$ref;
      const schemaName = ref?.split("/").pop();
      const fields = schemaName ? apiSpec?.components?.schemas?.[schemaName]?.properties : null;
      const fileField = fields ? Object.keys(fields)[0] : "file";
      form.append(fileField || "file", importFile);

      const result = await request("/imports/upload", {
        method: "POST",
        body: form
      });
      setImportResult(result);
      const id = result?.import_id ?? result?.id;
      if (id !== undefined) setImportId(String(id));
      notify("File uploaded. Review the import result before saving.", "success");
    } catch (error) {
      notify("Import upload failed: " + error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function saveImport() {
    if (!importId) return notify("No import ID is available.", "error");
    setLoading(true);
    try {
      const result = await request(`/imports/${encodeURIComponent(importId)}/save`, {
        method: "POST"
      });
      setImportResult(result);
      notify("Import save request completed. Check the returned result and review queue.", "success");
      await Promise.all([loadTransports(), loadReviews()]);
    } catch (error) {
      notify("Could not save import: " + error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function transportAction(id, action) {
    if (!id) return notify("Transport ID is missing.", "error");
    setLoading(true);
    try {
      const result = await request(`/validation/transports/${id}/${action}`, {
        method: "POST"
      });
      notify(`Transport ${action} request completed.`, "success");
      setSelected(result);
      await Promise.all([loadReviews(), loadTransports()]);
    } catch (error) {
      notify("Action failed: " + error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function loadTransportDetail(row) {
    if (!row?.id) return;
    try {
      const detail = await request(`/validation/transports/${row.id}`);
      setSelectedTransport(detail);
      setEditJson(JSON.stringify({
        transport_date: detail.transport_date ?? null,
        amount_ht: detail.amount_ht ?? null,
        customer_id: detail.customer_id ?? null,
        category: detail.category ?? null
      }, null, 2));
    } catch (error) {
      notify("Could not load transport: " + error.message, "error");
    }
  }

  async function saveTransportChanges(event) {
    event.preventDefault();
    if (!selectedTransport?.id) return;
    try {
      const body = JSON.parse(editJson);
      const result = await request(`/validation/transports/${selectedTransport.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      setSelectedTransport(result);
      notify("Transport corrections saved. It must be reviewed again.", "success");
      await Promise.all([loadReviews(), loadTransports()]);
    } catch (error) {
      notify("Could not save changes: " + error.message, "error");
    }
  }

  async function generateReport(event) {
    event.preventDefault();
    setLoading(true);
    setReportResult(null);
    try {
      const result = await request(
        `/reports/monthly/generate?year=${year}&month=${month}&vat_rate=${vat}`,
        { method: "POST" }
      );
      setReportResult(result);
      notify("Report generation request completed.", "success");
    } catch (error) {
      notify("Report generation failed: " + error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  function downloadLink(filename) {
    if (!filename) return null;
    return `${API}/reports/download/${encodeURIComponent(filename)}`;
  }

  async function runApiTool(event) {
    event.preventDefault();
    setLoading(true);
    try {
      const options = { method: apiMethod };
      if (!["GET", "DELETE"].includes(apiMethod)) {
        options.headers = { "Content-Type": "application/json" };
        options.body = apiBody;
      }
      const result = await request(apiPath, options);
      setApiResult(result);
      notify("API request completed.", "success");
    } catch (error) {
      setApiResult(error.message);
      notify("API request failed: " + error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function saveJsonResource(event, path, method) {
    event.preventDefault();
    try {
      const body = JSON.parse(editJson);
      const result = await request(path, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      setSelected(result);
      notify("Request completed.", "success");
      await Promise.all([loadCustomers(), loadGroups()]);
    } catch (error) {
      notify("Request failed: " + error.message, "error");
    }
  }

  const nav = [
    ["Dashboard", "▦"],
    ["Imports", "⇧"],
    ["Transports", "⇄"],
    ["Customers", "♙"],
    ["Groups", "▤"],
    ["Validation", "✓"],
    ["Reports", "▧"],
    ["API tools", "⌘"]
  ];

  const stats = [
    { label: "Transports", value: rowsFrom(transports).length, hint: "Loaded records" },
    { label: "Customers", value: rowsFrom(customers).length, hint: "Customer records" },
    { label: "Groups", value: rowsFrom(groups).length, hint: "Customer groups" },
    { label: "To review", value: rowsFrom(reviews).length, hint: "Pending validation" }
  ];

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">L</div>
          <div><strong>LOGISTIK_AI</strong><small>TRANSPORT MANAGEMENT</small></div>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {nav.map(([name, icon]) => (
            <button key={name} className={page === name ? "nav-item active" : "nav-item"}
              onClick={() => { setPage(name); setNotice(null); }}>
              <span className="nav-icon">{icon}</span>{name}
              {name === "Validation" && rowsFrom(reviews).length > 0 &&
                <span className="nav-count">{rowsFrom(reviews).length}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="connection"><span className={health === "Online" ? "dot online" : "dot"} /> API {health}</div>
          <small>LOGISTIK_AI · Version 1.0</small>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <div className="eyebrow">LOGISTIK_AI / WORKSPACE</div>
            <h1>{page}</h1>
          </div>
          <div className="top-actions">
            <span className="date-label">{new Date().toLocaleDateString("fr-FR", { dateStyle: "long" })}</span>
            <button className="button secondary" onClick={refreshAll} disabled={loading}>
              {loading ? "Loading…" : "↻ Refresh"}
            </button>
          </div>
        </header>

        <div className="content">
          <Notice notice={notice} />

          {page === "Dashboard" && <>
            <section className="welcome">
              <div>
                <span className="eyebrow light">OPERATIONS OVERVIEW</span>
                <h2>Welcome to your logistics workspace.</h2>
                <p>Monitor imports, transport activity, validation and monthly financial performance.</p>
              </div>
              <div className="welcome-symbol">L<span>AI</span></div>
            </section>

            <div className="stats-grid">
              {stats.map((stat, i) => (
                <div className="stat-card" key={stat.label}>
                  <div className="stat-top"><span>{stat.label}</span><span className="stat-icon">{["⇄","♙","▤","✓"][i]}</span></div>
                  <strong>{stat.value}</strong>
                  <small>{stat.hint}</small>
                </div>
              ))}
            </div>

            <section className="panel">
              <div className="panel-heading">
                <div><span className="eyebrow">FINANCIAL OVERVIEW</span><h2>Monthly performance</h2></div>
                <div className="period-controls">
                  <input aria-label="Year" type="number" value={year} onChange={e => setYear(e.target.value)} />
                  <select aria-label="Month" value={month} onChange={e => setMonth(e.target.value)}>
                    {Array.from({ length: 12 }, (_, i) => <option value={i + 1} key={i}>{new Date(2020, i).toLocaleString("en", { month: "long" })}</option>)}
                  </select>
                </div>
              </div>
              <div className="financial-grid">
                <div><small>Total HT</small><strong>{money(financial?.total_ht ?? financial?.summary?.total_ht)}</strong></div>
                <div><small>VAT</small><strong>{money(financial?.total_vat ?? financial?.vat_total ?? financial?.summary?.total_vat)}</strong></div>
                <div><small>Total TTC</small><strong>{money(financial?.total_ttc ?? financial?.summary?.total_ttc)}</strong></div>
                <div><small>Included transports</small><strong>{financial?.included_count ?? financial?.total_transports ?? "—"}</strong></div>
              </div>
              {financial && <details className="details">
                <summary>View full financial response</summary>
                <pre>{JSON.stringify(financial, null, 2)}</pre>
              </details>}
              {!financial && <div className="empty">No financial data available for this period yet.</div>}
            </section>

            <div className="two-col">
              <section className="panel">
                <div className="panel-heading"><div><span className="eyebrow">LATEST ACTIVITY</span><h2>Transports</h2></div>
                  <button className="text-button" onClick={() => setPage("Transports")}>View all →</button></div>
                <DataTable data={rowsFrom(transports).slice(0, 5)} />
              </section>
              <section className="panel">
                <div className="panel-heading"><div><span className="eyebrow">ACTION REQUIRED</span><h2>Validation queue</h2></div>
                  <button className="text-button" onClick={() => setPage("Validation")}>Review →</button></div>
                <DataTable data={rowsFrom(reviews).slice(0, 5)} />
              </section>
            </div>
          </>}

          {page === "Imports" && <section className="panel">
            <span className="eyebrow">DASHDOC DATA</span><h2>Import transport exports</h2>
            <p className="muted">Upload a PDF, Excel or CSV export. Check the import response before saving records into the database.</p>
            <form onSubmit={uploadImport} className="upload-box">
              <div className="upload-icon">⇧</div>
              <label className="field-label">Select your Dashdoc export</label>
              <input type="file" accept=".pdf,.xlsx,.xls,.csv" onChange={e => setImportFile(e.target.files?.[0] || null)} />
              {importFile && <p className="muted">Selected: {importFile.name}</p>}
              <button className="button primary" disabled={loading || !importFile}>Upload file</button>
            </form>
            {importResult && <>
              <div className="panel-heading result-heading"><h3>Import response</h3></div>
              <pre>{JSON.stringify(importResult, null, 2)}</pre>
              <div className="inline-form">
                <label>Import ID <input value={importId} onChange={e => setImportId(e.target.value)} /></label>
                <button className="button primary" onClick={saveImport} disabled={loading || !importId}>Save import to database</button>
              </div>
            </>}
            <div className="callout">Imported records may require classification, customer matching and manual validation before they can be included in financial reports.</div>
          </section>}

          {page === "Transports" && <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">TRANSPORT REGISTER</span><h2>All transports</h2></div>
              <button className="button secondary" onClick={loadTransports}>Reload</button></div>
            <DataTable data={transports} empty="No transports have been imported." onSelect={row => loadTransportDetail(row)} />
            {selectedTransport && <div className="editor">
              <h3>Transport #{selectedTransport.id}</h3>
              <pre>{JSON.stringify(selectedTransport, null, 2)}</pre>
              <button className="button secondary" onClick={() => setPage("Validation")}>Open validation</button>
            </div>}
          </section>}

          {page === "Customers" && <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">CUSTOMER DIRECTORY</span><h2>Customers</h2></div>
              <button className="button secondary" onClick={loadCustomers}>Reload</button></div>
            <DataTable data={customers} empty="No customers found." />
            <details className="editor">
              <summary>Create or update a customer using the API</summary>
              <p className="muted">Use the request body schema in the API documentation. The fields must match the backend model.</p>
              <textarea rows="7" value={editJson} onChange={e => setEditJson(e.target.value)} />
              <div className="inline-form">
                <button className="button primary" onClick={e => saveJsonResource(e, "/customers/", "POST")}>Create customer</button>
                <span className="muted">For updates, use API tools and the customer ID.</span>
              </div>
            </details>
          </section>}

          {page === "Groups" && <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">CUSTOMER ORGANISATION</span><h2>Customer groups</h2></div>
              <button className="button secondary" onClick={loadGroups}>Reload</button></div>
            <DataTable data={groups} empty="No customer groups found." />
            <details className="editor">
              <summary>Create a customer group</summary>
              <p className="muted">Enter a JSON request body that matches the backend schema.</p>
              <textarea rows="5" value={editJson} onChange={e => setEditJson(e.target.value)} />
              <button className="button primary" onClick={e => saveJsonResource(e, "/groups/", "POST")}>Create group</button>
            </details>
          </section>}

          {page === "Validation" && <section className="panel">
            <div className="panel-heading"><div><span className="eyebrow">HUMAN REVIEW</span><h2>Transports requiring review</h2></div>
              <button className="button secondary" onClick={loadReviews}>Reload queue</button></div>
            <DataTable data={reviews} empty="No transports are currently awaiting review." onSelect={row => loadTransportDetail(row)} />
            {selectedTransport && <div className="editor">
              <h3>Review transport #{selectedTransport.id}</h3>
              <pre>{JSON.stringify(selectedTransport, null, 2)}</pre>
              <form onSubmit={saveTransportChanges}>
                <label className="field-label">Editable fields (JSON)</label>
                <textarea rows="8" value={editJson} onChange={e => setEditJson(e.target.value)} />
                <div className="action-row">
                  <button className="button primary" type="submit">Save corrections</button>
                  <button className="button success" type="button" onClick={() => transportAction(selectedTransport.id, "approve")}>Approve</button>
                  <button className="button secondary" type="button" onClick={() => transportAction(selectedTransport.id, "reopen")}>Reopen</button>
                </div>
              </form>
            </div>}
            <div className="callout">Approval is a business decision. Check the requested delivery date, customer, category and Dashdoc invoiced price (HT) before approving.</div>
          </section>}

          {page === "Reports" && <section className="panel">
            <span className="eyebrow">MONTHLY REPORTING</span><h2>Generate monthly statements</h2>
            <p className="muted">Generate the current backend PDF and Excel reports for the selected period.</p>
            <form onSubmit={generateReport} className="report-form">
              <label>Year<input type="number" value={year} onChange={e => setYear(e.target.value)} /></label>
              <label>Month<select value={month} onChange={e => setMonth(e.target.value)}>
                {Array.from({ length: 12 }, (_, i) => <option value={i + 1} key={i}>{new Date(2020, i).toLocaleString("en", { month: "long" })}</option>)}
              </select></label>
              <label>VAT rate (%)<input type="number" step="0.01" value={vat} onChange={e => setVat(e.target.value)} /></label>
              <button className="button primary" disabled={loading}>Generate PDF + Excel</button>
            </form>
            {reportResult && <div className="editor">
              <h3>Generation response</h3>
              <pre>{JSON.stringify(reportResult, null, 2)}</pre>
              {Object.entries(reportResult).filter(([key, value]) =>
                typeof value === "string" && (key.toLowerCase().includes("pdf") || key.toLowerCase().includes("xlsx") || key.toLowerCase().includes("excel") || key.toLowerCase().includes("filename"))
              ).map(([key, value]) => <p key={key}><a href={downloadLink(value)} target="_blank" rel="noreferrer">Download {key}: {value}</a></p>)}
            </div>}
            <div className="callout">Only approved and complete transports should be included by the backend financial calculation. This first frontend uses the existing report layout; the final reference-matched report design remains a separate refinement.</div>
          </section>}

          {page === "API tools" && <section className="panel">
            <span className="eyebrow">ADVANCED</span><h2>Backend API tools</h2>
            <p className="muted">Explore the endpoints exposed by the current FastAPI application. Path parameters must be filled in manually where required.</p>
            <div className="api-summary">
              <strong>{apiSpec ? Object.keys(apiSpec.paths || {}).length : "—"}</strong>
              <span>API paths discovered from OpenAPI</span>
            </div>
            <form onSubmit={runApiTool} className="api-form">
              <label>HTTP method<select value={apiMethod} onChange={e => setApiMethod(e.target.value)}>
                {["GET", "POST", "PUT", "PATCH", "DELETE"].map(m => <option key={m}>{m}</option>)}
              </select></label>
              <label>Endpoint path<input value={apiPath} onChange={e => setApiPath(e.target.value)} placeholder="/customers/" /></label>
              <label>JSON body<textarea rows="6" value={apiBody} onChange={e => setApiBody(e.target.value)} /></label>
              <button className="button primary" disabled={loading}>Run API request</button>
            </form>
            {apiSpec && <details className="details">
              <summary>Available endpoints</summary>
              <div className="endpoint-list">
                {Object.entries(apiSpec.paths || {}).map(([path, methods]) =>
                  Object.keys(methods).map(method => (
                    <button key={method + path} onClick={() => {
                      setApiPath(path);
                      setApiMethod(method.toUpperCase());
                      setApiResult(null);
                    }}>
                      <b>{method.toUpperCase()}</b> {path}
                    </button>
                  ))
                )}
              </div>
            </details>}
            {apiResult !== null && <pre>{JSON.stringify(apiResult, null, 2)}</pre>}
          </section>}
        </div>
      </main>
    </div>
  );
}

export default App;
