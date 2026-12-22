import { useEffect, useRef, useState } from "react";

const API_BASE = "/api/v1";

function Icon({ name }) {
  const props = {
    width: 16,
    height: 16,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round",
    strokeLinejoin: "round",
  };
  switch (name) {
    case "overview":
      return (
        <svg {...props}>
          <rect x="3" y="3" width="7" height="9" rx="1" />
          <rect x="14" y="3" width="7" height="5" rx="1" />
          <rect x="14" y="12" width="7" height="9" rx="1" />
          <rect x="3" y="16" width="7" height="5" rx="1" />
        </svg>
      );
    case "incidents":
      return (
        <svg {...props}>
          <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          <line x1="12" y1="9" x2="12" y2="13" />
          <line x1="12" y1="17" x2="12.01" y2="17" />
        </svg>
      );
    case "logs":
      return (
        <svg {...props}>
          <polyline points="4 17 10 11 4 5" />
          <line x1="12" y1="19" x2="20" y2="19" />
        </svg>
      );
    case "graph":
      return (
        <svg {...props}>
          <circle cx="6" cy="6" r="3" />
          <circle cx="18" cy="6" r="3" />
          <circle cx="12" cy="18" r="3" />
          <line x1="8.5" y1="7.5" x2="10.5" y2="15.5" />
          <line x1="15.5" y1="7.5" x2="13.5" y2="15.5" />
        </svg>
      );
    case "upload":
      return (
        <svg {...props}>
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
          <polyline points="17 8 12 3 7 8" />
          <line x1="12" y1="3" x2="12" y2="15" />
        </svg>
      );
    case "bell":
      return (
        <svg {...props}>
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
      );
    case "eval":
      return (
        <svg {...props}>
          <line x1="18" y1="20" x2="18" y2="10" />
          <line x1="12" y1="20" x2="12" y2="4" />
          <line x1="6" y1="20" x2="6" y2="14" />
        </svg>
      );
    case "settings":
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.82 1 1.48 1H21a2 2 0 0 1 0 4h-.09c-.66 0-1.22.4-1.51 1z" />
        </svg>
      );
    case "play":
      return (
        <svg {...props}>
          <polygon points="5 3 19 12 5 21 5 3" />
        </svg>
      );
    default:
      return null;
  }
}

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

function StatusBadge({ status }) {
  const st = (status || "analysed").toLowerCase();
  const cls =
    st === "resolved"
      ? "badge-ok"
      : st === "investigating"
      ? "badge-warn"
      : st === "ignored"
      ? "badge-error"
      : "badge-info";
  return <span className={`badge ${cls}`}>{st}</span>;
}

function computeGraphLayout(services) {
  if (!services?.length) return { nodes: [], edges: [], positions: {} };
  const names = new Set(services.map((s) => s.service_name));
  services.forEach((s) => (s.depends_on || []).forEach((d) => names.add(d)));
  const allNames = [...names];

  const depsMap = Object.fromEntries(services.map((s) => [s.service_name, s.depends_on || []]));
  const depthMemo = {};
  const visiting = new Set();

  function getDepth(name) {
    if (depthMemo[name] !== undefined) return depthMemo[name];
    if (visiting.has(name)) return 0;
    visiting.add(name);
    const deps = depsMap[name] || [];
    const d = deps.length === 0 ? 0 : 1 + Math.max(...deps.map(getDepth));
    visiting.delete(name);
    depthMemo[name] = d;
    return d;
  }

  allNames.forEach(getDepth);
  const maxDepth = Math.max(0, ...Object.values(depthMemo));
  const byLayer = {};
  allNames.forEach((n) => {
    const col = maxDepth - depthMemo[n];
    byLayer[col] = byLayer[col] || [];
    byLayer[col].push(n);
  });

  const positions = {};
  const colWidth = 195;
  Object.entries(byLayer).forEach(([colStr, list]) => {
    const col = Number(colStr);
    const x = 105 + col * colWidth;
    list.forEach((name, idx) => {
      const spacing = 260 / (list.length + 1);
      const y = spacing * (idx + 1);
      positions[name] = { name, x, y };
    });
  });

  const edges = [];
  services.forEach((s) => {
    (s.depends_on || []).forEach((dep) => {
      if (positions[s.service_name] && positions[dep]) {
        edges.push({ from: s.service_name, to: dep });
      }
    });
  });

  return { nodes: Object.values(positions), edges, positions };
}

const TAB_TITLES = {
  analytics: "Overview & Observability Analytics",
  incidents: "Incidents",
  details: "Incident Investigation",
  explorer: "Workspace Log Explorer",
  graph: "Service Dependency Graph",
  upload: "Ingest Logs & OpenTelemetry",
  alerts: "Webhook Alerts",
  eval: "Evaluation & Weight Calibration",
  settings: "Workspaces, Auth & Retention",
};

