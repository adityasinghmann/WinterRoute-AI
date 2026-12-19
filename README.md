# WinterRoute AI

**When to leave and which way to go, planned around fog, smog and cold.**

Normal navigation apps optimise travel time. WinterRoute AI runs a
*multi-objective, time-dependent* optimisation over **departure time × route**:
each candidate trip is simulated segment by segment against the forecast for the
moment you would reach that stretch, with speed capped by a visibility-based safe
stopping distance. It then recommends the departure and route that best balance
risk, travel time and your arrival deadline, and explains why in plain language.

Example (simulated scenario, not real weather): Kurukshetra → Chandigarh,
must arrive by 11:00.

| | 07:00 departure (usual) | 09:15 departure (recommended) |
|---|---|---|
| Lowest visibility | 65 m | 5.3 km |
| Risk score | 54 / 100 | 7 / 100 |
| Travel time | 104 min (+18 min fog slowdown) | 86 min |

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
```

## Run locally (no AWS account needed)

```bash
# API
cd backend
python -m unittest discover tests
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

Prerequisites: AWS CLI configured, AWS SAM CLI, Bedrock model access enabled for
the model in `BedrockModelId` (default `apac.amazon.nova-lite-v1:0` in
`ap-south-1`, Mumbai).

```bash
sam build
sam deploy --guided            # stack winterroute-ai, region ap-south-1
```

Then in the AWS Amplify console: *Create app → Host web app →* connect the Git
repository, keep `amplify.yml`, and set the environment variable
`VITE_API_URL` to the `ApiUrl` stack output. Finally redeploy the stack with
`AllowedOrigin` set to the Amplify URL.

Expected cost for a hackathon demo is within the AWS Free Tier apart from Bedrock
tokens (a few hundred tokens per explanation).

## Limitations (be honest in the demo)

- Risk scores are heuristic decision aids, not validated crash probabilities.
- Air quality comes from CAMS global via Open-Meteo at ~45 km resolution: regional, not street level.
- No live traffic: travel time = routing baseline + modelled fog slowdown.
- Public OSRM demo server is fair-use only; self-host for anything beyond a demo.
- Times assume India Standard Time in the dashboard.

## Credits

See [docs/CREDITS.md](docs/CREDITS.md) for data sources, third-party licences
and the AI tools used.
