import { useEffect, useState } from "react";

const API_BASE = "/api/v1";

function SeverityBadge({ severity }) {
  const s = (severity || "INFO").toUpperCase();
  const cls =
    s === "ERROR" || s === "CRITICAL"
      ? "badge-error"
      : s === "WARN"
      ? "badge-warn"
      : "badge-info";
  return <span className={`badge ${cls}`}>{s}</span>;
}

export default function App() {
  const [tab, setTab] = useState("upload");
  const [incidents, setIncidents] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [highlightedEventId, setHighlightedEventId] = useState(null);
  const [workspace, setWorkspace] = useState(null);

  // Upload state
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState("");

  // Timeline filters
  const [sevFilter, setSevFilter] = useState("");
  const [svcFilter, setSvcFilter] = useState("");

  // Feedback state
  const [fbMsg, setFbMsg] = useState("");

  async function loadIncidents() {
    const res = await fetch(`${API_BASE}/incidents?workspace_id=1`);
    if (res.ok) setIncidents(await res.json());
  }

  async function loadWorkspace() {
    const res = await fetch(`${API_BASE}/workspaces/1`);
    if (res.ok) setWorkspace(await res.json());
  }

  async function openIncident(incId) {
    const [detRes, tlRes] = await Promise.all([
      fetch(`${API_BASE}/incidents/${incId}`),
      fetch(`${API_BASE}/incidents/${incId}/timeline`),
    ]);
    if (detRes.ok) setSelectedIncident(await detRes.json());
    if (tlRes.ok) setTimeline(await tlRes.json());
    setHighlightedEventId(null);
    setFbMsg("");
    setTab("details");
  }

  useEffect(() => {
    loadIncidents();
    loadWorkspace();
  }, []);

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setUploadError("");
    setUploadResult(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("workspace_id", "1");
      const res = await fetch(`${API_BASE}/uploads`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      setUploadResult(data);
      await loadIncidents();
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function submitFeedback(candidateId, confirmed) {
    if (!selectedIncident) return;
    const res = await fetch(`${API_BASE}/incidents/${selectedIncident.id}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        candidate_id: candidateId,
        rating: confirmed ? 5 : 2,
        confirmed_cause: confirmed,
        comment: confirmed ? "Confirmed via TraceWise UI" : "Marked inaccurate via UI",
      }),
    });
    if (res.ok) {
      setFbMsg(confirmed ? "Confirmed root cause recorded." : "Feedback recorded.");
    }
  }

  const filteredTimeline = timeline.filter((ev) => {
    if (sevFilter && ev.severity !== sevFilter) return false;
    if (svcFilter && ev.service_name !== svcFilter) return false;
    return true;
  });

  const timelineServices = [...new Set(timeline.map((e) => e.service_name))];
  const highlightedEvent = timeline.find((e) => e.id === highlightedEventId);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          Trace<span>Wise</span>
        </div>
        <button className={`nav-btn ${tab === "upload" ? "active" : ""}`} onClick={() => setTab("upload")}>
          Upload Logs
        </button>
        <button className={`nav-btn ${tab === "incidents" ? "active" : ""}`} onClick={() => setTab("incidents")}>
          Incidents ({incidents.length})
        </button>
        <button
          className={`nav-btn ${tab === "details" ? "active" : ""}`}
          disabled={!selectedIncident}
          onClick={() => setTab("details")}
        >
          Incident Details
        </button>
        <button
          className={`nav-btn ${tab === "timeline" ? "active" : ""}`}
          disabled={!selectedIncident}
          onClick={() => setTab("timeline")}
        >
          Timeline
        </button>
        <button className={`nav-btn ${tab === "graph" ? "active" : ""}`} onClick={() => setTab("graph")}>
          Service Graph
        </button>
        <button className={`nav-btn ${tab === "settings" ? "active" : ""}`} onClick={() => setTab("settings")}>
          Settings
        </button>
      </aside>

      <main className="main">
        {tab === "upload" && (
          <div className="card">
            <h2>Upload Application Logs (V1)</h2>
            <p style={{ color: "var(--muted)" }}>
              Supported formats: <code>.log</code>, <code>.txt</code>, <code>.json</code>, <code>.out</code> (max 5 MB). Secrets &amp; emails are redacted before storage.
            </p>
            <form onSubmit={handleUpload} className="row" style={{ marginTop: 16 }}>
              <input
                type="file"
                accept=".log,.txt,.json,.out"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
              />
              <button className="btn" type="submit" disabled={!file || uploading}>
                {uploading ? "Analyzing..." : "Upload & Analyze"}
              </button>
            </form>
            {uploadError && <p style={{ color: "var(--error)", marginTop: 12 }}>{uploadError}</p>}
            {uploadResult && (
              <div className="evidence-box" style={{ marginTop: 16 }}>
                <strong>Upload #{uploadResult.id} completed</strong>
                <div className="row" style={{ marginTop: 8 }}>
                  <span>Total lines: {uploadResult.total_lines}</span>
                  <span>Parsed: {uploadResult.parsed_count}</span>
                  <span>Malformed: {uploadResult.malformed_count}</span>
                  <span>Redacted: {uploadResult.redacted_count}</span>
                  <span className="badge badge-ok">Incidents created: {uploadResult.incidents_created}</span>
                </div>
                {uploadResult.incidents_created > 0 && (
                  <button
                    className="btn btn-secondary"
                    style={{ marginTop: 10 }}
                    onClick={() => setTab("incidents")}
                  >
                    View Incidents
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {tab === "incidents" && (
          <div className="card">
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
              <h2 style={{ margin: 0 }}>Incidents</h2>
              <button className="btn btn-secondary" onClick={loadIncidents}>
                Refresh
              </button>
            </div>
            {incidents.length === 0 ? (
              <p style={{ color: "var(--muted)" }}>No incidents yet. Upload a log file or stream events via SDK.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Severity</th>
                    <th>Title</th>
                    <th>Primary Service</th>
                    <th>Events</th>
                    <th>Anomaly</th>
                  </tr>
                </thead>
                <tbody>
                  {incidents.map((inc) => (
                    <tr key={inc.id} className="clickable" onClick={() => openIncident(inc.id)}>
                      <td>#{inc.id}</td>
                      <td>
                        <SeverityBadge severity={inc.severity} />
                      </td>
                      <td>{inc.title}</td>
                      <td className="mono">{inc.primary_service}</td>
                      <td>{inc.event_count}</td>
                      <td>{inc.has_anomaly ? <span className="badge badge-warn">Spike</span> : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}

        {tab === "details" && selectedIncident && (
          <>
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <h2 style={{ margin: 0 }}>
                  Incident #{selectedIncident.id}: {selectedIncident.title}
                </h2>
                <SeverityBadge severity={selectedIncident.severity} />
              </div>
              {selectedIncident.report && (
                <p style={{ marginTop: 12, lineHeight: 1.5 }}>{selectedIncident.report.summary}</p>
              )}
              {selectedIncident.limitations?.length > 0 && (
                <div className="warn-box" style={{ marginTop: 10 }}>
                  <strong>Uncertainty &amp; Limitations:</strong>{" "}
                  {selectedIncident.limitations.join(" | ")}
                </div>
              )}
            </div>

            <div className="card">
              <h3>Ranked Root-Cause Candidates</h3>
              <p style={{ color: "var(--muted)", fontSize: 13 }}>
                Scores are transparent ranking indicators combining trace linkage, temporal order, dependency direction, anomaly strength, and recurrence. Click a candidate to inspect its raw log line.
              </p>
              {selectedIncident.candidates.map((cand) => (
                <div key={cand.id} className="evidence-box" style={{ marginBottom: 12 }}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <div>
                      <strong>
                        Rank #{cand.rank}: {cand.service}
                      </strong>{" "}
                      — {cand.candidate_cause}
                    </div>
                    <span className="badge badge-info">Score: {cand.score.toFixed(2)}</span>
                  </div>
                  <ul style={{ margin: "8px 0", paddingLeft: 20, fontSize: 13 }}>
                    {cand.evidence.map((ev, i) => (
                      <li key={i}>{ev}</li>
                    ))}
                  </ul>
                  <div className="row">
                    <button
                      className="btn btn-secondary"
                      onClick={() => setHighlightedEventId(cand.event_id)}
                    >
                      Inspect Event #{cand.event_id}
                    </button>
                    <button
                      className="btn btn-secondary"
                      onClick={() => submitFeedback(cand.id, true)}
                    >
                      Confirm Root Cause
                    </button>
                  </div>
                </div>
              ))}
              {fbMsg && <p style={{ color: "var(--ok)" }}>{fbMsg}</p>}
            </div>

            {highlightedEvent && (
              <div className="card">
                <h3>Supporting Log Evidence (Event #{highlightedEvent.id})</h3>
                <div className="mono" style={{ background: "#080c18", padding: 12, borderRadius: 8 }}>
                  <div>
                    <strong>Line {highlightedEvent.line_number}</strong> | {highlightedEvent.service_name} |{" "}
                    {highlightedEvent.timestamp || "no-timestamp"}
                  </div>
                  <div style={{ marginTop: 6, color: "#fff" }}>{highlightedEvent.raw_line}</div>
                </div>
              </div>
            )}

            {selectedIncident.report?.recommendations?.length > 0 && (
              <div className="card">
                <h3>Recommended Next Checks</h3>
                <ul>
                  {selectedIncident.report.recommendations.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}

        {tab === "timeline" && selectedIncident && (
          <div className="card">
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
              <h2 style={{ margin: 0 }}>Incident #{selectedIncident.id} Timeline</h2>
              <div className="row">
                <select value={sevFilter} onChange={(e) => setSevFilter(e.target.value)}>
                  <option value="">All Severities</option>
                  <option value="INFO">INFO</option>
                  <option value="WARN">WARN</option>
                  <option value="ERROR">ERROR</option>
                </select>
                <select value={svcFilter} onChange={(e) => setSvcFilter(e.target.value)}>
                  <option value="">All Services</option>
                  {timelineServices.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Line</th>
                  <th>Timestamp (UTC)</th>
                  <th>Severity</th>
                  <th>Service</th>
                  <th>Trace ID</th>
                  <th>Message</th>
                </tr>
              </thead>
              <tbody>
                {filteredTimeline.map((ev) => (
                  <tr
                    key={ev.id}
                    style={
                      ev.relationship_type === "root_cause_candidate"
                        ? { background: "rgba(255, 93, 108, 0.1)" }
                        : undefined
                    }
                  >
                    <td>{ev.line_number}</td>
                    <td className="mono">{ev.timestamp ? ev.timestamp.replace("T", " ").slice(0, 19) : "—"}</td>
                    <td>
                      <SeverityBadge severity={ev.severity} />
                    </td>
                    <td className="mono">{ev.service_name}</td>
                    <td className="mono">{ev.trace_id || "—"}</td>
                    <td className="mono">{ev.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === "graph" && (
          <div className="card">
            <h2>Service Dependency Graph</h2>
            <p style={{ color: "var(--muted)", fontSize: 13 }}>
              Arrows point from caller to upstream dependency. Highlighted nodes belong to the currently selected incident.
            </p>
            <svg width="100%" height="260" viewBox="0 0 760 240" style={{ background: "#080c18", borderRadius: 10 }}>
              {(workspace?.services || []).map((svc, idx) => {
                const x = 110 + idx * 180;
                const y = 120;
                const isPrimary = selectedIncident?.primary_service === svc.service_name;
                return (
                  <g key={svc.service_name}>
                    <rect
                      x={x - 70}
                      y={y - 24}
                      width="140"
                      height="48"
                      rx="10"
                      fill={isPrimary ? "rgba(255, 93, 108, 0.25)" : "#1a2340"}
                      stroke={isPrimary ? "#ff5d6c" : "#4f8cff"}
                      strokeWidth="2"
                    />
                    <text x={x} y={y + 5} textAnchor="middle" fill="#fff" fontSize="13" fontWeight="600">
                      {svc.service_name}
                    </text>
                  </g>
                );
              })}
            </svg>
            <div style={{ marginTop: 12 }}>
              {(workspace?.services || []).map((s) => (
                <div key={s.service_name} className="mono" style={{ marginBottom: 4 }}>
                  {s.service_name} &rarr; [{(s.depends_on || []).join(", ") || "none"}]
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "settings" && (
          <div className="card">
            <h2>Workspace Settings</h2>
            <p style={{ color: "var(--muted)" }}>
              Workspace: <strong>{workspace?.name || "Default Workspace"}</strong>
            </p>
            <h4>Configured Service Dependencies</h4>
            {(workspace?.services || []).map((s) => (
              <div key={s.service_name} className="evidence-box">
                <strong className="mono">{s.service_name}</strong> depends on{" "}
                <span className="mono">{(s.depends_on || []).join(", ") || "none"}</span>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