export default function App() {
  const [tab, setTab] = useState("analytics");
  const [detailSubTab, setDetailSubTab] = useState("root-cause");
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWsId, setActiveWsId] = useState(1);
  const [newWsName, setNewWsName] = useState("");
  const [workspace, setWorkspace] = useState(null);
  const [theme, setTheme] = useState("dark");
  const [toast, setToast] = useState("");

  // Auth state
  const [authUser, setAuthUser] = useState(null);
  const [authMode, setAuthMode] = useState("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authMsg, setAuthMsg] = useState("");

  // Incidents & Details
  const [incidents, setIncidents] = useState([]);
  const [incSearch, setIncSearch] = useState("");
  const [incStatusFilter, setIncStatusFilter] = useState("");
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [codeContext, setCodeContext] = useState([]);
  const [fixSuggestion, setFixSuggestion] = useState(null);
  const [highlightedEventId, setHighlightedEventId] = useState(null);
  const [confirmedCandId, setConfirmedCandId] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [streamConnected, setStreamConnected] = useState(false);

  // Log Explorer state
  const [explorerEvents, setExplorerEvents] = useState([]);
  const [expSearch, setExpSearch] = useState("");
  const [expSeverity, setExpSeverity] = useState("");
  const [expMalformedOnly, setExpMalformedOnly] = useState(false);
  const [expRedactedOnly, setExpRedactedOnly] = useState(false);

  // Upload & OTel state
  const fileInputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [rawLogText, setRawLogText] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploadError, setUploadError] = useState("");
  const [otelStatus, setOtelStatus] = useState("");
  const [selectedGraphSvc, setSelectedGraphSvc] = useState(null);

  // Timeline filters
  const [sevFilter, setSevFilter] = useState("");
  const [svcFilter, setSvcFilter] = useState("");

  // Simulators
  const [simulating, setSimulating] = useState(false);
  const [runningJavaDemo, setRunningJavaDemo] = useState(false);

  // Evaluation & calibration
  const [evalMetrics, setEvalMetrics] = useState(null);
  const [runningEval, setRunningEval] = useState(false);
  const [calibResult, setCalibResult] = useState(null);

  // Settings
  const [newSvcName, setNewSvcName] = useState("");
  const [newSvcDeps, setNewSvcDeps] = useState("");
  const [tokens, setTokens] = useState([]);
  const [newTokenName, setNewTokenName] = useState("");
  const [createdTokenSecret, setCreatedTokenSecret] = useState("");
  const [webhooks, setWebhooks] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [newHookName, setNewHookName] = useState("");
  const [newHookUrl, setNewHookUrl] = useState("http://mock-slack.local/webhook");
  const [retentionDays, setRetentionDays] = useState(30);
  const [settingsMsg, setSettingsMsg] = useState("");

  function showToast(msg) {
    setToast(msg);
  }

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 4500);
    return () => clearTimeout(t);
  }, [toast]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  async function loadWorkspaces() {
    const res = await fetch(`${API_BASE}/workspaces`);
    if (res.ok) setWorkspaces(await res.json());
  }

  async function loadWorkspaceData(wsId) {
    const [wsRes, incRes, tokRes, hookRes, alertRes, anaRes, evRes] = await Promise.all([
      fetch(`${API_BASE}/workspaces/${wsId}`),
      fetch(`${API_BASE}/incidents?workspace_id=${wsId}`),
      fetch(`${API_BASE}/workspaces/${wsId}/tokens`),
      fetch(`${API_BASE}/workspaces/${wsId}/webhooks`),
      fetch(`${API_BASE}/workspaces/${wsId}/alerts`),
      fetch(`${API_BASE}/workspaces/${wsId}/analytics`),
      fetch(`${API_BASE}/workspaces/${wsId}/events?limit=200`),
    ]);
    if (wsRes.ok) setWorkspace(await wsRes.json());
    if (incRes.ok) setIncidents(await incRes.json());
    if (tokRes.ok) setTokens(await tokRes.json());
    if (hookRes.ok) setWebhooks(await hookRes.json());
    if (alertRes.ok) setAlerts(await alertRes.json());
    if (anaRes.ok) setAnalytics(await anaRes.json());
    if (evRes.ok) setExplorerEvents(await evRes.json());
  }

  async function loadExplorerEvents() {
    const params = new URLSearchParams({ limit: "200" });
    if (expSeverity) params.set("severity", expSeverity);
    if (expSearch.trim()) params.set("search", expSearch.trim());
    if (expMalformedOnly) params.set("malformed_only", "true");
    if (expRedactedOnly) params.set("redacted_only", "true");
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/events?${params.toString()}`);
    if (res.ok) setExplorerEvents(await res.json());
  }

  async function openIncident(incId) {
    const [detRes, tlRes, ctxRes, fixRes] = await Promise.all([
      fetch(`${API_BASE}/incidents/${incId}`),
      fetch(`${API_BASE}/incidents/${incId}/timeline`),
      fetch(`${API_BASE}/incidents/${incId}/code-context`),
      fetch(`${API_BASE}/incidents/${incId}/fix-suggestions`),
    ]);
    if (detRes.ok) setSelectedIncident(await detRes.json());
    if (tlRes.ok) setTimeline(await tlRes.json());
    if (ctxRes.ok) setCodeContext(await ctxRes.json());
    if (fixRes.ok) setFixSuggestion(await fixRes.json());
    setHighlightedEventId(null);
    setConfirmedCandId(null);
    setDetailSubTab("root-cause");
    setTab("details");
  }

  useEffect(() => {
    loadWorkspaces();
  }, []);

  useEffect(() => {
    loadWorkspaceData(activeWsId);
    setSelectedIncident(null);

    const es = new EventSource(`${API_BASE}/workspaces/${activeWsId}/stream`);
    es.addEventListener("connected", () => setStreamConnected(true));
    es.addEventListener("incident_created", (evt) => {
      try {
        const data = JSON.parse(evt.data);
        showToast(`New Incident #${data.id}: ${data.title}`);
        loadWorkspaceData(activeWsId);
      } catch {
        // ignore parse errors
      }
    });
    es.onerror = () => setStreamConnected(false);
    return () => {
      es.close();
      setStreamConnected(false);
    };
  }, [activeWsId]);

  async function handleCreateWorkspace(e) {
    e.preventDefault();
    if (!newWsName.trim()) return;
    const res = await fetch(`${API_BASE}/workspaces`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newWsName.trim(), description: "Application workspace" }),
    });
    if (res.ok) {
      const ws = await res.json();
      setNewWsName("");
      await loadWorkspaces();
      setActiveWsId(ws.id);
      showToast(`Switched to workspace "${ws.name}"`);
    }
  }

  async function handleAuthSubmit(e) {
    e.preventDefault();
    setAuthMsg("");
    const endpoint = authMode === "register" ? "register" : "login";
    const body =
      authMode === "register"
        ? { name: authName, email: authEmail, password: authPassword }
        : { email: authEmail, password: authPassword };
    const res = await fetch(`${API_BASE}/auth/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) {
      setAuthMsg(data.detail || "Authentication failed");
      return;
    }
    setAuthUser(data.user);
    setAuthEmail("");
    setAuthPassword("");
    setAuthName("");
    showToast(`Signed in as ${data.user.name}`);
  }

  async function uploadSelectedFile(targetFile) {
    if (!targetFile) return;
    setUploading(true);
    setUploadError("");
    setUploadResult(null);
    try {
      const form = new FormData();
      form.append("file", targetFile);
      form.append("workspace_id", String(activeWsId));
      const res = await fetch(`${API_BASE}/uploads`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      setUploadResult(data);
      await loadWorkspaceData(activeWsId);
      showToast(`Parsed ${data.parsed_count} lines (${data.incidents_created} incident created)`);
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleRawUpload(e) {
    e.preventDefault();
    if (!rawLogText.trim()) return;
    setUploading(true);
    setUploadError("");
    setUploadResult(null);
    try {
      const res = await fetch(`${API_BASE}/uploads/raw`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          workspace_id: activeWsId,
          filename: "pasted.log",
          content: rawLogText,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Raw log analysis failed");
      setUploadResult(data);
      await loadWorkspaceData(activeWsId);
      showToast(`Analyzed pasted logs (${data.incidents_created} incident created)`);
    } catch (err) {
      setUploadError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDeleteIncident(e, incId) {
    e.stopPropagation();
    const res = await fetch(`${API_BASE}/incidents/${incId}`, { method: "DELETE" });
    if (res.ok) {
      if (selectedIncident?.id === incId) {
        setSelectedIncident(null);
        setTab("incidents");
      }
      await loadWorkspaceData(activeWsId);
      showToast(`Incident #${incId} deleted`);
    }
  }

  async function handleSendSampleOtel() {
    setOtelStatus("Sending OTLP trace...");
    const nowNano = String(Date.now() * 1_000_000);
    const traceId = `otel-${Math.random().toString(16).slice(2, 10)}`;
    const res = await fetch(`${API_BASE}/otel/traces?workspace_id=${activeWsId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        resourceSpans: [
          {
            resource: { attributes: [{ key: "service.name", value: { stringValue: "payment-service" } }] },
            scopeSpans: [
              {
                spans: [
                  {
                    traceId,
                    name: "POST /charge",
                    startTimeUnixNano: nowNano,
                    status: { code: 2, message: "Stripe gateway timeout" },
                    attributes: [{ key: "exception.type", value: { stringValue: "TimeoutError" } }],
                  },
                ],
              },
            ],
          },
          {
            resource: { attributes: [{ key: "service.name", value: { stringValue: "order-service" } }] },
            scopeSpans: [
              {
                spans: [
                  {
                    traceId,
                    name: "createOrder",
                    startTimeUnixNano: String(Number(nowNano) + 1_000_000_000),
                    status: { code: 2, message: "Order aborted due to payment failure" },
                    attributes: [{ key: "exception.type", value: { stringValue: "OrderException" } }],
                  },
                ],
              },
            ],
          },
        ],
      }),
    });
    if (res.ok) {
      const data = await res.json();
      setOtelStatus(`Ingested ${data.spans_ingested} OTel span(s); created ${data.incidents_created} incident(s).`);
      await loadWorkspaceData(activeWsId);
    } else {
      setOtelStatus("Failed to ingest OTLP trace.");
    }
  }

  async function handleSimulateCascade() {
    setSimulating(true);
    try {
      const res = await fetch(`${API_BASE}/demo/simulate?workspace_id=${activeWsId}`, { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        await loadWorkspaceData(activeWsId);
        if (data.incident_ids?.length) {
          await openIncident(data.incident_ids[0]);
        }
      }
    } finally {
      setSimulating(false);
    }
  }

  async function handleRunJavaDemo() {
    setRunningJavaDemo(true);
    try {
      const res = await fetch(`${API_BASE}/demo/run-java?workspace_id=${activeWsId}`, { method: "POST" });
      if (res.ok) {
        await loadWorkspaceData(activeWsId);
        const incRes = await fetch(`${API_BASE}/incidents?workspace_id=${activeWsId}`);
        if (incRes.ok) {
          const list = await incRes.json();
          if (list.length) await openIncident(list[0].id);
        }
        showToast("Executed JVM OrderServiceDemo.java & analyzed stdout logs");
      }
    } finally {
      setRunningJavaDemo(false);
    }
  }

  async function handleIncidentStatusChange(newStatus) {
    if (!selectedIncident) return;
    const res = await fetch(`${API_BASE}/incidents/${selectedIncident.id}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: newStatus }),
    });
    if (res.ok) {
      const updated = await res.json();
      setSelectedIncident({ ...selectedIncident, status: updated.status });
      await loadWorkspaceData(activeWsId);
      showToast(`Incident status updated to "${updated.status}"`);
    }
  }

  async function handleRunEval() {
    setRunningEval(true);
    try {
      const res = await fetch(`${API_BASE}/evaluation/run`);
      if (res.ok) {
        setEvalMetrics(await res.json());
        showToast("30-scenario benchmark completed");
      }
    } finally {
      setRunningEval(false);
    }
  }

  async function handleCalibrateWeights() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/calibrate`, { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      setCalibResult(data);
      await loadWorkspaceData(activeWsId);
      showToast(`Calibrated weights using ${data.feedback_samples} feedback sample(s)`);
    }
  }

  async function handleAddService(e) {
    e.preventDefault();
    if (!newSvcName.trim() || !workspace) return;
    const deps = newSvcDeps
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const updated = [
      ...workspace.services.filter((s) => s.service_name !== newSvcName.trim()),
      { service_name: newSvcName.trim(), depends_on: deps },
    ];
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/services`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(updated),
    });
    if (res.ok) {
      setWorkspace(await res.json());
      setNewSvcName("");
      setNewSvcDeps("");
      setSettingsMsg("Service dependency graph updated.");
    }
  }

  async function handleCreateToken(e) {
    e.preventDefault();
    if (!newTokenName.trim()) return;
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/tokens`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newTokenName.trim() }),
    });
    if (res.ok) {
      const data = await res.json();
      setCreatedTokenSecret(data.raw_token || "");
      setNewTokenName("");
      await loadWorkspaceData(activeWsId);
      showToast("Workspace API token generated");
    }
  }

  async function handleRevokeToken(tokenId) {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/tokens/${tokenId}`, { method: "DELETE" });
    if (res.ok) {
      await loadWorkspaceData(activeWsId);
      showToast("API token revoked");
    }
  }

  async function handleCreateWebhook(e) {
    e.preventDefault();
    if (!newHookName.trim() || !newHookUrl.trim()) return;
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/webhooks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newHookName.trim(), target_url: newHookUrl.trim(), min_severity: "ERROR" }),
    });
    if (res.ok) {
      setNewHookName("");
      await loadWorkspaceData(activeWsId);
      showToast("Webhook alert channel added");
    }
  }

  async function handlePurgeLogs() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/retention/purge?days=${retentionDays}`, {
      method: "POST",
    });
    if (res.ok) {
      const data = await res.json();
      setSettingsMsg(
        `Retention purge complete: removed ${data.deleted_events} event(s) and ${data.deleted_uploads} upload(s) older than ${data.retention_days} day(s).`
      );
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
      setConfirmedCandId(candidateId);
      showToast("Confirmed root cause recorded for calibration");
    }
  }

  const filteredIncidents = incidents.filter((inc) => {
    if (incStatusFilter && inc.status !== incStatusFilter) return false;
    if (incSearch && !inc.title.toLowerCase().includes(incSearch.toLowerCase())) return false;
    return true;
  });

  const filteredTimeline = timeline.filter((ev) => {
    if (sevFilter && ev.severity !== sevFilter) return false;
    if (svcFilter && ev.service_name !== svcFilter) return false;
    return true;
  });

  const timelineServices = [...new Set(timeline.map((e) => e.service_name))];
  const highlightedEvent = timeline.find((e) => e.id === highlightedEventId);
  const incidentServices = new Set(timeline.map((e) => e.service_name));
  const graph = computeGraphLayout(workspace?.services || []);

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand-row">
          <div className="brand">
            <span
              style={{
                width: 24,
                height: 24,
                borderRadius: 7,
                background: "linear-gradient(135deg, var(--accent), var(--ok))",
                color: "#fff",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 13,
                fontWeight: 800,
              }}
            >
              T
            </span>
            Trace<span>Wise</span>
          </div>
          <button
            className="btn btn-secondary"
            style={{ padding: "4px 9px", fontSize: 11.5 }}
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>
        <div className="brand-sub">
          <span className={`dot ${streamConnected ? "dot-live" : "dot-off"}`} />
          <span>{streamConnected ? "Live SSE Connected" : "Connecting..."} &middot; v5.1</span>
        </div>

        <label style={{ fontSize: 11, color: "var(--muted)", marginLeft: 2 }}>Workspace</label>
        <select value={activeWsId} onChange={(e) => setActiveWsId(Number(e.target.value))}>
          {workspaces.map((ws) => (
            <option key={ws.id} value={ws.id}>
              #{ws.id} {ws.name}
            </option>
          ))}
        </select>

        <div className="nav-section">Investigate</div>
        <button className={`nav-btn ${tab === "analytics" ? "active" : ""}`} onClick={() => setTab("analytics")}>
          <span className="nav-btn-left">
            <Icon name="overview" /> Overview
          </span>
        </button>
        <button
          className={`nav-btn ${tab === "incidents" || tab === "details" ? "active" : ""}`}
          onClick={() => setTab("incidents")}
        >
          <span className="nav-btn-left">
            <Icon name="incidents" /> Incidents
          </span>
          <span className="nav-pill">{incidents.length}</span>
        </button>
        <button
          className={`nav-btn ${tab === "explorer" ? "active" : ""}`}
          onClick={() => {
            setTab("explorer");
            loadExplorerEvents();
          }}
        >
          <span className="nav-btn-left">
            <Icon name="logs" /> Log Explorer
          </span>
          <span className="nav-pill">{explorerEvents.length}</span>
        </button>
        <button className={`nav-btn ${tab === "graph" ? "active" : ""}`} onClick={() => setTab("graph")}>
          <span className="nav-btn-left">
            <Icon name="graph" /> Service Graph
          </span>
        </button>

        <div className="nav-section">Ingest &amp; Demo</div>
        <button className={`nav-btn ${tab === "upload" ? "active" : ""}`} onClick={() => setTab("upload")}>
          <span className="nav-btn-left">
            <Icon name="upload" /> Upload &amp; Paste
          </span>
        </button>
        <button className="btn" style={{ marginTop: 4 }} onClick={handleSimulateCascade} disabled={simulating}>
          <Icon name="play" /> {simulating ? "Simulating..." : "Simulate Cascade"}
        </button>
        <button className="btn btn-secondary" onClick={handleRunJavaDemo} disabled={runningJavaDemo}>
          <Icon name="play" /> {runningJavaDemo ? "Running JVM..." : "Run Java Demo"}
        </button>

        <div className="nav-section">System</div>
        <button className={`nav-btn ${tab === "alerts" ? "active" : ""}`} onClick={() => setTab("alerts")}>
          <span className="nav-btn-left">
            <Icon name="bell" /> Alerts
          </span>
          <span className="nav-pill">{alerts.length}</span>
        </button>
        <button className={`nav-btn ${tab === "eval" ? "active" : ""}`} onClick={() => setTab("eval")}>
          <span className="nav-btn-left">
            <Icon name="eval" /> Evaluation
          </span>
        </button>
        <button className={`nav-btn ${tab === "settings" ? "active" : ""}`} onClick={() => setTab("settings")}>
          <span className="nav-btn-left">
            <Icon name="settings" /> Settings
          </span>
        </button>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <div className="row">
            <h1 className="topbar-title">{TAB_TITLES[tab] || "TraceWise"}</h1>
            {authUser && <span className="badge badge-info">{authUser.name}</span>}
          </div>
          <div className="row">
            <button className="btn btn-secondary" onClick={() => setTab("upload")}>
              + Upload / Paste Logs
            </button>
            {selectedIncident && tab !== "details" && (
              <button className="btn btn-secondary" onClick={() => setTab("details")}>
                Resume Incident #{selectedIncident.id}
              </button>
            )}
          </div>
        </header>

        <main className="main">
          {tab === "analytics" && (
            <>
              <div className="hero-banner">
                <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
                  <div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: "var(--accent)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
                      AI Software Bug Root-Cause Assistant
                    </div>
                    <h2 style={{ margin: "4px 0 6px" }}>
                      From Raw Terminal Logs to Ranked Root Cause &amp; Fix
                    </h2>
                    <p style={{ margin: 0, color: "var(--muted)", fontSize: 13.5, maxWidth: 680 }}>
                      TraceWise correlates multi-service errors across logs, OpenTelemetry traces, dependency graphs, and source files to pinpoint what failed first and how to fix it.
                    </p>
                  </div>
                  <div className="row">
                    <button className="btn" onClick={handleSimulateCascade} disabled={simulating}>
                      <Icon name="play" /> {simulating ? "Simulating..." : "Simulate Cascade"}
                    </button>
                    <button className="btn btn-secondary" onClick={handleRunJavaDemo} disabled={runningJavaDemo}>
                      <Icon name="play" /> {runningJavaDemo ? "Running JVM..." : "Run Java Demo"}
                    </button>
                  </div>
                </div>
                <div className="pipeline-grid">
                  <div className="pipeline-step">
                    <div className="pipeline-num">Stage 1 &middot; Ingest</div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginTop: 2 }}>Parse &amp; Redact</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>Plain, JSON, Java stack traces &amp; secret scrubbing</div>
                  </div>
                  <div className="pipeline-step">
                    <div className="pipeline-num">Stage 2 &middot; Correlate</div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginTop: 2 }}>Trace &amp; Graph Link</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>Connects trace_id &amp; upstream service dependencies</div>
                  </div>
                  <div className="pipeline-step">
                    <div className="pipeline-num">Stage 3 &middot; Score</div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginTop: 2 }}>Rank &amp; Detect Spikes</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>White-box scoring + IsolationForest anomaly checks</div>
                  </div>
                  <div className="pipeline-step">
                    <div className="pipeline-num">Stage 4 &middot; Fix</div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginTop: 2 }}>Code &amp; Patch Advice</div>
                    <div style={{ fontSize: 12, color: "var(--muted)" }}>Cites exact Event #ID, line number &amp; Git commit</div>
                  </div>
                </div>
              </div>

              {incidents.length === 0 && (
                <div className="card">
                  <h2 style={{ marginTop: 0 }}>Get Started with TraceWise</h2>
                  <p style={{ color: "var(--muted)", marginTop: 4 }}>
                    Choose a way to ingest application errors and see automated root-cause correlation:
                  </p>
                  <div className="grid-3" style={{ marginTop: 14 }}>
                    <button className="quick-card" onClick={handleRunJavaDemo}>
                      <div style={{ fontWeight: 700, marginBottom: 4 }}>1. Run Real Java Microservice</div>
                      <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                        Executes <code>OrderServiceDemo.java</code> on the JVM and traces the live failure chain.
                      </div>
                    </button>
                    <button className="quick-card" onClick={handleSimulateCascade}>
                      <div style={{ fontWeight: 700, marginBottom: 4 }}>2. Simulate 3-Service Cascade</div>
                      <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                        Generates a multi-service timeout &rarr; NPE &rarr; 502 incident immediately.
                      </div>
                    </button>
                    <button className="quick-card" onClick={() => setTab("upload")}>
                      <div style={{ fontWeight: 700, marginBottom: 4 }}>3. Upload or Paste Logs</div>
                      <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                        Drop a <code>.log</code>/<code>.json</code> file or paste a Java stack trace directly.
                      </div>
                    </button>
                  </div>
                </div>
              )}

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <h2 style={{ margin: 0 }}>Workspace Observability</h2>
                  <div className="row">
                    <a
                      className="btn btn-secondary"
                      style={{ textDecoration: "none" }}
                      href={`${API_BASE}/workspaces/${activeWsId}/export.json`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Export JSON Report
                    </a>
                    <button className="btn btn-secondary" onClick={() => loadWorkspaceData(activeWsId)}>
                      Refresh
                    </button>
                  </div>
                </div>
                {analytics && (
                  <div className="kpi-grid">
                    <div className="kpi-card kpi-error">
                      <div className="kpi-label">Total Incidents</div>
                      <div className="kpi-value">{analytics.total_incidents}</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Total Log Events</div>
                      <div className="kpi-value">{analytics.total_events}</div>
                    </div>
                    <div className="kpi-card kpi-ok">
                      <div className="kpi-label">Resolved</div>
                      <div className="kpi-value">{analytics.resolved_incidents}</div>
                    </div>
                    <div className="kpi-card kpi-warn">
                      <div className="kpi-label">Anomaly Spikes</div>
                      <div className="kpi-value">{analytics.anomaly_incidents}</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Avg Top-1 Score</div>
                      <div className="kpi-value">{analytics.avg_top_score.toFixed(2)}</div>
                    </div>
                  </div>
                )}
              </div>

              <div className="grid-2">
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Error Rate Timeline (1-Min Buckets)</h3>
                  {!analytics?.error_timeline?.length ? (
                    <p style={{ color: "var(--muted)" }}>No timestamped events recorded yet.</p>
                  ) : (
                    <div style={{ display: "flex", alignItems: "flex-end", gap: 10, height: 120, paddingTop: 12 }}>
                      {analytics.error_timeline.map((b) => {
                        const maxTotal = Math.max(1, ...analytics.error_timeline.map((x) => x.total));
                        const totalH = Math.max(12, Math.round((b.total / maxTotal) * 84));
                        const errH = Math.round((b.errors / Math.max(1, b.total)) * totalH);
                        return (
                          <div key={b.bucket} style={{ flex: 1, textAlign: "center" }}>
                            <div
                              title={`${b.bucket}: ${b.errors} error(s) / ${b.total} total`}
                              style={{
                                height: totalH,
                                background: "rgba(79, 140, 255, 0.35)",
                                borderRadius: 6,
                                display: "flex",
                                flexDirection: "column",
                                justifyContent: "flex-end",
                                overflow: "hidden",
                              }}
                            >
                              <div style={{ height: errH, background: "var(--error)" }} />
                            </div>
                            <div className="mono" style={{ fontSize: 11, color: "var(--muted)", marginTop: 4 }}>
                              {b.bucket}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Top Failing Services</h3>
                  {!analytics?.top_failing_services?.length ? (
                    <p style={{ color: "var(--muted)" }}>No service errors recorded yet.</p>
                  ) : (
                    <table>
                      <thead>
                        <tr>
                          <th>Service</th>
                          <th>Initiated</th>
                          <th>Errors</th>
                        </tr>
                      </thead>
                      <tbody>
                        {analytics.top_failing_services.map((s) => (
                          <tr key={s.service}>
                            <td className="mono">{s.service}</td>
                            <td>{s.incidents}</td>
                            <td>{s.error_events}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </div>

              {incidents.length > 0 && (
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                    <h3 style={{ margin: 0 }}>Recent Incidents (Click to Investigate)</h3>
                    <button className="btn btn-secondary" onClick={() => setTab("incidents")}>
                      View All
                    </button>
                  </div>
                  <table>
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Severity</th>
                        <th>Status</th>
                        <th>Title</th>
                        <th>Primary Service</th>
                      </tr>
                    </thead>
                    <tbody>
                      {incidents.slice(0, 5).map((inc) => (
                        <tr key={inc.id} className="clickable" onClick={() => openIncident(inc.id)}>
                          <td>#{inc.id}</td>
                          <td>
                            <SeverityBadge severity={inc.severity} />
                          </td>
                          <td>
                            <StatusBadge status={inc.status} />
                          </td>
                          <td>{inc.title}</td>
                          <td className="mono">{inc.primary_service}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}

          {tab === "upload" && (
            <>
              <div className="grid-2">
                <div className="card">
                  <h2 style={{ marginTop: 0 }}>Upload Log File (V1)</h2>
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>
                    Drag &amp; drop or choose <code>.log</code>, <code>.txt</code>, <code>.json</code>, <code>.out</code> (max 5 MB). Secrets are auto-redacted.
                  </p>
                  <div
                    className={`dropzone ${dragging ? "dragging" : ""}`}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragging(true);
                    }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragging(false);
                      const dropped = e.dataTransfer.files?.[0];
                      if (dropped) {
                        setFile(dropped);
                        uploadSelectedFile(dropped);
                      }
                    }}
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".log,.txt,.json,.out"
                      style={{ display: "none" }}
                      onChange={(e) => {
                        const picked = e.target.files?.[0] || null;
                        setFile(picked);
                      }}
                    />
                    <div style={{ fontWeight: 600 }}>
                      {file ? `Selected: ${file.name}` : "Drop your log file here, or click to browse"}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 4 }}>
                      Supports plain-text logs, JSON logs, and Java stack traces
                    </div>
                  </div>
                  <button
                    className="btn"
                    style={{ marginTop: 12 }}
                    disabled={!file || uploading}
                    onClick={() => uploadSelectedFile(file)}
                  >
                    {uploading ? "Analyzing..." : "Upload & Analyze File"}
                  </button>
                </div>

                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                    <h2 style={{ margin: 0 }}>Paste Raw Logs Sandbox</h2>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() =>
                        setRawLogText(
                          "2026-12-22 10:35:05 ERROR payment-service TimeoutError: Payment gateway timed out trace_id=trace-paste-1\n" +
                            "2026-12-22 10:35:06 ERROR order-service NullPointerException in OrderService.java:25 trace_id=trace-paste-1"
                        )
                      }
                    >
                      Load Sample
                    </button>
                  </div>
                  <form onSubmit={handleRawUpload}>
                    <textarea
                      rows={6}
                      style={{ width: "100%", fontFamily: "monospace", fontSize: 12.5 }}
                      placeholder="Paste terminal output, JSON logs, or Java stack traces..."
                      value={rawLogText}
                      onChange={(e) => setRawLogText(e.target.value)}
                    />
                    <button className="btn" type="submit" style={{ marginTop: 10 }} disabled={!rawLogText.trim() || uploading}>
                      {uploading ? "Analyzing..." : "Analyze Pasted Logs"}
                    </button>
                  </form>
                </div>
              </div>

              {uploadError && (
                <div className="card" style={{ borderColor: "var(--error)", color: "var(--error)" }}>
                  {uploadError}
                </div>
              )}

              {uploadResult && (
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong>Upload #{uploadResult.id} ({uploadResult.filename}) Completed</strong>
                    {uploadResult.incidents_created > 0 && (
                      <button className="btn btn-secondary" onClick={() => setTab("incidents")}>
                        Inspect Incidents &rarr;
                      </button>
                    )}
                  </div>
                  <div className="row" style={{ marginTop: 10 }}>
                    <span className="badge badge-info">Total: {uploadResult.total_lines}</span>
                    <span className="badge badge-ok">Parsed: {uploadResult.parsed_count}</span>
                    <span className="badge badge-warn">Malformed: {uploadResult.malformed_count}</span>
                    <span className="badge badge-warn">Redacted: {uploadResult.redacted_count}</span>
                    <span className="badge badge-error">Incidents: {uploadResult.incidents_created}</span>
                  </div>
                </div>
              )}

              <div className="grid-2">
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>OpenTelemetry (OTLP JSON)</h3>
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>
                    Send <code>resourceSpans</code> directly to <code>POST /api/v1/otel/traces</code>.
                  </p>
                  <button className="btn btn-secondary" onClick={handleSendSampleOtel}>
                    Send Sample OTLP Trace
                  </button>
                  {otelStatus && <p style={{ marginTop: 10, color: "var(--ok)", fontSize: 13 }}>{otelStatus}</p>}
                </div>

                <div className="card">
                  <h3 style={{ marginTop: 0 }}>V2 Watcher &amp; Local CLI</h3>
                  <div className="code-block" style={{ padding: 12, fontFamily: "monospace", fontSize: 12 }}>
                    <div># Watch terminal log file live (V2):</div>
                    <div style={{ color: "#34d399" }}>
                      python -m agent.log_watcher demo_java/app.log --workspace-id {activeWsId} --from-start
                    </div>
                    <div style={{ marginTop: 8 }}># Run CLI root-cause analyzer:</div>
                    <div style={{ color: "#60a5fa" }}>
                      python -m backend.app.cli analyze samples/sample_chain.log
                    </div>
                  </div>
                </div>
              </div>
            </>
          )}

          {tab === "explorer" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                <h2 style={{ margin: 0 }}>Workspace Log Explorer</h2>
                <div className="row">
                  <input
                    type="text"
                    placeholder="Search raw log..."
                    value={expSearch}
                    onChange={(e) => setExpSearch(e.target.value)}
                  />
                  <select value={expSeverity} onChange={(e) => setExpSeverity(e.target.value)}>
                    <option value="">All Severities</option>
                    <option value="INFO">INFO</option>
                    <option value="WARN">WARN</option>
                    <option value="ERROR">ERROR</option>
                    <option value="UNKNOWN">UNKNOWN</option>
                  </select>
                  <label style={{ fontSize: 12.5 }}>
                    <input
                      type="checkbox"
                      checked={expMalformedOnly}
                      onChange={(e) => setExpMalformedOnly(e.target.checked)}
                    />{" "}
                    Malformed
                  </label>
                  <label style={{ fontSize: 12.5 }}>
                    <input
                      type="checkbox"
                      checked={expRedactedOnly}
                      onChange={(e) => setExpRedactedOnly(e.target.checked)}
                    />{" "}
                    Redacted
                  </label>
                  <button className="btn btn-secondary" onClick={loadExplorerEvents}>
                    Apply
                  </button>
                </div>
              </div>
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Line</th>
                    <th>Severity</th>
                    <th>Service</th>
                    <th>Flags</th>
                    <th>Raw Log</th>
                  </tr>
                </thead>
                <tbody>
                  {explorerEvents.map((ev) => (
                    <tr key={ev.id}>
                      <td>#{ev.id}</td>
                      <td>{ev.line_number}</td>
                      <td>
                        <SeverityBadge severity={ev.severity} />
                      </td>
                      <td className="mono">{ev.service_name}</td>
                      <td>
                        {ev.was_redacted && <span className="badge badge-warn">REDACTED</span>}{" "}
                        {ev.is_malformed && <span className="badge badge-error">MALFORMED</span>}{" "}
                        {ev.out_of_order && <span className="badge badge-info">OUT-OF-ORDER</span>}
                      </td>
                      <td className="mono">{ev.raw_line}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {tab === "incidents" && (
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 14 }}>
                <h2 style={{ margin: 0 }}>Incidents</h2>
                <div className="row">
                  <input
                    type="text"
                    placeholder="Search title..."
                    value={incSearch}
                    onChange={(e) => setIncSearch(e.target.value)}
                  />
                  <select value={incStatusFilter} onChange={(e) => setIncStatusFilter(e.target.value)}>
                    <option value="">All Statuses</option>
                    <option value="analysed">analysed</option>
                    <option value="investigating">investigating</option>
                    <option value="resolved">resolved</option>
                    <option value="ignored">ignored</option>
                  </select>
                  <button className="btn btn-secondary" onClick={() => loadWorkspaceData(activeWsId)}>
                    Refresh
                  </button>
                </div>
              </div>
              {filteredIncidents.length === 0 ? (
                <p style={{ color: "var(--muted)" }}>
                  No matching incidents. Upload a log file or click <strong>Simulate Cascade</strong>.
                </p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Severity</th>
                      <th>Status</th>
                      <th>Title</th>
                      <th>Primary Service</th>
                      <th>Events</th>
                      <th>Anomaly</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredIncidents.map((inc) => (
                      <tr key={inc.id} className="clickable" onClick={() => openIncident(inc.id)}>
                        <td>#{inc.id}</td>
                        <td>
                          <SeverityBadge severity={inc.severity} />
                        </td>
                        <td>
                          <StatusBadge status={inc.status} />
                        </td>
                        <td>{inc.title}</td>
                        <td className="mono">{inc.primary_service}</td>
                        <td>{inc.event_count}</td>
                        <td>{inc.has_anomaly ? <span className="badge badge-warn">Spike</span> : "—"}</td>
                        <td>
                          <button className="btn btn-danger" onClick={(e) => handleDeleteIncident(e, inc.id)}>
                            Delete
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {tab === "details" && selectedIncident && (
            <>
              <div className="row" style={{ marginBottom: 12, fontSize: 13 }}>
                <button className="btn btn-secondary" onClick={() => setTab("incidents")}>
                  &larr; All Incidents
                </button>
                <span style={{ color: "var(--muted)" }}>
                  Incident #{selectedIncident.id} / {selectedIncident.primary_service}
                </span>
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <h2 style={{ margin: 0 }}>
                    #{selectedIncident.id}: {selectedIncident.title}
                  </h2>
                  <div className="row">
                    <select
                      value={selectedIncident.status}
                      onChange={(e) => handleIncidentStatusChange(e.target.value)}
                    >
                      <option value="analysed">analysed</option>
                      <option value="investigating">investigating</option>
                      <option value="resolved">resolved</option>
                      <option value="ignored">ignored</option>
                    </select>
                    <a
                      className="btn btn-secondary"
                      style={{ textDecoration: "none" }}
                      href={`${API_BASE}/incidents/${selectedIncident.id}/report.md`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Export Postmortem (.md)
                    </a>
                    <SeverityBadge severity={selectedIncident.severity} />
                  </div>
                </div>

                {selectedIncident.report && (
                  <>
                    <p style={{ marginTop: 12, lineHeight: 1.55 }}>{selectedIncident.report.summary}</p>
                    {selectedIncident.report.cited_event_ids?.length > 0 && (
                      <div className="row" style={{ marginTop: 8 }}>
                        <span style={{ fontSize: 12, color: "var(--muted)" }}>Cited Evidence:</span>
                        {selectedIncident.report.cited_event_ids.map((eid) => (
                          <button
                            key={eid}
                            className="btn btn-secondary"
                            style={{ padding: "4px 10px", fontSize: 12 }}
                            onClick={() => {
                              setDetailSubTab("root-cause");
                              setHighlightedEventId(eid);
                            }}
                          >
                            Event #{eid}
                          </button>
                        ))}
                      </div>
                    )}
                  </>
                )}

                {fixSuggestion?.blast_radius_services?.length > 0 && (
                  <div className="row" style={{ marginTop: 12 }}>
                    <span style={{ fontSize: 12, color: "var(--muted)" }}>Cascade Path:</span>
                    <span className="badge badge-error">{fixSuggestion.root_service} (Root Cause)</span>
                    {fixSuggestion.blast_radius_services.map((svc) => (
                      <span key={svc} className="row" style={{ gap: 6 }}>
                        <span style={{ color: "var(--muted)" }}>&rarr;</span>
                        <span className="badge badge-warn">{svc}</span>
                      </span>
                    ))}
                  </div>
                )}

                {selectedIncident.limitations?.length > 0 && (
                  <div className="warn-box" style={{ marginTop: 12 }}>
                    <strong>Uncertainty &amp; Limitations:</strong> {selectedIncident.limitations.join(" | ")}
                  </div>
                )}
              </div>

              <div className="subtabs">
                <button
                  className={`subtab-btn ${detailSubTab === "root-cause" ? "active" : ""}`}
                  onClick={() => setDetailSubTab("root-cause")}
                >
                  Root-Cause &amp; Fix ({selectedIncident.candidates.length})
                </button>
                <button
                  className={`subtab-btn ${detailSubTab === "timeline" ? "active" : ""}`}
                  onClick={() => setDetailSubTab("timeline")}
                >
                  Event Timeline ({timeline.length})
                </button>
                <button
                  className={`subtab-btn ${detailSubTab === "code" ? "active" : ""}`}
                  onClick={() => setDetailSubTab("code")}
                >
                  Code &amp; Git Context ({codeContext.length})
                </button>
              </div>

              {detailSubTab === "root-cause" && (
                <>
                  <div className="card">
                    <h3 style={{ marginTop: 0 }}>Ranked Root-Cause Candidates</h3>
                    {selectedIncident.candidates.map((cand) => (
                      <div key={cand.id} className="evidence-box" style={{ marginBottom: 14 }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <div>
                            <strong>
                              Rank #{cand.rank}: {cand.service}
                            </strong>{" "}
                            — {cand.candidate_cause}
                          </div>
                          <span className="badge badge-info">Score: {cand.score.toFixed(2)}</span>
                        </div>
                        <div className="score-bar-track">
                          <div
                            className="score-bar-fill"
                            style={{ width: `${Math.min(100, Math.round(cand.score * 100))}%` }}
                          />
                        </div>
                        <ul style={{ margin: "8px 0", paddingLeft: 20, fontSize: 13 }}>
                          {cand.evidence.map((ev, i) => (
                            <li key={i}>{ev}</li>
                          ))}
                        </ul>
                        {cand.signal_breakdown && Object.keys(cand.signal_breakdown).length > 0 && (
                          <div className="row" style={{ marginBottom: 10, gap: 6 }}>
                            {Object.entries(cand.signal_breakdown).map(([sig, val]) => (
                              <span
                                key={sig}
                                className="badge"
                                style={{
                                  background: val > 0 ? "var(--accent-soft)" : "var(--panel)",
                                  color: val > 0 ? "var(--accent)" : "var(--muted)",
                                  border: "1px solid var(--border)",
                                  fontSize: 11,
                                }}
                              >
                                {sig}: +{Number(val).toFixed(2)}
                              </span>
                            ))}
                          </div>
                        )}
                        <div className="row">
                          <button className="btn btn-secondary" onClick={() => setHighlightedEventId(cand.event_id)}>
                            Inspect Event #{cand.event_id}
                          </button>
                          <button
                            className={`btn ${confirmedCandId === cand.id ? "btn-success" : "btn-secondary"}`}
                            onClick={() => submitFeedback(cand.id, true)}
                          >
                            {confirmedCandId === cand.id ? "Confirmed" : "Confirm Root Cause"}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>

                  {highlightedEvent && (
                    <div className="card">
                      <div className="row" style={{ justifyContent: "space-between" }}>
                        <h3 style={{ margin: 0 }}>Supporting Log Evidence (Event #{highlightedEvent.id})</h3>
                        <button className="btn btn-secondary" onClick={() => setHighlightedEventId(null)}>
                          Close
                        </button>
                      </div>
                      <div className="code-block" style={{ padding: 12 }}>
                        <div style={{ fontSize: 12, color: "#94a3b8" }}>
                          Line {highlightedEvent.line_number} | {highlightedEvent.service_name} |{" "}
                          {highlightedEvent.timestamp || "no-timestamp"}
                        </div>
                        <div style={{ marginTop: 6 }}>{highlightedEvent.raw_line}</div>
                      </div>
                    </div>
                  )}

                  {fixSuggestion && (
                    <div className="card">
                      <div className="row" style={{ justifyContent: "space-between" }}>
                        <h3 style={{ margin: 0 }}>Likely Fix &amp; Cascade Impact</h3>
                        <span className="badge badge-warn">
                          Blast radius: {fixSuggestion.blast_radius_services.length} downstream service(s)
                        </span>
                      </div>
                      <p style={{ marginTop: 10 }}>
                        <strong>{fixSuggestion.title}:</strong> {fixSuggestion.likely_cause}
                      </p>
                      <div className="code-block" style={{ padding: 12, fontFamily: "monospace", fontSize: 12.5, whiteSpace: "pre-wrap" }}>
                        {fixSuggestion.suggested_patch}
                      </div>
                      <ul style={{ marginTop: 10, fontSize: 13 }}>
                        {fixSuggestion.verification_steps.map((step, i) => (
                          <li key={i}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </>
              )}

              {detailSubTab === "timeline" && (
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                    <h3 style={{ margin: 0 }}>Chronological Event Timeline</h3>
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

              {detailSubTab === "code" && (
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Source Code &amp; Git Commit Context</h3>
                  {codeContext.length === 0 ? (
                    <p style={{ color: "var(--muted)" }}>No local source file references found in this incident.</p>
                  ) : (
                    codeContext.map((ctx) => (
                      <div key={ctx.file_ref} style={{ marginBottom: 14 }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <span className="mono">
                            <strong>{ctx.resolved_path}</strong> (line {ctx.target_line})
                          </span>
                          <span className="badge badge-info">{ctx.service}</span>
                        </div>
                        <div className="code-block">
                          {ctx.snippet.map((ln) => (
                            <div key={ln.line_number} className={`code-line ${ln.is_target ? "target" : ""}`}>
                              <span className="code-ln">{ln.line_number}</span>
                              <span>{ln.content}</span>
                            </div>
                          ))}
                        </div>
                        {ctx.recent_commits?.length > 0 && (
                          <div style={{ marginTop: 8, fontSize: 12, color: "var(--muted)" }}>
                            Recent Git commits:{" "}
                            {ctx.recent_commits.map((c, i) => (
                              <span key={i} className="mono" style={{ marginRight: 10 }}>
                                [{c}]
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}
            </>
          )}

          {tab === "graph" && (
            <div className="card">
              <h2 style={{ marginTop: 0 }}>Directed Service Dependency Graph</h2>
              <p style={{ color: "var(--muted)", fontSize: 13 }}>
                Click any node to inspect its upstream dependencies and incident history.
              </p>
              <svg width="100%" height="280" viewBox="0 0 820 260" style={{ background: "var(--code-bg)", borderRadius: 12, border: "1px solid var(--border)" }}>
                <defs>
                  <pattern id="dot-grid" width="20" height="20" patternUnits="userSpaceOnUse">
                    <circle cx="2" cy="2" r="1" fill="rgba(148, 163, 184, 0.2)" />
                  </pattern>
                  <marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L9,3 z" fill="#4f8cff" />
                  </marker>
                  <marker id="arrow-hot" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L9,3 z" fill="#ff5d6c" />
                  </marker>
                </defs>
                <rect width="820" height="260" fill="url(#dot-grid)" />
                {graph.edges.map((edge, idx) => {
                  const src = graph.positions[edge.from];
                  const dst = graph.positions[edge.to];
                  const isHot = incidentServices.has(edge.from) && incidentServices.has(edge.to);
                  return (
                    <line
                      key={idx}
                      x1={src.x + 68}
                      y1={src.y}
                      x2={dst.x - 72}
                      y2={dst.y}
                      stroke={isHot ? "#ff5d6c" : "#4f8cff"}
                      strokeWidth={isHot ? "2.5" : "1.5"}
                      markerEnd={isHot ? "url(#arrow-hot)" : "url(#arrow)"}
                    />
                  );
                })}
                {graph.nodes.map((node) => {
                  const isPrimary = selectedIncident?.primary_service === node.name;
                  const inIncident = incidentServices.has(node.name);
                  const isSelected = selectedGraphSvc === node.name;
                  return (
                    <g key={node.name} style={{ cursor: "pointer" }} onClick={() => setSelectedGraphSvc(node.name)}>
                      <rect
                        x={node.x - 68}
                        y={node.y - 22}
                        width="136"
                        height="44"
                        rx="10"
                        fill={
                          isPrimary
                            ? "rgba(255, 93, 108, 0.28)"
                            : inIncident
                            ? "rgba(245, 183, 71, 0.18)"
                            : "#1a2340"
                        }
                        stroke={isSelected ? "#34d399" : isPrimary ? "#ff5d6c" : inIncident ? "#f5b747" : "#4f8cff"}
                        strokeWidth={isSelected ? "3" : "2"}
                      />
                      <text x={node.x} y={node.y + 5} textAnchor="middle" fill="#fff" fontSize="12.5" fontWeight="600">
                        {node.name}
                      </text>
                    </g>
                  );
                })}
              </svg>
              {selectedGraphSvc && (
                <div className="evidence-box" style={{ marginTop: 14 }}>
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong className="mono">{selectedGraphSvc}</strong>
                    <button className="btn btn-secondary" onClick={() => setSelectedGraphSvc(null)}>
                      Close
                    </button>
                  </div>
                  <p style={{ margin: "6px 0", fontSize: 13 }}>
                    Depends on:{" "}
                    <span className="mono">
                      {(workspace?.services.find((s) => s.service_name === selectedGraphSvc)?.depends_on || []).join(", ") ||
                        "none"}
                    </span>
                  </p>
                  <p style={{ margin: "6px 0", fontSize: 13 }}>
                    Incidents initiated: <strong>{incidents.filter((i) => i.primary_service === selectedGraphSvc).length}</strong>
                  </p>
                </div>
              )}
            </div>
          )}

          {tab === "alerts" && (
            <div className="grid-2">
              <div className="card">
                <h2 style={{ marginTop: 0 }}>Webhook Channels</h2>
                <form onSubmit={handleCreateWebhook} className="row" style={{ marginBottom: 12 }}>
                  <input
                    type="text"
                    placeholder="Webhook name"
                    value={newHookName}
                    onChange={(e) => setNewHookName(e.target.value)}
                  />
                  <input
                    type="text"
                    placeholder="Webhook URL"
                    style={{ flex: 1 }}
                    value={newHookUrl}
                    onChange={(e) => setNewHookUrl(e.target.value)}
                  />
                  <button className="btn" type="submit">
                    Add
                  </button>
                </form>
                {webhooks.map((w) => (
                  <div key={w.id} className="evidence-box">
                    <strong>{w.name}</strong> &rarr; <span className="mono">{w.target_url}</span>
                  </div>
                ))}
              </div>

              <div className="card">
                <h2 style={{ marginTop: 0 }}>Alert Delivery History</h2>
                {alerts.length === 0 ? (
                  <p style={{ color: "var(--muted)" }}>No alerts triggered yet.</p>
                ) : (
                  <table>
                    <thead>
                      <tr>
                        <th>Webhook</th>
                        <th>Incident</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {alerts.map((a) => (
                        <tr key={a.id}>
                          <td>{a.webhook_name}</td>
                          <td>#{a.incident_id}</td>
                          <td>
                            <span className="badge badge-info">{a.status}</span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          )}

          {tab === "eval" && (
            <>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div>
                    <h2 style={{ margin: 0 }}>Controlled Evaluation Benchmark (30 Scenarios)</h2>
                    <p style={{ color: "var(--muted)", marginTop: 6, fontSize: 13 }}>
                      25 core scenarios + 5 unseen edge-case scenarios (clock skew, JSON traces, redacted secrets, mixed noise).
                    </p>
                  </div>
                  <button className="btn" onClick={handleRunEval} disabled={runningEval}>
                    {runningEval ? "Running..." : "Run Benchmark"}
                  </button>
                </div>
                {evalMetrics && (
                  <div className="kpi-grid">
                    <div className="kpi-card">
                      <div className="kpi-label">Root-Cause Top-1</div>
                      <div className="kpi-value">{(evalMetrics.root_cause_top1_accuracy * 100).toFixed(1)}%</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Unseen Top-1</div>
                      <div className="kpi-value">{(evalMetrics.unseen_top1_accuracy * 100).toFixed(1)}%</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Root-Cause Top-3</div>
                      <div className="kpi-value">{(evalMetrics.root_cause_top3_accuracy * 100).toFixed(1)}%</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Parsing Accuracy</div>
                      <div className="kpi-value">{(evalMetrics.parsing_accuracy * 100).toFixed(1)}%</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Explainability</div>
                      <div className="kpi-value">{(evalMetrics.explainability_coverage * 100).toFixed(1)}%</div>
                    </div>
                    <div className="kpi-card">
                      <div className="kpi-label">Latency</div>
                      <div className="kpi-value">{evalMetrics.processing_time_ms} ms</div>
                    </div>
                  </div>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div>
                    <h3 style={{ margin: 0 }}>Feedback-Driven Scoring Calibration</h3>
                    <p style={{ color: "var(--muted)", fontSize: 13 }}>
                      Tunes Stage C weights using confirmed developer feedback.
                    </p>
                  </div>
                  <button className="btn btn-secondary" onClick={handleCalibrateWeights}>
                    Calibrate Weights
                  </button>
                </div>
                <div className="kpi-grid">
                  {Object.entries(calibResult?.weights || workspace?.scoring_weights || {}).map(([k, v]) => (
                    <div key={k} className="kpi-card">
                      <div className="kpi-label">{k}</div>
                      <div className="kpi-value" style={{ fontSize: 18 }}>
                        {Number(v).toFixed(3)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {tab === "settings" && (
            <>
              {settingsMsg && (
                <div className="card" style={{ borderColor: "var(--ok)", color: "var(--ok)" }}>
                  {settingsMsg}
                </div>
              )}

              <div className="grid-2">
                <div className="card">
                  <h2 style={{ marginTop: 0 }}>Developer Account</h2>
                  {authUser ? (
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <span>
                        Signed in as <strong>{authUser.name}</strong> ({authUser.email})
                      </span>
                      <button className="btn btn-secondary" onClick={() => setAuthUser(null)}>
                        Sign Out
                      </button>
                    </div>
                  ) : (
                    <form onSubmit={handleAuthSubmit} className="row">
                      <select value={authMode} onChange={(e) => setAuthMode(e.target.value)}>
                        <option value="login">Sign In</option>
                        <option value="register">Register</option>
                      </select>
                      {authMode === "register" && (
                        <input
                          type="text"
                          placeholder="Full name"
                          value={authName}
                          onChange={(e) => setAuthName(e.target.value)}
                        />
                      )}
                      <input type="text" placeholder="Email" value={authEmail} onChange={(e) => setAuthEmail(e.target.value)} />
                      <input
                        type="password"
                        placeholder="Password"
                        value={authPassword}
                        onChange={(e) => setAuthPassword(e.target.value)}
                      />
                      <button className="btn" type="submit">
                        {authMode === "register" ? "Register" : "Sign In"}
                      </button>
                      {authMsg && <span style={{ color: "var(--error)" }}>{authMsg}</span>}
                    </form>
                  )}
                </div>

                <div className="card">
                  <h2 style={{ marginTop: 0 }}>Create Workspace</h2>
                  <form onSubmit={handleCreateWorkspace} className="row">
                    <input
                      type="text"
                      placeholder="Workspace name"
                      style={{ flex: 1 }}
                      value={newWsName}
                      onChange={(e) => setNewWsName(e.target.value)}
                    />
                    <button className="btn" type="submit">
                      Create
                    </button>
                  </form>
                </div>
              </div>

              <div className="card">
                <h2 style={{ marginTop: 0 }}>Service Dependency Configuration</h2>
                <form onSubmit={handleAddService} className="row" style={{ marginBottom: 14 }}>
                  <input
                    type="text"
                    placeholder="Service name (e.g. cart-service)"
                    value={newSvcName}
                    onChange={(e) => setNewSvcName(e.target.value)}
                  />
                  <input
                    type="text"
                    placeholder="Depends on (comma-separated)"
                    value={newSvcDeps}
                    onChange={(e) => setNewSvcDeps(e.target.value)}
                  />
                  <button className="btn" type="submit">
                    Add / Update Service
                  </button>
                </form>
                {(workspace?.services || []).map((s) => (
                  <div key={s.service_name} className="evidence-box">
                    <strong className="mono">{s.service_name}</strong> depends on{" "}
                    <span className="mono">{(s.depends_on || []).join(", ") || "none"}</span>
                  </div>
                ))}
              </div>

              <div className="grid-2">
                <div className="card">
                  <h2 style={{ marginTop: 0 }}>API Tokens</h2>
                  <form onSubmit={handleCreateToken} className="row" style={{ marginBottom: 12 }}>
                    <input
                      type="text"
                      placeholder="Token label"
                      value={newTokenName}
                      onChange={(e) => setNewTokenName(e.target.value)}
                    />
                    <button className="btn" type="submit">
                      Generate
                    </button>
                  </form>
                  {createdTokenSecret && (
                    <div className="warn-box" style={{ marginBottom: 12 }}>
                      Token (copy now): <code className="mono">{createdTokenSecret}</code>
                    </div>
                  )}
                  <table>
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Prefix</th>
                        <th>Status</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tokens.map((t) => (
                        <tr key={t.id}>
                          <td>{t.name}</td>
                          <td className="mono">{t.token_prefix}...</td>
                          <td>
                            <span className={`badge ${t.is_active ? "badge-ok" : "badge-error"}`}>
                              {t.is_active ? "Active" : "Revoked"}
                            </span>
                          </td>
                          <td>
                            {t.is_active && (
                              <button className="btn btn-danger" onClick={() => handleRevokeToken(t.id)}>
                                Revoke
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="card">
                  <h2 style={{ marginTop: 0 }}>Log Retention</h2>
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>
                    Purge old raw log lines &amp; uploads for data privacy compliance.
                  </p>
                  <div className="row">
                    <label>Older than (days):</label>
                    <input
                      type="number"
                      min="0"
                      max="3650"
                      value={retentionDays}
                      onChange={(e) => setRetentionDays(Number(e.target.value))}
                    />
                    <button className="btn btn-danger" onClick={handlePurgeLogs}>
                      Purge Expired Logs
                    </button>
                  </div>
                </div>
              </div>
            </>
          )}
        </main>
      </div>

      {toast && (
        <div className="toast">
          <span>{toast}</span>
          <button className="btn btn-secondary" style={{ padding: "4px 8px", fontSize: 11 }} onClick={() => setToast("")}>
            Close
          </button>
        </div>
      )}
    </div>
  );
}
