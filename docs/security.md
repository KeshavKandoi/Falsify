# Web trust boundaries

Public GitHub snapshots use fixed GitHub HTTPS endpoints, a resolved commit, a bounded archive download, and allowlisted source extensions. They are read-only and receive no execution capability. The API accepts fixture identifiers or GitHub coordinates and never accepts a server path.

Local fixture jobs use the existing no-network Docker replay configuration. Web job creation requires a reviewed contract belonging to the same local session and repository revision. Local evidence and exports are owner-scoped. Session deletion removes its stored repositories, reports and events. The configured web origin and custom request header gate cookie-authenticated mutations.

Run the local service on loopback. The local Compose profile exposes recorded evidence and benchmarks. Its API has no Docker socket mount. Local Docker isolation is scoped to bundled fixture verification.
