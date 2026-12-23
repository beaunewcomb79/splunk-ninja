# Splunk Ninja — Architecture

> Interactive version: see [architecture.html](architecture.html).

Four views of how the system fits together: **topology**, **HEC data flow**, **SSE protocol**, and **content generation**. The diagrams below are source-of-truth — if the code changes, update here first.

---

## 1. System topology

Where things run and how they connect at rest.

```mermaid
flowchart LR
  subgraph Browser["Browser"]
    UI["React SPA<br/>apps_source/Splunk_Ninja/ui-src<br/>EventSource · fetch"]
  end

  subgraph SH["Splunk Enterprise · Search Head"]
    App["Splunk_Ninja app<br/>views · lookups · saved searches · KV store"]
    Web["Splunk Web :8000<br/>serves React bundle"]
    REST["splunkd REST :8089"]
  end

  subgraph Gateway["Agent Gateway · FastAPI · Docker"]
    UIRoute["/ui/* routes<br/>interview · stream · builds · deploy"]
    Hook["/webhook/{module}<br/>drift · quality · ES · feedback"]
    Session["SessionManager<br/>in-memory · SSE replay buffer"]
    HEC["HECWriter<br/>batched async"]
    Tool["Claude tool runner<br/>Anthropic SDK"]
  end

  subgraph Claude["Anthropic"]
    API["Claude API<br/>Opus / Sonnet / Haiku"]
  end

  subgraph Ingest["Splunk Ingest Tier"]
    HWF["TA-Splunk_Ninja_hwf<br/>HEC :8088 listener"]
    IDX["TA-Splunk_Ninja_idx<br/>index=ml_analytics"]
  end

  UI -- "loads SPA" --> Web
  UI -- "POST /ui/* · SSE" --> UIRoute
  UI -. "view rendered from" .-> App

  UIRoute --> Session
  Session --> Tool
  Tool <--> API
  Tool -- "writes JSON/XML" --> App
  Tool -- "REST create/update view" --> REST
  Tool -- "HEC events" --> HEC
  HEC -- "POST /services/collector" --> HWF
  HWF --> IDX
  IDX -. "searched by" .-> App

  Hook --> Session
```

---

## 2. HEC data flow

How analytical findings and gateway telemetry land in Splunk.

```mermaid
flowchart LR
  Agent["Module agent<br/>drift · quality · ES · model"]
  HECWriter["HECWriter<br/>agent-gateway/src/splunk/hec.py<br/>batched · async"]
  HEC["HEC endpoint<br/>splunk:8088/services/collector<br/>Authorization: Splunk token"]
  HWF["TA-Splunk_Ninja_hwf<br/>[http://ninja_ml_gateway]"]
  IDX["index=ml_analytics<br/>sourcetype=ninja:*"]
  Dash["Splunk_Ninja dashboards<br/>saved searches · alerts"]

  Agent -- "send_finding · send_event" --> HECWriter
  HECWriter -- "JSON body" --> HEC
  HEC --> HWF
  HWF -- "routes by sourcetype" --> IDX
  IDX --> Dash

  classDef source fill:#1f2937,stroke:#60a5fa,color:#e5e7eb
  classDef splunk fill:#1f2937,stroke:#34d399,color:#e5e7eb
  class Agent,HECWriter source
  class HEC,HWF,IDX,Dash splunk
```

Findings go to the gateway's own Splunk (`SPLUNK_*`) unless the alert's connection names a HEC URL and token.
In that case the alert runs on its own copy of the module with a `ConnectionHECWriter`, and everything the module
writes over HEC goes to that connection. Gateway logs, audit events, and KV Store and search calls always use the
gateway's own Splunk.

**Sourcetype conventions** (from `apps_source/Splunk_Ninja/default/props.conf`):

- `ninja:drift:finding` · `ninja:drift:baseline`
- `ninja:quality:finding` · `ninja:quality:schema`
- `ninja:model:event` · `ninja:model:score`
- `ninja:es:enrichment` · `ninja:es:risk`
- `ninja:feedback:action`
- `ninja:gateway:health` · `ninja:gateway:audit` · `ninja:gateway:log`
- `ninja:alert_action`

