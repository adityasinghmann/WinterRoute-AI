# WinterRoute AI

**When to leave and which way to go, planned around fog, smog and cold.**

- **Live app:** https://main.d1n9fquklvc4ad.amplifyapp.com
- **Demo video:** https://youtu.be/WFPUsBZ9xXY
- Built for the WeMakeDevs × AWS hackathon. Fully serverless on AWS (ap-south-1).

Normal navigation apps optimise travel time. WinterRoute AI runs a
*multi-objective, time-dependent* optimisation over **departure time × route**:
each candidate trip is simulated segment by segment against the forecast for the
moment you would reach that stretch, with speed capped by a visibility-based safe
stopping distance. It then recommends the departure and route that best balance
risk, travel time and your arrival deadline, and explains why in plain language.

Live result on the deployed stack (forecast for 21 Dec 2026): Kurukshetra →
Chandigarh, arrive by 11:00. Usual 07:00 departure scores risk 28/100; the
recommended 08:15 scores 4/100 at the same 79 min.

Simulated dense-fog morning (demo scenario, not real weather), same trip:

| | 07:00 departure (usual) | 08:45 departure (recommended) |
|---|---|---|
| Lowest visibility | 64 m | 2.7 km |
| Risk score | 55 / 100 | 7 / 100 |
| Travel time | 93 min (+14 min fog slowdown) | 79 min |

## Architecture (AWS)

```
            EventBridge (hourly)            EventBridge (20:30 + 04:30–08:00 IST)
                  │                                   │
                  ▼                                   ▼
   Open-Meteo ◄─ IngestFunction ──► DynamoDB ◄── AlertFunction ──► Amazon SNS (email)
   OSRM           (Lambda)        ForecastCache      (Lambda)  ──► Amazon Bedrock
                                  Commutes table                    (explanations)
                                       ▲
  React dashboard ──► API Gateway ──► ApiFunction (Lambda) ──► Bedrock
  (AWS Amplify)       HTTP API        /plan /geocode /commutes /health
```

| Service | Role |
|---|---|
| AWS Lambda (Python 3.12, arm64) | Risk & route optimisation engine, scheduled ingestion, alerting |
| Amazon API Gateway (HTTP API) | Public REST API for the dashboard |
| Amazon EventBridge | Hourly forecast refresh; evening + early-morning re-planning |
| Amazon DynamoDB | Forecast cache per ~11 km grid cell (TTL), saved commutes and last alert state |
| Amazon Bedrock (Converse API) | Turns the engine's numbers into a 3-sentence explanation |
| Amazon SNS | Email alerts when the best departure shifts or conditions worsen |
| AWS Amplify Hosting | Builds and hosts the React dashboard (`amplify.yml`) |

## Why this stack

| Choice | Why |
|---|---|
| **Python** for the risk and departure engine | Quick to write and test the maths in, and it runs natively on Lambda. The engine uses only the standard library. |
| **Open-Meteo** for weather and air quality | Free visibility, temperature and AQI forecasts with no API key, so no weather model has to be trained. |
| **OSRM** for routing | Free, open routing that returns several route alternatives. |
| **AWS Lambda + API Gateway** | Serverless, fits the free tier, and makes AWS visible in the demo. |
| **Amazon EventBridge** | Runs the hourly forecast refresh and the evening / early-morning alert checks on a schedule. |
| **Amazon DynamoDB** | Caches forecasts per grid cell (with TTL) and stores saved commutes cheaply, with no server to manage. |
| **Amazon Bedrock (Amazon Nova Lite)** | Writes the plain-language explanation of each recommendation, in English or Hindi; Nova Lite keeps costs low. |
| **Amazon SNS** | Emails alerts when the forecast gets worse or the best departure moves. |
| **React + plain Leaflet on AWS Amplify** | React builds the interactive dashboard and map; Amplify hosts it on AWS. Plain Leaflet (BSD-2) avoids react-leaflet's Hippocratic licence. |
| **AWS SAM** | One template deploys everything with `sam deploy`; simpler than CDK for a project this size. |

Observability for the demo: every Lambda has **X-Ray tracing**, the stack creates a
**CloudWatch dashboard** (invocations, p50/p95 latency, errors, cache reads/writes,
SNS alerts), and the web dashboard shows which Lambda served the request, its
request id, and how many forecast cells came from the DynamoDB cache.

## Repository layout

```
backend/
  winterroute/      core engine (pure Python stdlib; boto3 only inside AWS)
    routing.py      OSRM alternatives, offline synthetic fallback
    segment.py      route → ~8 km segments
    forecast.py     Open-Meteo weather + air quality, simulated scenario
    risk.py         hazard model + visibility safe-speed physics
    optimizer.py    departure × route simulation, objective, Pareto front, uncertainty
    planner.py      end-to-end plan + DynamoDB cache
    explain.py      Bedrock explanation with template fallback
    commutes.py     saved-commute scheduling and alert rules
  handlers/         Lambda entry points: api.py, ingest.py, alerts.py
  local_server.py   run the API locally without AWS
  tests/            unit tests (python -m unittest)
frontend/           React + Vite + Leaflet dashboard
template.yaml       AWS SAM infrastructure as code
amplify.yml         Amplify Hosting build spec
docs/               risk model, credits & licences, demo script
.github/workflows/  CI: backend tests, SAM template lint, dashboard build
```

## Run locally (no AWS account needed)

```bash
# API
cd backend
python -m unittest discover tests     # 19 tests, offline
python local_server.py 8787

# Dashboard (second terminal)
cd frontend
npm install
echo "VITE_API_URL=http://localhost:8787" > .env.local
npm run dev
```

Pick **Live forecast** for real Open-Meteo data, or **Simulated foggy morning**
for a deterministic demo. Without `VITE_API_URL` the dashboard shows a bundled
sample plan.

## Deploy to AWS

Prerequisites: AWS CLI v2 signed in (`aws login` or `aws configure`), AWS SAM
CLI and Python 3.12. Amazon Nova Lite on Bedrock (`BedrockModelId`, default
`apac.amazon.nova-lite-v1:0`) is enabled automatically on first use.
Step-by-step Windows guide: [docs/DEPLOY.md](docs/DEPLOY.md).

```bash
sam build
sam deploy --guided            # stack winterroute-ai, region ap-south-1
```

Then in the AWS Amplify console: *Create new app → GitHub*, pick this
repository, tick *My app is a monorepo* with root `frontend`, and set the
environment variable `VITE_API_URL` to the `ApiUrl` stack output. Finally
redeploy with `--parameter-overrides AllowedOrigin=<your Amplify URL>`
(this repo's `samconfig.toml` already pins it to the live site).

Expected cost for a hackathon demo is within the AWS Free Tier apart from Bedrock
tokens (a few hundred tokens per explanation).

## Limitations (be honest in the demo)

- Risk scores are heuristic decision aids, not validated crash probabilities.
- Air quality comes from CAMS global via Open-Meteo at ~45 km resolution: regional, not street level.
- No live traffic: travel time = routing baseline + modelled fog slowdown.
- Public OSRM demo server is fair-use only; self-host for anything beyond a demo.
- Times assume India Standard Time in the dashboard.
- Live forecasts cover departures from now up to 2 days ahead; trips are limited to 400 km.

## Credits

See [docs/CREDITS.md](docs/CREDITS.md) for data sources, third-party licences
and the AI tools used.
