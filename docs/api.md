# Workspace API

Start the local app with the setup in the README. FastAPI publishes OpenAPI at /docs and JSON at /openapi.json. The Next.js server proxies /api/v1 to FastAPI using its server-side FALSIFY_API_URL.

| Area | Endpoints |
| --- | --- |
| Capabilities | GET capabilities, GET providers |
| Session | POST session, DELETE session |
| Repository | POST and GET repositories, GET and DELETE repositories/{id}, GET files, symbols and graph |
| Review | GET repositories/{id}/requirements, POST repositories/{id}/discover, POST contracts/validate, POST contracts/propose, POST contracts, PATCH contracts/{id}, POST contracts/{id}/approve |
| Verification | POST and GET audits, GET audits/{id}/events, results and report, POST audits/{id}/cancel |
| Evidence | GET counterexamples/{job}/{case}, GET regression, POST replay |
| Mutation | POST mutations, GET mutations/{id} and audits/{id}/results |
| Recorded | GET demo/scenarios, demo/recorded, benchmarks and mutation-baseline |

All paths in the table are under /api/v1. Mutations require the x-falsify-workspace header and the configured origin when an Origin header is present. A local session uses a SameSite Strict HttpOnly cookie with an eight-hour lifetime. Recorded endpoints are available without a session. Audits require approved versions from the same source snapshot and are limited to built-in fixtures.

Events have a persistent integer ID and contain real tracker or engine results. Use Last-Event-ID to resume. A cancelled audit stops at an engine event boundary. A discovery or inference operation already in progress remains subject to its existing timeout.
