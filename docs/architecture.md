# Current architecture

[Operational status and permissions](current-status.md) · [Linear completion plan](personal-installation-plan.md)

```mermaid
flowchart LR
  CI[GitHub Actions: code checks + image build] --> GHCR[Public GHCR: pinned image]
  Git[Private Git: profiles + topics + approved scripts] --> Op[Operator: approve + submit]
  subgraph AWS[AWS account]
    S3P[(S3 private inputs + policy + ledger + checkpoints)]
    F[ECS / Fargate: Python + ffmpeg]
    T[SpeechProvider adapter]
    Polly[Amazon Polly: approved paid runs only]
    Log[CloudWatch: 14-day logs]
    S3D[(S3 delivery: production + isolated test directories)]
    CF[CloudFront OAC + existing WAF]
    F --> T --> Polly
    F --> Log
    S3P <--> F
    S3D --> CF
  end
  GHCR --> F
  Op --> S3P
  Op -. manual task launch .-> F
  Saved[Saved MP3 + transcript] --> Pub[Operator publish-only test]
  Pub --> S3D
  Legacy[Existing GitHub production publisher] --> S3D
  CF --> App[Podcast app]
  Agent[Planned replaceable agent / Dot adapter] -. future submit .-> Op
```

S3 cards are separate prefixes in one bucket. GHCR and GitHub are outside AWS. The speech adapter
is code inside the worker, not a dedicated platform service. Polly is the selected backend; the
explicit legacy OpenAI adapter remains compatible. Agent integration is planned and replaceable.
Spending is paused and the worker role is currently read-only. Paid runs temporarily require the
explicit command, owner policy/allowance and narrow runtime grants together.

The saved-audio test publisher ran on the operator's computer, with writes restricted to a fresh
test destination. Existing production publication is a separate authority and remained unchanged.
AWS publish-only integration, one-writer cutover and scheduling have not been completed. SQS,
DynamoDB, remote MCP and always-running services are optional deferred designs, not deployed parts.

The local graphical snapshot lives under `docs/diagrams/current-run/` when present. Historical
maps are marked superseded. Never publish installation identifiers or possession-based feed URLs.
