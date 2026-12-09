# Web trust boundaries

Public GitHub snapshots use fixed GitHub HTTPS endpoints, a resolved commit, a bounded archive download, and allowlisted source extensions. They are read-only and receive no execution capability. The API accepts fixture identifiers or GitHub coordinates and never accepts a server path.

Local fixture jobs use the existing no-network Docker replay configuration. Web job creation requires a reviewed contract belonging to the same local session and repository revision. Local evidence and exports are owner-scoped. Session deletion removes its stored repositories, reports and events. The configured web origin and custom request header gate cookie-authenticated mutations.

Run the local service on loopback. Hosted mode exposes only recorded evidence and benchmarks. The public API has no Docker socket, private-repository integration, OAuth, or arbitrary repository execution. Local Docker isolation is scoped to fixture verification. Public multi-tenant execution requires an independent, hardened worker service.