---

## 3. SSE protocol

Live updates from gateway sessions to the browser — how progress, prompts, and results stream without polling.

```mermaid
sequenceDiagram
  autonumber
  participant UI as React SPA
  participant GW as Gateway /ui
  participant SM as SessionManager
  participant Agent as Claude agent

  UI->>GW: POST /ui/interview<br/>{ command, arguments }
  GW->>SM: create_session()
  SM-->>GW: session_id
  GW-->>UI: 200 { session_id }

  UI->>GW: EventSource GET /ui/stream/{sid}?token=...
  Note over UI,GW: EventSource can't set Authorization header<br/>→ token passed as query param (Pitfall 2)
  GW->>GW: auth check (header OR query)
  GW->>SM: get_session(sid)
  GW-->>UI: : stream-open (comment, flushes buffer)

  alt reconnect with Last-Event-ID
    UI->>GW: GET /ui/stream/{sid}<br/>Last-Event-ID: N
    GW->>SM: replay events where id > N
    SM-->>UI: buffered events (GW-08)
  end

  loop agent running
    Agent->>SM: emit event<br/>(progress · question · log · result)
    SM-->>UI: data: {...}\nid: N\n\n
  end

  opt 15s with no events
    GW-->>UI: heartbeat event (GW-05: prevents proxy timeout)
  end

  opt agent asks a question
    UI->>UI: render question card
    UI->>GW: POST /ui/answer/{sid}<br/>{ answer }
    GW->>Agent: resume with answer
  end

  Agent->>SM: emit done
  SM-->>UI: data: { status: "complete" }
  UI->>UI: close EventSource
```

---

## 4. Content generation

What happens from the moment a user types a prompt to the moment a dashboard appears in Splunk.

```mermaid
sequenceDiagram
  autonumber
  participant UI as React SPA
  participant GW as Gateway /ui/run
  participant Claude as Claude (tool runner)
  participant Tools as Tools<br/>(MCP · validator · Splunk REST)
  participant FS as Splunk filesystem<br/>local/data/ui/views
  participant Splunk as splunkd REST :8089

  UI->>GW: POST /ui/run<br/>{ command: "dash:studio:create", args }
  GW->>GW: create session · compute content hash
  GW-->>UI: session_id
  UI->>GW: EventSource /ui/stream/{sid}

  Note over GW,Claude: Claude runs the create pipeline:<br/>plan → build → optimize → viz-tune → theme → validate

  loop pipeline steps
    GW->>Claude: step N
    Claude->>Tools: discover data · test SPL · build JSON · apply theme
    Tools-->>Claude: results
    Claude-->>GW: progress event
    GW-->>UI: SSE progress
  end

  Claude->>Tools: write<br/>projects/<app>/dashboards/<name>.json + .xml
  Claude->>Tools: validate JSON (offline + live)

  alt create/update via REST
    GW->>Splunk: POST /servicesNS/nobody/<app>/data/ui/views<br/>eai:data=<xml>
    Splunk-->>GW: 201 / 200
  else filesystem copy (gateway and Splunk co-located)
    GW->>FS: cp <name>.xml /opt/splunk/etc/apps/<app>/local/data/ui/views/
    GW->>Splunk: POST /data/ui/views/_reload
  end

  GW-->>UI: SSE done { build_id, view_name }
  UI->>GW: GET /ui/builds
  GW->>Splunk: GET /data/ui/views (registry)
  GW-->>UI: merged build list (KV + Splunk registry)
  UI->>UI: new card in Dashboards view<br/>links to /app/<app>/<view_name>
```

---

## Key constraints

- **UI can't set `Authorization` on EventSource** — the stream endpoint accepts `?token=` as a fallback.
- **Sessions live in memory** — gateway restart drops in-flight work. Clients reconnect with `Last-Event-ID` to replay buffered events.
- **Gateway and Splunk can run on different hosts** — prefer the REST create/update path; filesystem-copy path is an optimization when they're co-located.
- **Content addressability** — the gateway computes an 8-char hash from `(name, theme, project)` identity and injects `--hash` into `/dash:studio:create` so rebuilds are idempotent in KV store.
