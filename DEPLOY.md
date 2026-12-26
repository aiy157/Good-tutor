# BlankSlate deployments

## Vercel public demo

The [public demo](https://blankslate-filo.vercel.app) and [explicit Mock practice](https://blankslate-filo.vercel.app/?practice=1) share the same Vercel project. Deploy from the repository root with the Other preset and `vercel.json`. GitHub `main` builds React into `frontend/dist`. The Python entry point is `api/index.py` with dependencies in the root `requirements.txt`.

1. Keep Preview and Development without hosted credentials. The Vercel entry point defaults to Mock. For a new deployment, change the exact production origin in `backend/app/public_quota.py` and `frontend/src/lesson.ts` before enabling Live.
2. Connect a [private Blob store](https://vercel.com/docs/cli/blob) to Production only. Use the integration's `BLOB_READ_WRITE_TOKEN` or its `BLOB_STORE_ID` with runtime OIDC. Keep the same store across releases. The [Python SDK](https://vercel.com/docs/vercel-blob/python-sdk-reference) writes one-byte, create-only slots. Storage availability and [operation limits](https://vercel.com/docs/vercel-blob/usage-and-pricing) affect Live availability.
3. Set `ADAPTION_API_KEY` and a distinct, random `BLANKSLATE_PREVIEW_SECRET` as Sensitive Production variables. Use at least 32 random bytes encoded as unpadded URL-safe text for the signing key. Never place either value in a `VITE_*` variable, Git or a CLI argument. Set `BLANKSLATE_PUBLIC_LIVE=1` in Production and redeploy. This entry point pins hosted Gemma 4 31B for all roles.
4. Verify [Live health](https://blankslate-filo.vercel.app/api/health) reports `live_adaption` and [practice health](https://blankslate-filo.vercel.app/api/health?practice=1) reports `mock`. Run `node frontend/tests/flows.mjs --public` for practice. With `TEST_URL` and `TEST_PART` unset, `node frontend/tests/adaption.mjs --live --public` uses up to eight real model calls on one synthetic lesson. The health route alone cannot establish model access.
5. To pause spending, set `BLANKSLATE_PUBLIC_LIVE=0` and redeploy. Verify that the main health route now reports `mock`. Protect or remove any still-accessible older Live deployments. Revoke the provider key immediately if it is exposed.

Each paid action requires an available slot in both a ten-minute network window (12) and a UTC calendar day (100 across all clients). A lesson with one repair uses four actions. Each action can make at most three model calls. Failed attempts may consume slots. No automatic reset on redeploy. These controls bound request counts, not currency. If a counter cannot be reserved, no model is called. The user can explicitly open Practice in another tab.

## Alternative Docker deployment on Render

For the laptop-only Qwen3 setup, follow the [Local quickstart](README.md#local-qwen3-8b). Keep `LOCAL_OLLAMA_MODE` unset or false on Render. The service container has no access to a model on a developer's computer. Do not expose the Ollama port publicly.

Use one Render web service for the React build and FastAPI. The browser calls relative `/api/*` routes on the same origin. [Dockerfile](Dockerfile) builds the frontend with Node, copies its static output into the Python image and runs [serve.py](serve.py) as an unprivileged user. The default preview uses the local rule engine and needs no Adaption credentials.

## Check the container locally

Run from the repository root with Docker available. These commands build the image and bind a preview on loopback only.

```sh
docker build -t blankslate:preview .
docker run --rm -p 127.0.0.1:8080:10000 blankslate:preview
```

In a second terminal, run `curl -fsS http://127.0.0.1:8080/api/health`. Expect HTTP 200 and mock mode. Open [the local preview](http://127.0.0.1:8080/), then follow the smoke checks below. The [README](README.md) also covers running without Docker.

## Deploy a reviewed commit

1. Confirm the linked repository contains [render.yaml](render.yaml), [Dockerfile](Dockerfile), [.dockerignore](.dockerignore), the backend and frontend sources, the npm lockfile and `serve.py`. Review tracked files for credentials and private coursework. Docker's allowlist limits the build context only. Anything committed to a public repository is visible.
2. In the Render dashboard, choose **New → Blueprint**. Connect the repository and select the reviewed branch. Use the root `render.yaml`. Inspect the proposed changes before selecting **Deploy Blueprint**. The plan should create one Free web service, with no database or disk. [Blueprint setup](https://render.com/docs/infrastructure-as-code)
3. Render builds the image and uses its default command. Keep `HOST=0.0.0.0`. Render supplies `PORT`, which defaults to 10000. Keep the health check at `/api/health`. [Web service port binding](https://render.com/docs/web-services#port-binding) · [Docker on Render](https://render.com/docs/docker)
4. Copy the service URL assigned in the dashboard **after** the deploy succeeds. Check that exact origin in a private browser window. The Blueprint disables automatic service deploys for regular code pushes. Use a manual deploy for a reviewed update. Blueprint configuration changes can still trigger a sync. [Blueprint reference](https://render.com/docs/blueprint-spec)

## Smoke checks

- Visit `/api/health` and `/` on the same host. Verify that the UI and API agree on mode. A healthy service alone does not verify model access.
- In mock mode, start the weighted average demo. Confirm the equal-weight rule and commit a prediction. Verify 70 for Filo versus 65 for the checked result on the changed case. Correct the teaching and replay. Expect 65. Try a fresh question and verify the separate learner check.
- Open a small synthetic PDF. Confirm the preview and topic selection load, including the local PDF worker. Never publish personal notes in the repository, build or public demo. Use synthetic material only. A typed explanation goes to the backend. Live review via `POST /api/notes/review` may also send selected text to the backend and provider.
- Open a fresh tab or reload before the presentation. Free services sleep after 15 minutes without incoming traffic and can take about a minute to resume. Local server files disappear on restarts. Check workspace usage for bandwidth and build-minute charges. [Render Free limits](https://render.com/docs/free)

## Optional supervised Adaption demo

Before deploying, verify the chosen hosted ID locally with [the Adaption pilot](README.md#enable-supervised-adaption-inference). The Docker service launches `serve.py` without a CLI mode. It receives only process environment settings and does not import `.env`, check the remote catalogue on startup or run the synthetic test. The public health route never spends model calls.

Keep the public link in mock mode for unattended traffic. For an approved live demo, provision the following server environment values. Add the key and model IDs in the Render service's Environment settings. Keep them out of Git, Docker build arguments, logs and any `VITE_*` variable. Render exposes service variables to Docker builds as possible build arguments, so the Dockerfile deliberately declares no secret arguments. [Docker environment variables](https://render.com/docs/docker#environment-variable-translation)

| Variable | Default preview | Live demo |
|---|---|---|
| `MOCK_MODE` | `true` | `false` |
| `LIVE_ADAPTION_MODE` | `false` | `true` |
| `ADAPTION_API_KEY` | Omitted | Dedicated server key |
| `ADAPTION_BASE_MODEL` | Omitted | Verified model available to this key |
| `ADAPTION_FINETUNED_MODEL_ID` | Omitted | Optional, only for a verified serving endpoint |
| `LIVE_MAX_CALLS` | `60` | Provider calls per process across all roles, including failed calls |
| `LIVE_REQUESTS_PER_MINUTE` | `8` | Requests per minute shared by all visitors and paid routes |

The Blueprint owns the mode flags and limits. For a supervised live release, update only those non-secret values in a reviewed deployment configuration, then deploy and check for `live_adaption` at `/api/health`. Use synthetic teaching for the live smoke test. Extraction, Student attempts and review can consume multiple provider calls per lesson. Monitor provider usage. Report only the model actually used.

The public API has no login. A visitor could use the entire allowance. In-memory limits reset on restarts, spin-ups or redeploys and multiply across processes. They do not guarantee a monetary ceiling. Use one worker, a dedicated low-budget key and an independent provider spending limit where available. If spend cannot be bounded, leave the public preview in mock mode and demonstrate live behavior in a controlled environment.

After the demo, restore both default mode flags, remove the service key and redeploy. Verify mock mode through `/api/health` and one demo lesson. If a credential is exposed, revoke it at its provider immediately.
