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
    case "sparkles":
      return (
        <svg {...props}>
          <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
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
    case "map":
      return (
        <svg {...props}>
          <circle cx="6" cy="6" r="3" />
          <circle cx="18" cy="6" r="3" />
          <circle cx="12" cy="18" r="3" />
          <line x1="8.5" y1="7.5" x2="10.5" y2="15.5" />
          <line x1="15.5" y1="7.5" x2="13.5" y2="15.5" />
        </svg>
      );
    case "settings":
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.82 1 1.48 1H21a2 2 0 0 1 0 4h-.09c-.66 0-1.22.4-1.51 1z" />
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
    case "play":
      return (
        <svg {...props}>
          <polygon points="5 3 19 12 5 21 5 3" />
        </svg>
      );
    case "send":
      return (
        <svg {...props}>
          <line x1="22" y1="2" x2="11" y2="13" />
          <polygon points="22 2 15 22 11 13 2 9 22 2" />
        </svg>
      );
    case "copy":
      return (
        <svg {...props}>
          <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
          <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
        </svg>
      );
    default:
      return null;
  }
}

function renderInlineTokens(text) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{renderInlineTokens(part.slice(2, -2))}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="mono"
          style={{ background: "var(--panel)", padding: "1px 5px", borderRadius: 4 }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function renderAiMessage(text) {
  const segments = String(text || "").split(/(```[\s\S]*?```)/g);
  return segments.map((seg, idx) => {
    if (seg.startsWith("```") && seg.endsWith("```")) {
      const inner = seg.slice(3, -3).replace(/^[a-zA-Z0-9_-]+\n/, "");
      return (
        <pre
          key={idx}
          className="code-block"
          style={{ padding: 10, fontFamily: "monospace", fontSize: 12, whiteSpace: "pre-wrap" }}
        >
          {inner.trim()}
        </pre>
      );
    }
    return <span key={idx}>{renderInlineTokens(seg)}</span>;
  });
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

export default function App() {
  const [view, setView] = useState("assistant"); // assistant | incidents | system | settings
  const [systemTab, setSystemTab] = useState("graph"); // graph | logs | alerts
  const [settingsTab, setSettingsTab] = useState("accuracy"); // accuracy | services | security
  const [showDeepEvidence, setShowDeepEvidence] = useState(false);

  const [workspaces, setWorkspaces] = useState([]);
  const [activeWsId, setActiveWsId] = useState(1);
  const [workspace, setWorkspace] = useState(null);
  const [theme, setTheme] = useState("dark");
  const [toast, setToast] = useState("");

  // Incidents & active AI investigation
  const [incidents, setIncidents] = useState([]);
  const [incSearch, setIncSearch] = useState("");
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [timeline, setTimeline] = useState([]);
  const [codeContext, setCodeContext] = useState([]);
  const [fixSuggestion, setFixSuggestion] = useState(null);
  const [highlightedEventId, setHighlightedEventId] = useState(null);
  const [confirmedCandId, setConfirmedCandId] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [streamConnected, setStreamConnected] = useState(false);

  // Interactive AI Q&A
  const [chatHistory, setChatHistory] = useState([]);
  const [aiQuestion, setAiQuestion] = useState("");
  const [askingAi, setAskingAi] = useState(false);

  // AI Log / File Input Bar
  const fileInputRef = useRef(null);
  const [rawLogInput, setRawLogInput] = useState("");
  const [dragging, setDragging] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  // System Map & Logs
  const [explorerEvents, setExplorerEvents] = useState([]);
  const [expSearch, setExpSearch] = useState("");
  const [expSeverity, setExpSeverity] = useState("");
  const [selectedGraphSvc, setSelectedGraphSvc] = useState(null);
  const [alerts, setAlerts] = useState([]);

  // Settings & Evaluation
  const [evalMetrics, setEvalMetrics] = useState(null);
  const [runningEval, setRunningEval] = useState(false);
  const [calibResult, setCalibResult] = useState(null);
  const [newWsName, setNewWsName] = useState("");
  const [newSvcName, setNewSvcName] = useState("");
  const [newSvcDeps, setNewSvcDeps] = useState("");
  const [tokens, setTokens] = useState([]);
  const [newTokenName, setNewTokenName] = useState("");
  const [createdTokenSecret, setCreatedTokenSecret] = useState("");
  const [webhooks, setWebhooks] = useState([]);
  const [newHookName, setNewHookName] = useState("");
  const [newHookUrl, setNewHookUrl] = useState("http://mock-slack.local/webhook");
  const [retentionDays, setRetentionDays] = useState(30);

  // Real Project Watcher & AI Engine Config
  const [watcherInfo, setWatcherInfo] = useState(null);
  const [showWatchForm, setShowWatchForm] = useState(false);
  const [watchProjectPath, setWatchProjectPath] = useState("");
  const [watchLogPath, setWatchLogPath] = useState("");
  const [aiConfig, setAiConfig] = useState({ configured: false, base_url: "", model: "" });
  const [aiApiKeyInput, setAiApiKeyInput] = useState("");
  const [aiBaseUrlInput, setAiBaseUrlInput] = useState("https://generativelanguage.googleapis.com/v1beta/openai");
  const [aiModelInput, setAiModelInput] = useState("gemini-2.0-flash");
  const [runnableTargets, setRunnableTargets] = useState([]);
  const [runningTargetCmd, setRunningTargetCmd] = useState("");
  const [lastRunResult, setLastRunResult] = useState(null);
  const [unifiedDiff, setUnifiedDiff] = useState(null);
  const [applyingFix, setApplyingFix] = useState(false);

  function showToast(msg) {
    setToast(msg);
  }

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 4200);
    return () => clearTimeout(t);
  }, [toast]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  async function openIncident(incId, switchToAssistant = true) {
    const [detRes, tlRes, ctxRes, fixRes, diffRes] = await Promise.all([
      fetch(`${API_BASE}/incidents/${incId}`),
      fetch(`${API_BASE}/incidents/${incId}/timeline`),
      fetch(`${API_BASE}/incidents/${incId}/code-context`),
      fetch(`${API_BASE}/incidents/${incId}/fix-suggestions`),
      fetch(`${API_BASE}/incidents/${incId}/diff`),
    ]);
    if (detRes.ok) {
      const det = await detRes.json();
      setSelectedIncident(det);
      if (det.candidates?.length) {
        setHighlightedEventId(det.candidates[0].event_id);
      }
    }
    if (tlRes.ok) setTimeline(await tlRes.json());
    if (ctxRes.ok) setCodeContext(await ctxRes.json());
    if (fixRes.ok) setFixSuggestion(await fixRes.json());
    setUnifiedDiff(diffRes.ok ? await diffRes.json() : null);
    setChatHistory([]);
    setConfirmedCandId(null);
    if (switchToAssistant) setView("assistant");
  }

  async function loadWorkspaceData(wsId, autoOpenLatest = false) {
    const [wsRes, incRes, tokRes, hookRes, alertRes, anaRes, evRes, watchRes, aiRes, tgtRes] = await Promise.all([
      fetch(`${API_BASE}/workspaces/${wsId}`),
      fetch(`${API_BASE}/incidents?workspace_id=${wsId}`),
      fetch(`${API_BASE}/workspaces/${wsId}/tokens`),
      fetch(`${API_BASE}/workspaces/${wsId}/webhooks`),
      fetch(`${API_BASE}/workspaces/${wsId}/alerts`),
      fetch(`${API_BASE}/workspaces/${wsId}/analytics`),
      fetch(`${API_BASE}/workspaces/${wsId}/events?limit=200`),
      fetch(`${API_BASE}/workspaces/${wsId}/watcher`),
      fetch(`${API_BASE}/workspaces/${wsId}/ai-config`),
      fetch(`${API_BASE}/workspaces/${wsId}/runner/targets`),
    ]);
    if (wsRes.ok) setWorkspace(await wsRes.json());
    if (tokRes.ok) setTokens(await tokRes.json());
    if (hookRes.ok) setWebhooks(await hookRes.json());
    if (alertRes.ok) setAlerts(await alertRes.json());
    if (anaRes.ok) setAnalytics(await anaRes.json());
    if (evRes.ok) setExplorerEvents(await evRes.json());
    if (tgtRes.ok) setRunnableTargets(await tgtRes.json());
    if (watchRes.ok) {
      const w = await watchRes.json();
      setWatcherInfo(w);
      if (w.project_path && !watchProjectPath) setWatchProjectPath(w.project_path);
      if (w.log_file_path && !watchLogPath) setWatchLogPath(w.log_file_path);
    }
    if (aiRes.ok) {
      const ac = await aiRes.json();
      setAiConfig(ac);
      if (ac.base_url) setAiBaseUrlInput(ac.base_url);
      if (ac.model) setAiModelInput(ac.model);
    }
    if (incRes.ok) {
      const list = await incRes.json();
      setIncidents(list);
      if (autoOpenLatest && list.length > 0) {
        await openIncident(list[0].id, false);
      }
    }
  }

  useEffect(() => {
    fetch(`${API_BASE}/workspaces`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setWorkspaces);
  }, []);

  useEffect(() => {
    setSelectedIncident(null);
    loadWorkspaceData(activeWsId, true);

    const es = new EventSource(`${API_BASE}/workspaces/${activeWsId}/stream`);
    es.addEventListener("connected", () => setStreamConnected(true));
    es.addEventListener("incident_created", (evt) => {
      try {
        const data = JSON.parse(evt.data);
        showToast(`AI detected new Incident #${data.id}: ${data.title}`);
        loadWorkspaceData(activeWsId, false);
      } catch {
        // ignore
      }
    });
    es.onerror = () => setStreamConnected(false);
    return () => {
      es.close();
      setStreamConnected(false);
    };
  }, [activeWsId]);

  async function handleFileAnalyze(pickedFile) {
    if (!pickedFile) return;
    setAnalyzing(true);
    try {
      const form = new FormData();
      form.append("file", pickedFile);
      form.append("workspace_id", String(activeWsId));
      const res = await fetch(`${API_BASE}/uploads`, { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      await loadWorkspaceData(activeWsId, true);
      showToast(`Analyzed ${pickedFile.name} (${data.incidents_created} incident found)`);
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleAnalyzePastedLogs(e) {
    e?.preventDefault();
    if (!rawLogInput.trim()) return;
    setAnalyzing(true);
    try {
      const res = await fetch(`${API_BASE}/uploads/raw`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workspace_id: activeWsId, filename: "ai_input.log", content: rawLogInput }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Analysis failed");
      setRawLogInput("");
      await loadWorkspaceData(activeWsId, true);
      showToast(
        data.incidents_created
          ? `AI diagnosed ${data.incidents_created} new incident(s)`
          : `Parsed ${data.parsed_count} clean log line(s) — no errors found`
      );
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleSimulateCascade() {
    setAnalyzing(true);
    try {
      const res = await fetch(`${API_BASE}/demo/simulate?workspace_id=${activeWsId}`, { method: "POST" });
      if (res.ok) {
        const data = await res.json();
        await loadWorkspaceData(activeWsId, false);
        if (data.incident_ids?.length) await openIncident(data.incident_ids[0], true);
        showToast("Simulated 3-service failure cascade & diagnosed root cause");
      }
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleRunJavaDemo() {
    setAnalyzing(true);
    try {
      const res = await fetch(`${API_BASE}/demo/run-java?workspace_id=${activeWsId}`, { method: "POST" });
      if (res.ok) {
        await loadWorkspaceData(activeWsId, true);
        setView("assistant");
        showToast("Executed real JVM OrderServiceDemo.java & diagnosed root cause");
      }
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleSendSampleOtel() {
    setAnalyzing(true);
    try {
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
        await loadWorkspaceData(activeWsId, true);
        showToast("Ingested OpenTelemetry OTLP trace & diagnosed root cause");
      }
    } finally {
      setAnalyzing(false);
    }
  }

  async function askAi(questionText) {
    if (!selectedIncident || !questionText.trim()) return;
    const q = questionText.trim();
    setChatHistory((prev) => [...prev, { role: "user", text: q }]);
    setAiQuestion("");
    setAskingAi(true);
    try {
      const res = await fetch(`${API_BASE}/incidents/${selectedIncident.id}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (res.ok) {
        const data = await res.json();
        setChatHistory((prev) => [
          ...prev,
          { role: "ai", text: data.answer, cited: data.cited_event_ids || [] },
        ]);
      }
    } finally {
      setAskingAi(false);
    }
  }

  async function handleStatusChange(incId, newStatus) {
    const res = await fetch(`${API_BASE}/incidents/${incId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: newStatus }),
    });
    if (res.ok) {
      if (selectedIncident?.id === incId) {
        setSelectedIncident({ ...selectedIncident, status: newStatus });
      }
      await loadWorkspaceData(activeWsId, false);
      showToast(`Incident marked as "${newStatus}"`);
    }
  }

  async function handleDeleteIncident(e, incId) {
    e.stopPropagation();
    const res = await fetch(`${API_BASE}/incidents/${incId}`, { method: "DELETE" });
    if (res.ok) {
      if (selectedIncident?.id === incId) setSelectedIncident(null);
      await loadWorkspaceData(activeWsId, false);
      showToast(`Deleted Incident #${incId}`);
    }
  }

  async function submitFeedback(candId) {
    if (!selectedIncident) return;
    const res = await fetch(`${API_BASE}/incidents/${selectedIncident.id}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        candidate_id: candId,
        rating: 5,
        confirmed_cause: true,
        comment: "Confirmed via TraceWise AI Assistant",
      }),
    });
    if (res.ok) {
      setConfirmedCandId(candId);
      await fetch(`${API_BASE}/workspaces/${activeWsId}/calibrate`, { method: "POST" });
      showToast("Root cause confirmed & AI scoring weights auto-calibrated!");
    }
  }

  async function handleRunEval() {
    setRunningEval(true);
    try {
      const res = await fetch(`${API_BASE}/evaluation/run`);
      if (res.ok) setEvalMetrics(await res.json());
    } finally {
      setRunningEval(false);
    }
  }

  async function handleCalibrate() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/calibrate`, { method: "POST" });
    if (res.ok) {
      setCalibResult(await res.json());
      await loadWorkspaceData(activeWsId, false);
      showToast("Scoring weights calibrated");
    }
  }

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
      const listRes = await fetch(`${API_BASE}/workspaces`);
      if (listRes.ok) setWorkspaces(await listRes.json());
      setActiveWsId(ws.id);
    }
  }

  async function handleAddService(e) {
    e.preventDefault();
    if (!newSvcName.trim() || !workspace) return;
    const deps = newSvcDeps.split(",").map((s) => s.trim()).filter(Boolean);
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
      showToast("Service dependency saved");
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
      await loadWorkspaceData(activeWsId, false);
    }
  }

  async function handleRevokeToken(tokenId) {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/tokens/${tokenId}`, { method: "DELETE" });
    if (res.ok) await loadWorkspaceData(activeWsId, false);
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
      await loadWorkspaceData(activeWsId, false);
      showToast("Webhook saved");
    }
  }

  async function handlePurgeLogs() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/retention/purge?days=${retentionDays}`, {
      method: "POST",
    });
    if (res.ok) {
      const d = await res.json();
      await loadWorkspaceData(activeWsId, false);
      showToast(`Purged ${d.deleted_events} old event(s)`);
    }
  }

  async function handleSaveWatcher(e) {
    e?.preventDefault();
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/watcher`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project_path: watchProjectPath.trim(),
        log_file_path: watchLogPath.trim(),
        is_active: true,
      }),
    });
    if (res.ok) {
      const w = await res.json();
      setWatcherInfo(w);
      setShowWatchForm(false);
      await loadWorkspaceData(activeWsId, true);
      showToast(w.last_error ? `Watcher warning: ${w.last_error}` : "Live project watcher active!");
    }
  }

  async function handleScanWatcherNow() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/watcher/scan`, { method: "POST" });
    if (res.ok) {
      const d = await res.json();
      await loadWorkspaceData(activeWsId, d.incidents_created > 0);
      showToast(`Scanned logs: ${d.new_events} new event(s), ${d.incidents_created} incident(s)`);
    }
  }

  async function handleStopWatcher() {
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/watcher`, { method: "DELETE" });
    if (res.ok) {
      await loadWorkspaceData(activeWsId, false);
      showToast("Live project watcher paused");
    }
  }

  async function handleRunTarget(command) {
    setRunningTargetCmd(command);
    setLastRunResult(null);
    try {
      const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/runner/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command }),
      });
      const d = await res.json();
      if (!res.ok) {
        showToast(d.detail || "Failed to execute target");
        return;
      }
      setLastRunResult(d);
      await loadWorkspaceData(activeWsId, false);
      if (d.incident_ids?.length > 0) {
        await openIncident(d.incident_ids[0], true);
        showToast(`Caught bug & diagnosed Incident #${d.incident_ids[0]}`);
      } else if (d.exit_code === 0) {
        showToast(`Ran cleanly (exit 0) — no errors detected`);
      } else {
        showToast(`Command exited with code ${d.exit_code}`);
      }
    } finally {
      setRunningTargetCmd("");
    }
  }

  async function handleApplyFix() {
    if (!selectedIncident) return;
    setApplyingFix(true);
    try {
      const res = await fetch(`${API_BASE}/incidents/${selectedIncident.id}/apply-fix`, {
        method: "POST",
      });
      const d = await res.json();
      if (!res.ok) {
        showToast(d.detail || "Failed to apply fix");
        return;
      }
      if (d.applied) {
        await openIncident(selectedIncident.id, false);
        showToast(d.message);
      } else {
        showToast(d.message || "Automatic patch unavailable for this pattern");
      }
    } finally {
      setApplyingFix(false);
    }
  }

  function handleDownloadPatch() {
    if (!unifiedDiff?.diff_text) return;
    const blob = new Blob([unifiedDiff.diff_text], { type: "text/x-patch;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `tracewise-incident-${selectedIncident?.id || "fix"}.patch`;
    a.click();
    URL.revokeObjectURL(url);
    showToast("Downloaded unified .patch file");
  }

  async function handleSaveAiConfig(e) {
    e.preventDefault();
    const res = await fetch(`${API_BASE}/workspaces/${activeWsId}/ai-config`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        api_key: aiApiKeyInput,
        base_url: aiBaseUrlInput,
        model: aiModelInput,
      }),
    });
    if (res.ok) {
      const d = await res.json();
      setAiConfig(d);
      setAiApiKeyInput("");
      showToast(d.configured ? `Connected LLM (${d.model})` : "Switched to offline code-aware mode");
    }
  }

  const topCandidate = selectedIncident?.candidates?.[0] || null;
  const highlightedEvent = timeline.find((e) => e.id === highlightedEventId);
  const incidentServices = new Set(timeline.map((e) => e.service_name));
  const graph = computeGraphLayout(workspace?.services || []);

  const filteredIncidents = incidents.filter(
    (i) => !incSearch || i.title.toLowerCase().includes(incSearch.toLowerCase())
  );
  const filteredEvents = explorerEvents.filter((ev) => {
    if (expSeverity && ev.severity !== expSeverity) return false;
    if (expSearch && !ev.raw_line.toLowerCase().includes(expSearch.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand-row">
          <div className="brand">
            <span className="brand-logo">T</span>
            Trace<span className="accent">Wise</span>
          </div>
          <button
            className="btn btn-ghost"
            style={{ padding: "4px 9px", fontSize: 11.5 }}
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </div>

        <div className="status-pill">
          <span className={`dot ${streamConnected ? "dot-live" : "dot-off"}`} />
          <span>{streamConnected ? "AI Live Monitor Active" : "Connecting..."}</span>
        </div>

        <button className={`nav-btn ${view === "assistant" ? "active" : ""}`} onClick={() => setView("assistant")}>
          <span className="nav-btn-left">
            <Icon name="sparkles" /> AI Assistant
          </span>
        </button>

        <button className={`nav-btn ${view === "incidents" ? "active" : ""}`} onClick={() => setView("incidents")}>
          <span className="nav-btn-left">
            <Icon name="incidents" /> All Incidents
          </span>
          <span className="nav-pill">{incidents.length}</span>
        </button>

        <button className={`nav-btn ${view === "system" ? "active" : ""}`} onClick={() => setView("system")}>
          <span className="nav-btn-left">
            <Icon name="map" /> System Map &amp; Logs
          </span>
        </button>

        <button className={`nav-btn ${view === "settings" ? "active" : ""}`} onClick={() => setView("settings")}>
          <span className="nav-btn-left">
            <Icon name="settings" /> Settings &amp; Accuracy
          </span>
        </button>

        <div className="sidebar-footer">
          <label style={{ fontSize: 11, color: "var(--muted)" }}>Workspace</label>
          <select value={activeWsId} onChange={(e) => setActiveWsId(Number(e.target.value))}>
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                #{ws.id} {ws.name}
              </option>
            ))}
          </select>
          <button className="btn" onClick={handleRunJavaDemo} disabled={analyzing}>
            <Icon name="play" /> {analyzing ? "Investigating..." : "Run Real Java App"}
          </button>
          <button className="btn btn-secondary" onClick={handleSimulateCascade} disabled={analyzing}>
            <Icon name="sparkles" /> Simulate Crash
          </button>
        </div>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <div className="row">
            <span className="ai-badge">
              <Icon name="sparkles" /> TraceWise AI
            </span>
            <span style={{ fontSize: 14, fontWeight: 600 }}>
              {view === "assistant" && "Automated Root-Cause Investigator"}
              {view === "incidents" && `Incidents (${incidents.length})`}
              {view === "system" && "Service Topology & Live Logs"}
              {view === "settings" && "Accuracy Benchmark & Workspace Settings"}
            </span>
          </div>
          {analytics && (
            <div className="row" style={{ fontSize: 12.5, color: "var(--muted)" }}>
              <span>
                Incidents: <strong style={{ color: "var(--text)" }}>{analytics.total_incidents}</strong>
              </span>
              <span>&middot;</span>
              <span>
                Events: <strong style={{ color: "var(--text)" }}>{analytics.total_events}</strong>
              </span>
              <span>&middot;</span>
              <span>
                Avg Confidence: <strong style={{ color: "var(--ok)" }}>{Math.round(analytics.avg_top_score * 100)}%</strong>
              </span>
            </div>
          )}
        </header>

        <main className="main">
          {view === "assistant" && (
            <>
              {/* Live Real-Project Watcher Bar */}
              <div className="ai-card" style={{ padding: "14px 18px", marginBottom: 14 }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="row">
                    <span className={`dot ${watcherInfo?.is_active && (watcherInfo?.project_path || watcherInfo?.log_file_path) ? "dot-live" : "dot-off"}`} />
                    <div>
                      <strong style={{ fontSize: 13.5 }}>
                        {watcherInfo?.is_active && (watcherInfo?.project_path || watcherInfo?.log_file_path)
                          ? `Watching Project: ${watcherInfo.log_file_path || watcherInfo.project_path}`
                          : "Connect Your Real Project Folder"}
                      </strong>
                      <div style={{ fontSize: 12, color: "var(--muted)" }}>
                        {watcherInfo?.is_active && (watcherInfo?.project_path || watcherInfo?.log_file_path)
                          ? `Auto-tailing live errors (${watcherInfo.events_ingested} ingested) · ${watcherInfo.last_error || "Healthy"}`
                          : "Point TraceWise at your local VS Code / IntelliJ folder to auto-catch terminal errors & inspect your real source code."}
                      </div>
                    </div>
                  </div>
                  <div className="row">
                    {watcherInfo?.is_active && (watcherInfo?.project_path || watcherInfo?.log_file_path) && (
                      <>
                        <button className="btn btn-secondary" style={{ padding: "6px 11px", fontSize: 12 }} onClick={handleScanWatcherNow}>
                          Scan Now
                        </button>
                        <button className="btn btn-ghost" style={{ padding: "6px 11px", fontSize: 12 }} onClick={handleStopWatcher}>
                          Pause
                        </button>
                      </>
                    )}
                    <button className="btn btn-secondary" style={{ padding: "6px 11px", fontSize: 12 }} onClick={() => setShowWatchForm(!showWatchForm)}>
                      {showWatchForm ? "Close" : watcherInfo?.project_path ? "Change Path" : "Connect Folder"}
                    </button>
                  </div>
                </div>

                {showWatchForm && (
                  <form onSubmit={handleSaveWatcher} style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
                    <div className="grid-2">
                      <div>
                        <label style={{ fontSize: 11.5, color: "var(--muted)", display: "block", marginBottom: 4 }}>
                          Local Project Folder (for real source-code fixes)
                        </label>
                        <input
                          type="text"
                          style={{ width: "100%" }}
                          placeholder="e.g. C:\\Users\\saran\\my-java-or-python-app"
                          value={watchProjectPath}
                          onChange={(e) => setWatchProjectPath(e.target.value)}
                        />
                      </div>
                      <div>
                        <label style={{ fontSize: 11.5, color: "var(--muted)", display: "block", marginBottom: 4 }}>
                          Log File Path (optional — auto-detects *.log if blank)
                        </label>
                        <input
                          type="text"
                          style={{ width: "100%" }}
                          placeholder="e.g. C:\\Users\\saran\\my-app\\app.log"
                          value={watchLogPath}
                          onChange={(e) => setWatchLogPath(e.target.value)}
                        />
                      </div>
                    </div>
                    {watcherInfo?.discovered_logs?.length > 0 && (
                      <div className="row" style={{ marginTop: 8 }}>
                        <span style={{ fontSize: 11.5, color: "var(--muted)" }}>Detected logs:</span>
                        {watcherInfo.discovered_logs.map((lp) => (
                          <button type="button" key={lp} className="chip" onClick={() => setWatchLogPath(lp)}>
                            {lp}
                          </button>
                        ))}
                      </div>
                    )}
                    <div className="row" style={{ marginTop: 10 }}>
                      <button className="btn" type="submit">Start Live Watch</button>
                    </div>
                  </form>
                )}

                {runnableTargets.length > 0 && (
                  <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--border)" }}>
                    <div className="row">
                      <span style={{ fontSize: 11.5, color: "var(--muted)", fontWeight: 600 }}>
                        Run &amp; Catch Bugs:
                      </span>
                      {runnableTargets.map((t) => (
                        <button
                          key={t.command}
                          type="button"
                          className="chip"
                          disabled={Boolean(runningTargetCmd)}
                          title={`${t.command} (${t.rel_path})`}
                          onClick={() => handleRunTarget(t.command)}
                        >
                          {runningTargetCmd === t.command ? "Running..." : `▶ ${t.label}`}
                        </button>
                      ))}
                    </div>
                    {lastRunResult && (
                      <div className="diff-run-summary">
                        <span className={`badge ${lastRunResult.exit_code === 0 ? "badge-ok" : "badge-error"}`}>
                          exit {lastRunResult.exit_code}{lastRunResult.timed_out ? " (timeout)" : ""}
                        </span>
                        <span className="mono">{lastRunResult.command}</span>
                        <span style={{ color: "var(--muted)" }}>
                          · {lastRunResult.incidents_created} incident(s) caught
                        </span>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Unified AI Log Drop / Paste Box */}
              <form
                className={`ai-prompt-box ${dragging ? "dragging" : ""}`}
                onSubmit={handleAnalyzePastedLogs}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  const dropped = e.dataTransfer.files?.[0];
                  if (dropped) handleFileAnalyze(dropped);
                }}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".log,.txt,.json,.out"
                  style={{ display: "none" }}
                  onChange={(e) => handleFileAnalyze(e.target.files?.[0])}
                />
                <textarea
                  rows={2}
                  className="ai-textarea"
                  placeholder="Paste terminal errors / Java stack trace here, or drop a .log file anywhere in this box..."
                  value={rawLogInput}
                  onChange={(e) => setRawLogInput(e.target.value)}
                />
                <div className="row" style={{ justifyContent: "space-between", marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--border)" }}>
                  <div className="row">
                    <button type="button" className="chip" onClick={() => fileInputRef.current?.click()}>
                      <Icon name="upload" /> Upload .log / .json
                    </button>
                    <button type="button" className="chip" onClick={handleRunJavaDemo} disabled={analyzing}>
                      Run Java Bug Demo
                    </button>
                    <button type="button" className="chip" onClick={handleSimulateCascade} disabled={analyzing}>
                      Simulate 3-Service Crash
                    </button>
                    <button type="button" className="chip" onClick={handleSendSampleOtel} disabled={analyzing}>
                      Send OpenTelemetry Trace
                    </button>
                  </div>
                  <button className="btn" type="submit" disabled={!rawLogInput.trim() || analyzing}>
                    <Icon name="sparkles" /> {analyzing ? "Analyzing..." : "Diagnose Logs"}
                  </button>
                </div>
              </form>

              {!selectedIncident ? (
                <div className="ai-hero-card" style={{ textAlign: "center", padding: "42px 24px" }}>
                  <span className="ai-badge" style={{ marginBottom: 12 }}>
                    <Icon name="sparkles" /> Ready to Investigate
                  </span>
                  <h2 style={{ margin: "6px 0 8px", fontSize: 22 }}>
                    Find the Exact Root Cause in Seconds
                  </h2>
                  <p style={{ color: "var(--muted)", maxWidth: 560, margin: "0 auto 20px", fontSize: 14 }}>
                    Paste your error logs above or click <strong>Run Real Java App</strong> on the left. TraceWise automatically parses logs, links cascading microservice failures, locates the buggy line of code, and writes the fix.
                  </p>
                  <div className="row" style={{ justifyContent: "center" }}>
                    <button className="btn" onClick={handleRunJavaDemo} disabled={analyzing}>
                      <Icon name="play" /> Auto-Run Java Microservice Demo
                    </button>
                    <button className="btn btn-secondary" onClick={handleSimulateCascade} disabled={analyzing}>
                      Simulate Multi-Service Cascade
                    </button>
                  </div>
                </div>
              ) : (
                <>
                  {/* Main AI Diagnosis Hero Card */}
                  <div className="ai-hero-card">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                      <div className="row">
                        <span className="ai-badge">
                          <Icon name="sparkles" /> AI Root-Cause Diagnosis
                        </span>
                        <SeverityBadge severity={selectedIncident.severity} />
                        <StatusBadge status={selectedIncident.status} />
                      </div>
                      <div className="row">
                        <select
                          value={selectedIncident.status}
                          onChange={(e) => handleStatusChange(selectedIncident.id, e.target.value)}
                        >
                          <option value="analysed">Analysed</option>
                          <option value="investigating">Investigating</option>
                          <option value="resolved">Resolved</option>
                          <option value="ignored">Ignored</option>
                        </select>
                        <a
                          className="btn btn-secondary"
                          style={{ textDecoration: "none" }}
                          href={`${API_BASE}/incidents/${selectedIncident.id}/report.md`}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Postmortem (.md)
                        </a>
                      </div>
                    </div>

                    <h2 style={{ margin: "4px 0 8px", fontSize: 21 }}>
                      #{selectedIncident.id}: {topCandidate ? `${topCandidate.service} caused ${topCandidate.candidate_cause}` : selectedIncident.title}
                    </h2>

                    {selectedIncident.report && (
                      <p style={{ margin: "0 0 14px", lineHeight: 1.6, fontSize: 14 }}>
                        {selectedIncident.report.summary}
                      </p>
                    )}

                    {/* Clean Visual Cascade Flow */}
                    <div className="row" style={{ marginBottom: 14 }}>
                      <span style={{ fontSize: 12, color: "var(--muted)", fontWeight: 600 }}>Failure Flow:</span>
                      <span className="badge badge-error">
                        {fixSuggestion?.root_service || selectedIncident.primary_service} (Started Here)
                      </span>
                      {(fixSuggestion?.blast_radius_services || []).map((svc) => (
                        <span key={svc} className="row" style={{ gap: 6 }}>
                          <span style={{ color: "var(--muted)" }}>&rarr;</span>
                          <span className="badge badge-warn">{svc}</span>
                        </span>
                      ))}
                    </div>

                    {topCandidate && (
                      <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
                        <div style={{ flex: 1, minWidth: 220 }}>
                          <div className="row" style={{ justifyContent: "space-between", fontSize: 12 }}>
                            <span style={{ color: "var(--muted)" }}>AI Root-Cause Confidence</span>
                            <strong>{Math.round(topCandidate.score * 100)}%</strong>
                          </div>
                          <div className="score-bar-track">
                            <div
                              className="score-bar-fill"
                              style={{ width: `${Math.min(100, Math.round(topCandidate.score * 100))}%` }}
                            />
                          </div>
                        </div>
                        <button
                          className={`btn ${confirmedCandId === topCandidate.id ? "btn-success" : "btn-secondary"}`}
                          onClick={() => submitFeedback(topCandidate.id)}
                        >
                          {confirmedCandId === topCandidate.id ? "Confirmed Root Cause" : "Confirm Root Cause"}
                        </button>
                      </div>
                    )}
                  </div>

                  {/* AI Recommended Fix + Interactive AI Q&A side-by-side */}
                  <div className="grid-2">
                    {fixSuggestion && (
                      <div className="ai-card">
                        <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                          <h3 style={{ margin: 0 }}>AI Recommended Fix</h3>
                          <button
                            className="btn btn-secondary"
                            style={{ padding: "5px 10px", fontSize: 12 }}
                            onClick={() => {
                              navigator.clipboard?.writeText(fixSuggestion.suggested_patch);
                              showToast("Copied fix patch to clipboard");
                            }}
                          >
                            <Icon name="copy" /> Copy Fix
                          </button>
                        </div>
                        <p style={{ margin: "0 0 10px", fontSize: 13.5, color: "var(--muted)" }}>
                          {renderInlineTokens(fixSuggestion.likely_cause)}
                        </p>
                        <div className="code-block" style={{ padding: 12, fontFamily: "monospace", fontSize: 12, whiteSpace: "pre-wrap" }}>
                          {fixSuggestion.suggested_patch}
                        </div>
                        {unifiedDiff?.diff_text && (
                          <div style={{ marginTop: 12 }}>
                            <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                              <span style={{ fontSize: 12, fontWeight: 600, color: "var(--accent-2)" }}>
                                Unified Diff ({unifiedDiff.file_path}:{unifiedDiff.target_line})
                              </span>
                              <div className="row">
                                <button
                                  type="button"
                                  className="btn btn-secondary"
                                  style={{ padding: "4px 10px", fontSize: 11.5 }}
                                  onClick={handleDownloadPatch}
                                >
                                  Download .patch
                                </button>
                                {unifiedDiff.can_apply && (
                                  <button
                                    type="button"
                                    className="btn btn-success"
                                    style={{ padding: "4px 10px", fontSize: 11.5 }}
                                    disabled={applyingFix}
                                    onClick={handleApplyFix}
                                  >
                                    {applyingFix ? "Applying..." : "Apply Fix Safely (.bak)"}
                                  </button>
                                )}
                              </div>
                            </div>
                            <div className="diff-view">
                              {unifiedDiff.diff_text.split("\n").map((ln, idx) => {
                                let cls = "diff-line";
                                if (ln.startsWith("+++") || ln.startsWith("---") || ln.startsWith("@@")) {
                                  cls += " diff-line-hunk";
                                } else if (ln.startsWith("+")) {
                                  cls += " diff-line-add";
                                } else if (ln.startsWith("-")) {
                                  cls += " diff-line-del";
                                }
                                return (
                                  <div key={idx} className={cls}>
                                    {ln || " "}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )}
                        <ul style={{ margin: "12px 0 0", paddingLeft: 18, fontSize: 13, color: "var(--muted)" }}>
                          {fixSuggestion.verification_steps.map((s, i) => (
                            <li key={i} style={{ marginBottom: 4 }}>{renderInlineTokens(s)}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Interactive Ask TraceWise AI */}
                    <div className="ai-card" style={{ display: "flex", flexDirection: "column" }}>
                      <h3 style={{ margin: "0 0 6px" }}>Ask TraceWise AI</h3>
                      <p style={{ margin: "0 0 10px", fontSize: 12.5, color: "var(--muted)" }}>
                        Ask a question about this incident — answers are strictly grounded in log evidence.
                      </p>
                      <div className="row" style={{ marginBottom: 10 }}>
                        {[
                          "Why is this the root cause?",
                          "Which file and line broke?",
                          "What happened step by step?",
                          "How do I fix this?",
                        ].map((q) => (
                          <button key={q} className="chip" onClick={() => askAi(q)}>
                            {q}
                          </button>
                        ))}
                      </div>

                      <div className="chat-thread" style={{ flex: 1 }}>
                        {chatHistory.map((m, idx) => (
                          <div key={idx} className={`chat-bubble ${m.role === "user" ? "chat-user" : "chat-ai"}`}>
                            <div>{m.role === "ai" ? renderAiMessage(m.text) : m.text}</div>
                            {m.cited?.length > 0 && (
                              <div className="row" style={{ marginTop: 8 }}>
                                {m.cited.map((eid) => (
                                  <button
                                    key={eid}
                                    className="chip"
                                    style={{ padding: "2px 8px", fontSize: 11 }}
                                    onClick={() => {
                                      setHighlightedEventId(eid);
                                      setShowDeepEvidence(true);
                                    }}
                                  >
                                    Inspect Event #{eid}
                                  </button>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                        {askingAi && <div className="chat-bubble chat-ai">Thinking with incident evidence...</div>}
                      </div>

                      <form
                        className="row"
                        style={{ marginTop: 12 }}
                        onSubmit={(e) => {
                          e.preventDefault();
                          askAi(aiQuestion);
                        }}
                      >
                        <input
                          type="text"
                          style={{ flex: 1 }}
                          placeholder="Ask anything about this failure..."
                          value={aiQuestion}
                          onChange={(e) => setAiQuestion(e.target.value)}
                        />
                        <button className="btn" type="submit" disabled={!aiQuestion.trim() || askingAi}>
                          <Icon name="send" /> Ask
                        </button>
                      </form>
                    </div>
                  </div>

                  {/* Collapsible Deep Technical Evidence */}
                  <div className="ai-card">
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <div>
                        <strong>Technical Evidence, Timeline &amp; Source Code</strong>
                        <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                          {timeline.length} correlated log events &middot; {codeContext.length} source snippet(s) &middot; {selectedIncident.candidates.length} ranked candidate(s)
                        </div>
                      </div>
                      <button className="btn btn-secondary" onClick={() => setShowDeepEvidence(!showDeepEvidence)}>
                        {showDeepEvidence ? "Hide Technical Details" : "Inspect Logs & Code"}
                      </button>
                    </div>

                    {showDeepEvidence && (
                      <div style={{ marginTop: 16 }}>
                        {highlightedEvent && (
                          <div style={{ marginBottom: 16 }}>
                            <div style={{ fontSize: 12.5, fontWeight: 600, marginBottom: 4 }}>
                              Highlighted Log Line (Event #{highlightedEvent.id}, Line {highlightedEvent.line_number})
                            </div>
                            <div className="code-block" style={{ padding: 10, fontFamily: "monospace", fontSize: 12.5 }}>
                              {highlightedEvent.raw_line}
                            </div>
                          </div>
                        )}

                        {codeContext.map((ctx) => (
                          <div key={ctx.file_ref} style={{ marginBottom: 16 }}>
                            <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                              Source File: <span className="mono">{ctx.resolved_path}:{ctx.target_line}</span>
                            </div>
                            <div className="code-block">
                              {ctx.snippet.map((ln) => (
                                <div key={ln.line_number} className={`code-line ${ln.is_target ? "target" : ""}`}>
                                  <span className="code-ln">{ln.line_number}</span>
                                  <span>{ln.content}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}

                        <table>
                          <thead>
                            <tr>
                              <th>Line</th>
                              <th>Severity</th>
                              <th>Service</th>
                              <th>Message</th>
                            </tr>
                          </thead>
                          <tbody>
                            {timeline.map((ev) => (
                              <tr
                                key={ev.id}
                                style={ev.id === highlightedEventId ? { background: "var(--accent-soft)" } : undefined}
                              >
                                <td>{ev.line_number}</td>
                                <td><SeverityBadge severity={ev.severity} /></td>
                                <td className="mono">{ev.service_name}</td>
                                <td className="mono">{ev.message}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </>
              )}
            </>
          )}

          {view === "incidents" && (
            <div className="ai-card">
              <div className="row" style={{ justifyContent: "space-between", marginBottom: 16 }}>
                <h2 style={{ margin: 0 }}>All Incidents</h2>
                <input
                  type="text"
                  placeholder="Search incidents..."
                  value={incSearch}
                  onChange={(e) => setIncSearch(e.target.value)}
                />
              </div>
              {filteredIncidents.length === 0 ? (
                <p style={{ color: "var(--muted)" }}>
                  No incidents yet. Go to <strong>AI Assistant</strong> to analyze logs or run a demo.
                </p>
              ) : (
                filteredIncidents.map((inc) => (
                  <div key={inc.id} className="incident-card" onClick={() => openIncident(inc.id, true)}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <div className="row">
                        <SeverityBadge severity={inc.severity} />
                        <strong>#{inc.id}: {inc.title}</strong>
                        <StatusBadge status={inc.status} />
                        {inc.has_anomaly && <span className="badge badge-warn">Spike</span>}
                      </div>
                      <div className="row">
                        <span style={{ fontSize: 12, color: "var(--muted)" }}>{inc.event_count} events</span>
                        <button className="btn btn-danger" style={{ padding: "5px 10px", fontSize: 12 }} onClick={(e) => handleDeleteIncident(e, inc.id)}>
                          Delete
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {view === "system" && (
            <>
              <div className="subtabs">
                <button className={`subtab-btn ${systemTab === "graph" ? "active" : ""}`} onClick={() => setSystemTab("graph")}>
                  Service Dependency Map
                </button>
                <button className={`subtab-btn ${systemTab === "logs" ? "active" : ""}`} onClick={() => setSystemTab("logs")}>
                  Log Stream ({explorerEvents.length})
                </button>
                <button className={`subtab-btn ${systemTab === "alerts" ? "active" : ""}`} onClick={() => setSystemTab("alerts")}>
                  Alerts ({alerts.length})
                </button>
              </div>

              {systemTab === "graph" && (
                <div className="ai-card">
                  <h2 style={{ marginTop: 0 }}>Microservice Dependency Map</h2>
                  <p style={{ color: "var(--muted)", fontSize: 13 }}>
                    Red highlights show where the current incident started and cascaded. Click any node for details.
                  </p>
                  <svg width="100%" height="280" viewBox="0 0 820 260" style={{ background: "var(--code-bg)", borderRadius: 12, border: "1px solid var(--border)" }}>
                    <defs>
                      <pattern id="dot-grid" width="20" height="20" patternUnits="userSpaceOnUse">
                        <circle cx="2" cy="2" r="1" fill="rgba(148, 163, 184, 0.2)" />
                      </pattern>
                      <marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                        <path d="M0,0 L0,6 L9,3 z" fill="#6366f1" />
                      </marker>
                      <marker id="arrow-hot" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto">
                        <path d="M0,0 L0,6 L9,3 z" fill="#f43f5e" />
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
                          stroke={isHot ? "#f43f5e" : "#6366f1"}
                          strokeWidth={isHot ? "2.5" : "1.5"}
                          markerEnd={isHot ? "url(#arrow-hot)" : "url(#arrow)"}
                        />
                      );
                    })}
                    {graph.nodes.map((node) => {
                      const isPrimary = selectedIncident?.primary_service === node.name;
                      const inIncident = incidentServices.has(node.name);
                      const isSel = selectedGraphSvc === node.name;
                      return (
                        <g key={node.name} style={{ cursor: "pointer" }} onClick={() => setSelectedGraphSvc(node.name)}>
                          <rect
                            x={node.x - 68}
                            y={node.y - 22}
                            width="136"
                            height="44"
                            rx="10"
                            fill={isPrimary ? "rgba(244, 63, 94, 0.28)" : inIncident ? "rgba(245, 158, 11, 0.18)" : "#161f35"}
                            stroke={isSel ? "#10b981" : isPrimary ? "#f43f5e" : inIncident ? "#f59e0b" : "#6366f1"}
                            strokeWidth={isSel ? "3" : "2"}
                          />
                          <text x={node.x} y={node.y + 5} textAnchor="middle" fill="#fff" fontSize="12.5" fontWeight="600">
                            {node.name}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                  {selectedGraphSvc && (
                    <div style={{ marginTop: 12, padding: 12, borderRadius: 10, background: "var(--panel-2)", border: "1px solid var(--border)" }}>
                      <strong className="mono">{selectedGraphSvc}</strong> &mdash; Depends on:{" "}
                      <span className="mono">
                        {(workspace?.services.find((s) => s.service_name === selectedGraphSvc)?.depends_on || []).join(", ") || "none"}
                      </span>
                    </div>
                  )}
                </div>
              )}

              {systemTab === "logs" && (
                <div className="ai-card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                    <h2 style={{ margin: 0 }}>Workspace Log Stream</h2>
                    <div className="row">
                      <input type="text" placeholder="Filter logs..." value={expSearch} onChange={(e) => setExpSearch(e.target.value)} />
                      <select value={expSeverity} onChange={(e) => setExpSeverity(e.target.value)}>
                        <option value="">All Levels</option>
                        <option value="INFO">INFO</option>
                        <option value="WARN">WARN</option>
                        <option value="ERROR">ERROR</option>
                      </select>
                    </div>
                  </div>
                  <table>
                    <thead>
                      <tr>
                        <th>Line</th>
                        <th>Level</th>
                        <th>Service</th>
                        <th>Flags</th>
                        <th>Raw Line</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredEvents.map((ev) => (
                        <tr key={ev.id}>
                          <td>{ev.line_number}</td>
                          <td><SeverityBadge severity={ev.severity} /></td>
                          <td className="mono">{ev.service_name}</td>
                          <td>
                            {ev.was_redacted && <span className="badge badge-warn">REDACTED</span>}{" "}
                            {ev.is_malformed && <span className="badge badge-error">MALFORMED</span>}
                          </td>
                          <td className="mono">{ev.raw_line}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {systemTab === "alerts" && (
                <div className="ai-card">
                  <h2 style={{ marginTop: 0 }}>Automated Incident Alerts</h2>
                  {alerts.length === 0 ? (
                    <p style={{ color: "var(--muted)" }}>No alerts triggered yet. Add a webhook in Settings to notify Slack/Teams.</p>
                  ) : (
                    <table>
                      <thead>
                        <tr>
                          <th>Webhook</th>
                          <th>Incident</th>
                          <th>Status</th>
                          <th>Summary</th>
                        </tr>
                      </thead>
                      <tbody>
                        {alerts.map((a) => (
                          <tr key={a.id}>
                            <td>{a.webhook_name}</td>
                            <td>#{a.incident_id}</td>
                            <td><span className="badge badge-info">{a.status}</span></td>
                            <td className="mono">{a.payload_json?.text}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              )}
            </>
          )}

          {view === "settings" && (
            <>
              <div className="subtabs">
                <button className={`subtab-btn ${settingsTab === "accuracy" ? "active" : ""}`} onClick={() => setSettingsTab("accuracy")}>
                  Accuracy &amp; AI Calibration
                </button>
                <button className={`subtab-btn ${settingsTab === "services" ? "active" : ""}`} onClick={() => setSettingsTab("services")}>
                  Workspaces &amp; Services
                </button>
                <button className={`subtab-btn ${settingsTab === "security" ? "active" : ""}`} onClick={() => setSettingsTab("security")}>
                  Tokens, Webhooks &amp; Privacy
                </button>
              </div>

              {settingsTab === "accuracy" && (
                <>
                  <div className="ai-card">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                      <div>
                        <h2 style={{ margin: 0 }}>AI Model Connection (Optional LLM)</h2>
                        <p style={{ color: "var(--muted)", margin: "4px 0 0", fontSize: 13 }}>
                          Connect Google Gemini, OpenAI, or local Ollama for deep generative fixes. Works offline too via AST/code-line analysis.
                        </p>
                      </div>
                      <span className={`badge ${aiConfig.configured ? "badge-ok" : "badge-info"}`}>
                        {aiConfig.configured ? `Connected (${aiConfig.model})` : "Offline Code-Aware Mode"}
                      </span>
                    </div>
                    <div className="row" style={{ marginBottom: 10 }}>
                      <button
                        type="button"
                        className="chip"
                        onClick={() => {
                          setAiBaseUrlInput("https://generativelanguage.googleapis.com/v1beta/openai");
                          setAiModelInput("gemini-2.0-flash");
                        }}
                      >
                        Preset: Google Gemini
                      </button>
                      <button
                        type="button"
                        className="chip"
                        onClick={() => {
                          setAiBaseUrlInput("https://api.openai.com/v1");
                          setAiModelInput("gpt-4o-mini");
                        }}
                      >
                        Preset: OpenAI
                      </button>
                      <button
                        type="button"
                        className="chip"
                        onClick={() => {
                          setAiBaseUrlInput("http://localhost:11434/v1");
                          setAiModelInput("qwen2.5-coder:7b");
                          setAiApiKeyInput("ollama");
                        }}
                      >
                        Preset: Local Ollama
                      </button>
                    </div>
                    <form onSubmit={handleSaveAiConfig} className="row">
                      <input
                        type="password"
                        placeholder="API Key (leave blank to use offline mode)"
                        style={{ flex: 1, minWidth: 200 }}
                        value={aiApiKeyInput}
                        onChange={(e) => setAiApiKeyInput(e.target.value)}
                      />
                      <input
                        type="text"
                        placeholder="Base URL"
                        style={{ flex: 1, minWidth: 220 }}
                        value={aiBaseUrlInput}
                        onChange={(e) => setAiBaseUrlInput(e.target.value)}
                      />
                      <input
                        type="text"
                        placeholder="Model"
                        value={aiModelInput}
                        onChange={(e) => setAiModelInput(e.target.value)}
                      />
                      <button className="btn" type="submit">Save AI Config</button>
                    </form>
                  </div>

                  <div className="ai-card">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 14 }}>
                      <div>
                        <h2 style={{ margin: 0 }}>30-Scenario Evaluation Benchmark</h2>
                        <p style={{ color: "var(--muted)", margin: "4px 0 0", fontSize: 13 }}>
                          Measures root-cause accuracy across 25 core + 5 unseen edge-case failure scenarios.
                        </p>
                      </div>
                      <button className="btn" onClick={handleRunEval} disabled={runningEval}>
                        {runningEval ? "Running..." : "Run 30-Scenario Benchmark"}
                      </button>
                    </div>
                    {evalMetrics && (
                      <div className="kpi-grid">
                        <div className="kpi-card">
                          <div className="kpi-label">Top-1 Accuracy</div>
                          <div className="kpi-value">{(evalMetrics.root_cause_top1_accuracy * 100).toFixed(0)}%</div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">Unseen Cases</div>
                          <div className="kpi-value">{(evalMetrics.unseen_top1_accuracy * 100).toFixed(0)}%</div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">Parsing Accuracy</div>
                          <div className="kpi-value">{(evalMetrics.parsing_accuracy * 100).toFixed(0)}%</div>
                        </div>
                        <div className="kpi-card">
                          <div className="kpi-label">Speed</div>
                          <div className="kpi-value">{evalMetrics.processing_time_ms} ms</div>
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="ai-card">
                    <div className="row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
                      <h3 style={{ margin: 0 }}>Feedback-Calibrated Scoring Weights</h3>
                      <button className="btn btn-secondary" onClick={handleCalibrate}>
                        Recalibrate Now
                      </button>
                    </div>
                    <div className="kpi-grid">
                      {Object.entries(calibResult?.weights || workspace?.scoring_weights || {}).map(([k, v]) => (
                        <div key={k} className="kpi-card">
                          <div className="kpi-label">{k}</div>
                          <div className="kpi-value" style={{ fontSize: 18 }}>{Number(v).toFixed(3)}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}

              {settingsTab === "services" && (
                <div className="grid-2">
                  <div className="ai-card">
                    <h3 style={{ marginTop: 0 }}>Create Workspace</h3>
                    <form onSubmit={handleCreateWorkspace} className="row">
                      <input type="text" style={{ flex: 1 }} placeholder="Workspace name..." value={newWsName} onChange={(e) => setNewWsName(e.target.value)} />
                      <button className="btn" type="submit">Create</button>
                    </form>
                  </div>
                  <div className="ai-card">
                    <h3 style={{ marginTop: 0 }}>Service Dependencies</h3>
                    <form onSubmit={handleAddService} className="row" style={{ marginBottom: 12 }}>
                      <input type="text" placeholder="Service" value={newSvcName} onChange={(e) => setNewSvcName(e.target.value)} />
                      <input type="text" placeholder="Depends on (comma-sep)" value={newSvcDeps} onChange={(e) => setNewSvcDeps(e.target.value)} />
                      <button className="btn" type="submit">Save</button>
                    </form>
                    {(workspace?.services || []).map((s) => (
                      <div key={s.service_name} style={{ fontSize: 13, marginBottom: 4 }}>
                        <strong className="mono">{s.service_name}</strong> &rarr;{" "}
                        <span className="mono" style={{ color: "var(--muted)" }}>{(s.depends_on || []).join(", ") || "none"}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {settingsTab === "security" && (
                <div className="grid-2">
                  <div className="ai-card">
                    <h3 style={{ marginTop: 0 }}>SDK &amp; Agent API Tokens</h3>
                    <form onSubmit={handleCreateToken} className="row" style={{ marginBottom: 10 }}>
                      <input type="text" placeholder="Token label" value={newTokenName} onChange={(e) => setNewTokenName(e.target.value)} />
                      <button className="btn" type="submit">Generate</button>
                    </form>
                    {createdTokenSecret && (
                      <div style={{ padding: 10, borderRadius: 8, background: "var(--panel-2)", marginBottom: 10, fontSize: 12 }}>
                        Copy token: <code className="mono">{createdTokenSecret}</code>
                      </div>
                    )}
                    {tokens.map((t) => (
                      <div key={t.id} className="row" style={{ justifyContent: "space-between", marginBottom: 6, fontSize: 13 }}>
                        <span>{t.name} (<code className="mono">{t.token_prefix}...</code>)</span>
                        {t.is_active ? (
                          <button className="btn btn-danger" style={{ padding: "3px 8px", fontSize: 11 }} onClick={() => handleRevokeToken(t.id)}>Revoke</button>
                        ) : (
                          <span className="badge badge-error">Revoked</span>
                        )}
                      </div>
                    ))}
                  </div>

                  <div className="ai-card">
                    <h3 style={{ marginTop: 0 }}>Webhooks &amp; Log Retention</h3>
                    <form onSubmit={handleCreateWebhook} className="row" style={{ marginBottom: 14 }}>
                      <input type="text" placeholder="Webhook name" value={newHookName} onChange={(e) => setNewHookName(e.target.value)} />
                      <input type="text" placeholder="URL" value={newHookUrl} onChange={(e) => setNewHookUrl(e.target.value)} />
                      <button className="btn" type="submit">Add</button>
                    </form>
                    {webhooks.map((w) => (
                      <div key={w.id} style={{ fontSize: 12.5, marginBottom: 6 }}>
                        <strong>{w.name}</strong>: <span className="mono">{w.target_url}</span>
                      </div>
                    ))}
                    <div className="row" style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
                      <label style={{ fontSize: 12.5 }}>Purge logs older than (days):</label>
                      <input type="number" min="0" max="3650" value={retentionDays} onChange={(e) => setRetentionDays(Number(e.target.value))} />
                      <button className="btn btn-danger" onClick={handlePurgeLogs}>Purge</button>
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </main>
      </div>

      {toast && (
        <div className="toast">
          <span>{toast}</span>
          <button className="btn btn-ghost" style={{ padding: "3px 8px", fontSize: 11 }} onClick={() => setToast("")}>
            Close
          </button>
        </div>
      )}
    </div>
  );
}
