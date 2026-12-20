# Deploy WinterRoute AI to AWS (Windows)

Region: **ap-south-1 (Mumbai)**. Time: about 20 minutes.

## 1. Install tools (once)
- AWS CLI v2: https://awscli.amazonaws.com/AWSCLIV2.msi
- AWS SAM CLI: https://github.com/aws/aws-sam-cli/releases/latest/download/AWS_SAM_CLI_64_PY3.msi
- Python **3.12** (SAM checks the runtime version): https://www.python.org/downloads/ (tick "Add to PATH")
- Git

Open a new PowerShell and check: `aws --version`, `sam --version`, `py -3.12 --version`.

## 2. Credentials
In the AWS console: IAM → Users → Create user (e.g. `winterroute-deployer`) →
attach `AdministratorAccess` (hackathon only) → Security credentials →
Create access key (CLI). Never use root-account keys.

```powershell
aws configure            # paste key id + secret, region ap-south-1, output json
aws sts get-caller-identity
```

Recommended: Billing → Budgets → create a $5 monthly cost budget with email alerts.

## 3. Deploy the backend
```powershell
git clone https://github.com/adityasinghmann/WinterRoute-AI.git
cd WinterRoute-AI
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
sam deploy --parameter-overrides AllowedOrigin=https://main.<id>.amplifyapp.com
```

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
