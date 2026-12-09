# Deployment

## Local

Install Node 22+, uv, Python 3.12 and Docker if fixture execution is needed. Run the web setup script and then the dev script documented in the README. Configure local SIE and Ollama separately for live inference, following the engine installation documentation. The browser only receives provider availability and the results of opted-in fixture requests.

## Recorded deployment configuration

Build the backend from the repository root with the production Dockerfile.

```sh
docker build -f apps/api/Dockerfile -t falsify-recorded .
docker run --rm -p 127.0.0.1:8000:8000 falsify-recorded
```

The repository’s render.yaml specifies a recorded-only Docker service and /health using the supported Blueprint fields. [Render Blueprint reference](https://render.com/docs/blueprint-spec) Keep FALSIFY_WEB_MODE=recorded and FALSIFY_WEB_FIXTURES=0. This profile serves committed evidence and benchmarks with no Docker socket, model service or authentication requirement. The SQLite database is disposable in this profile.

On Vercel or a compatible Next.js host, use apps/web as the project root. Its vercel.json specifies the installation and build commands. Set FALSIFY_API_URL to the deployed recorded backend URL. The Next.js server proxies browser requests to the service. Do not mount a Docker socket or configure model credentials on the frontend.

The deployment configurations are local source artifacts. Hosted workers, OAuth, PostgreSQL, and infrastructure-specific end-to-end verification remain separate work.
