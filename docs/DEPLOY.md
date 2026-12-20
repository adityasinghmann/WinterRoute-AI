# Deploy WinterRoute AI to AWS (Windows)

Region: **ap-south-1 (Mumbai)**. Time: about 20 minutes.

## 1. Install tools (once)
- AWS CLI v2: https://awscli.amazonaws.com/AWSCLIV2.msi
- AWS SAM CLI: https://github.com/aws/aws-sam-cli/releases/latest/download/AWS_SAM_CLI_64_PY3.msi
- Python **3.12** (SAM checks the runtime version): https://www.python.org/downloads/ (tick "Add to PATH")
- Git

Open a new PowerShell and check: `aws --version`, `sam --version`, `py -3.12 --version`.

## 2. Credentials
Easiest (no access keys): sign in through the browser.
```powershell
aws configure set region ap-south-1 --profile winterroute
aws login --region ap-south-1 --profile winterroute
aws sts get-caller-identity --profile winterroute
$env:AWS_PROFILE = "winterroute"   # in every PowerShell window you deploy from
```
The sign-in lasts 12 hours and renews for up to 90 days.

Alternative: IAM → Users → Create user → `AdministratorAccess` (hackathon
only) → Create access key (CLI) → `aws configure`. Never use root-account keys.

Recommended: Billing → Budgets → create a $5 monthly cost budget with email alerts.

## 3. Deploy the backend
```powershell
git clone https://github.com/adityasinghmann/WinterRoute-AI.git
cd WinterRoute-AI
# if `python` is not 3.12, put 3.12 first on PATH for this window, e.g.
$env:Path = "$env:LOCALAPPDATA\Programs\Python\Python312;" + $env:Path
sam build
sam deploy --guided
```
Answers: stack name `winterroute-ai`, region `ap-south-1`, keep parameter
defaults (`AllowedOrigin` = `*` for now), confirm changes `y`, allow IAM role
creation `y`, "ApiFunction has no authentication. Is this okay?" `y` for each
route, save arguments to samconfig.toml `y`.

Copy the **ApiUrl** output, then test:
```powershell
Invoke-RestMethod "<ApiUrl>/health"
```

Bedrock: Amazon models such as Nova Lite are enabled automatically on first use;
no model-access request is needed. If explanations show "rule-based template",
check the ApiFunction logs in CloudWatch for the Bedrock error.

## 4. Host the dashboard on Amplify
AWS console → Amplify → Create new app → GitHub → authorise →
repository `WinterRoute-AI`, branch `main` → tick **My app is a monorepo**,
root directory `frontend` (it picks up `amplify.yml`) →
Advanced settings → environment variable `VITE_API_URL` = your ApiUrl (no
trailing slash) → Save and deploy. You get `https://main.<id>.amplifyapp.com`.

## 5. Lock CORS to your site
```powershell
sam deploy --parameter-overrides AllowedOrigin=https://main.<id>.amplifyapp.com --save-params
```
This repo's `samconfig.toml` already pins `AllowedOrigin` to the live site; change it if you deploy your own copy.

## 6. Try the alerts (SNS)
1. In the dashboard enter your email under *Morning alerts*, click the
   confirmation link AWS sends you.
2. Trigger a run now instead of waiting for the schedule:
```powershell
sam remote invoke AlertFunction --stack-name winterroute-ai
sam remote invoke IngestFunction --stack-name winterroute-ai
```

## 7. What to show in the demo
Stack outputs include **DashboardUrl** (CloudWatch). Also show X-Ray traces
(CloudWatch → X-Ray traces), DynamoDB items, EventBridge rules and the alert email.

## Update / remove
- After code changes: `git pull`, `sam build`, `sam deploy`. Amplify rebuilds on every push to `main`.
- Delete everything: `sam delete --stack-name winterroute-ai`, then delete the Amplify app.
