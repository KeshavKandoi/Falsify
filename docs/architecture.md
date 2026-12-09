# Workspace architecture

```mermaid
flowchart LR
  Browser --> Next
  Next -->|same-origin proxy| API[FastAPI]
  API --> DB[SQLite workspace and events]
  API --> Index[Read-only repository index]
  API --> Worker[Bounded local fixture pool]
  Worker --> Engine[Falsify engine]
  Engine --> SIE[Optional SIE]
  Engine --> Docker[Existing isolated replay]
  API --> Ollama[Optional draft generation]
  Engine --> DB
```

The web service stages an approved contract snapshot from the built-in fixture and invokes the existing package. An optional callback reports engine operations to the API. The browser subscribes to those persisted events and reads the resulting evidence. Recorded demo assets are separately loaded from committed artifacts and carry a recorded label. The executable engine and CLI keep their existing verification and replay entry points.

The SQLite workspace assumes a single FastAPI process. A restart marks interrupted jobs failed so they can be deliberately resubmitted. The local worker pool permits two concurrent jobs globally and one per workspace. Local snapshots and evidence remain until workspace removal. Hosted deployments use the recorded configuration with execution and personal workspaces disabled. A distributed queue, PostgreSQL and isolated multi-tenant workers remain separate work.
