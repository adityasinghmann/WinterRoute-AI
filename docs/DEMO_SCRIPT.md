# Demo video script (~3 min) — show AWS on screen

1. **Problem (15 s)**: winter fog in North India, 07:00 commute; normal maps only optimise time.
2. **Plan a trip (45 s)**: Kurukshetra → Chandigarh, arrive by 11:00, usually leave 07:00. Show the two cards: usual 07:00 vs recommended departure.
3. **Animated map (30 s)**: press *Animate departures*; fog haze lifts and route colours change.
4. **Heatmap & trade-offs (20 s)**: departure × route grid, hatched cells miss the deadline; switch Car → Two-wheeler and show recommendation change.
5. **Bedrock explanation (15 s)**: switch the language to Hindi and re-plan; point at the orange badges showing the Lambda function, request id and DynamoDB cache hits.
6. **AWS console tour (45 s)**:
   - CloudFormation stack `winterroute-ai` resources
   - CloudWatch dashboard `winterroute-ai-ops` (link in stack outputs) and an X-Ray trace of one `/plan` request showing Open-Meteo, DynamoDB and Bedrock calls
   - Lambda functions + EventBridge schedules
   - DynamoDB `ForecastCache` items with TTL, `Commutes` item
   - SNS topic + the alert email arriving after manually invoking `AlertFunction`
   - Amplify app hosting the dashboard
7. **Honesty slide (10 s)**: heuristic risk score, ~45 km air-quality resolution, data credits.
