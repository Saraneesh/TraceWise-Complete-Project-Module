# TraceWise — AI Software Bug Root-Cause Assistant

TraceWise is a full-stack log-analysis and incident root-cause investigation platform built with **Python, FastAPI, SQLAlchemy (SQLite/PostgreSQL), scikit-learn, React, and Docker**.

Instead of merely detecting that an exception occurred, TraceWise correlates logs across services, builds an incident timeline, ranks likely initiating root causes with transparent evidence, flags anomalous error spikes, and generates grounded next-step recommendations.

## Architecture & Collection Modes

1. **V1 — Manual Log Upload (`POST /api/v1/uploads`)**: Upload `.log`, `.txt`, `.json`, or `.out` files via the React UI or API.
2. **V2 — Automatic Terminal Log Watcher (`agent/log_watcher.py`)**: Tails a growing log file (e.g. `java OrderServiceDemo > app.log 2>&1`) and streams new events to `/api/v1/events`.
3. **V3 — Direct Application SDKs (`sdks/python/`, `sdks/java/`)**: Send caught exceptions directly from Python or Java `catch` blocks to `/api/v1/events`.
4. **V4 — Multi-Service Correlation**: Connects `trace_id`s and configured service dependencies (`api-gateway` $\rightarrow$ `order-service` $\rightarrow$ `payment-service` $\rightarrow$ `db-pool`).

## 4-Stage Root-Cause Analysis Pipeline

- **Stage A — Rule-based Baseline:** Timestamp normalization (UTC), secret/PII redaction, message normalization & grouping, `trace_id` linkage, and directed service dependency graph traversal.
- **Stage B — Anomaly Detection:** Fixed 1-minute window error aggregation with statistical Z-score thresholds and `IsolationForest` comparison.
- **Stage C — Transparent Candidate Scoring:** Combines Trace Linkage (`0.30`), Temporal Order (`0.20`), Dependency Direction (`0.20`), Anomaly Strength (`0.15`), and Recurrence (`0.15`) into a ranked confidence indicator with clickable supporting evidence.
- **Stage D — Grounded Explanation:** Generates summaries and recommended checks citing validated `event_id`s, while surfacing uncertainty and limitations (such as missing `trace_id`s or out-of-order timestamps).

## What's New in v5.0
- **Workspace Log Explorer (`GET /api/v1/workspaces/{id}/events`)**: Search all parsed, malformed, redacted, and out-of-order log lines with filter badges directly in the UI.
- **White-Box Signal Breakdown Matrix**: Every root-cause candidate now exposes exact per-signal point contributions (`trace_linkage`, `temporal_order`, `dependency_direction`, `anomaly_strength`, `recurrence`).
- **One-Click Real JVM Demo (`POST /api/v1/demo/run-java`)**: Executes `OrderServiceDemo.java` on the host JVM and ingests its real stdout failure chain in one click.
- **Workspace JSON Export & Dark/Light Theme Toggle**: Download full workspace analytics + incident reports (`GET /api/v1/workspaces/{id}/export.json`) and switch Dark/Light themes in the UI.

## What's New in v4.1
- **Raw Log & Stack Trace Sandbox (`POST /api/v1/uploads/raw`)**: Paste logs or stack traces directly in the browser UI for instant root-cause analysis.
- **Clickable Cited Evidence & Cascade Chain Strip**: Jump directly from `Event #id` citations to raw log lines and inspect the `root -> downstream` cascade flow.
- **1-Minute Error Timeline Chart & Incident Deletion (`DELETE /api/v1/incidents/{id}`)**: Visual error-rate timeline chart on Overview & Analytics and one-click incident cleanup.

## What's New in v4.0
- **Real-Time SSE Live Incident Stream (`GET /api/v1/workspaces/{id}/stream`)**: Automatically pushes newly detected incidents to the React UI with live toast alerts.
- **Automated Fix Suggestions & Blast-Radius Analysis (`GET /api/v1/incidents/{id}/fix-suggestions`)**: Generates concrete code/config patches, downstream cascade blast radius, and verification checklists.
- **Workspace Observability Analytics (`GET /api/v1/workspaces/{id}/analytics`)**: Tracks total incidents, resolved rate, anomaly spikes, average confidence score, and top failing services.
- **Enhanced CLI (`analyze` & `eval`)**: Run full Stage A–D root-cause investigation directly in the terminal (`python -m backend.app.cli analyze samples/sample_chain.log`).
- **Java V3 SDK Demo & GitHub Actions CI**: Includes `demo_java/OrderServiceSdkDemo.java` and `.github/workflows/ci.yml`.

## What's New in v3.0
- **Authentication & Multi-Workspace Support**: PBKDF2-SHA256 developer accounts (`/api/v1/auth/register`, `/login`, `/me`) and workspace creation/switching (`/api/v1/workspaces`).
- **OpenTelemetry (OTLP JSON & W3C `traceparent`) Ingestion**: `POST /api/v1/otel/traces` parses `resourceSpans` and correlates distributed error spans automatically.
- **Incident Lifecycle & Postmortem Export**: Update incident status (`analysed` $\rightarrow$ `investigating` $\rightarrow$ `resolved` $\rightarrow$ `ignored`) and export Markdown postmortems (`GET /api/v1/incidents/{id}/report.md`).
- **Webhook Alerting & Feedback Calibration**: Configure Slack/webhook alerts (`/webhooks`, `/alerts`) and calibrate Stage C scoring weights from confirmed developer feedback (`POST /api/v1/workspaces/{id}/calibrate`).
- **30-Scenario Evaluation Suite**: 25 core scenarios + 5 unseen edge cases (clock skew, JSON cascades, secret redaction, mixed noise).

## What's New in v2.0
- **Source Code & Git Context (`GET /api/v1/incidents/{id}/code-context`)**: Safely resolves `file:line` stack trace references to local source snippets and recent `git log` commits inside Incident Details.
- **Grounded LLM Mode (Stage D)**: Optional OpenAI-compatible explanation (`TRACEWISE_OPENAI_API_KEY`, `TRACEWISE_OPENAI_BASE_URL`) with strict `[Event #id]` validation that rejects hallucinated event references.
- **Directed SVG Service Graph**: Layered topological layout with directional arrows and highlighted failing propagation paths.
- **Workspace API Tokens & Retention Controls**: SHA-256 hashed Bearer tokens (`tw_...`), ingestion rate limiting, and privacy retention purge (`POST /api/v1/workspaces/{id}/retention/purge`).
- **One-Click Live Cascade Simulator & Evaluation Dashboard**: `POST /api/v1/demo/simulate` and `GET /api/v1/evaluation/run` integrated directly into the React UI.

## Quick Start

### 1. CLI (Parser)
```bash
python -m backend.app.cli parse samples/sample.log
```

### 2. Backend API (FastAPI)
```bash
pip install -r requirements.txt
uvicorn backend.app.main:app --reload
```
API docs: `http://127.0.0.1:8000/docs`

### 3. Frontend Dashboard (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
UI: `http://localhost:5173`

### 4. Run Tests & 25-Scenario Evaluation
```bash
pytest tests/ -v
python -m eval.run_eval
```

### 5. Java Microservice Demo
```bash
javac -d demo_java/build demo_java/OrderServiceDemo.java
java -cp demo_java/build OrderServiceDemo > demo_java/app.log
```
Upload `demo_java/app.log` in TraceWise or stream it with:
```bash
python -m agent.log_watcher demo_java/app.log --from-start
```

### 6. Docker Compose (Production-style)
```bash
docker compose up --build
```
