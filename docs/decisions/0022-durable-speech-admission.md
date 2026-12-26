# 0022: Durable speech admission without another service

Accepted for local implementation; paid/cloud activation pending.

Use a private S3 policy plus a conditional-write reservation ledger in the existing intake renderer.
Reserve before dispatch, retain uncertain claims, and reuse validated checkpoints. Fail closed on
missing controls. Disable SDK retries and bound container runtime. Keep operator policy writes
outside worker permissions.

This fits a few personal jobs per day without another database, queue or billing service. It adds
storage operations per chunk and intentionally requires manual reconciliation after uncertain
provider outcomes. Dollar allocations are authorization estimates, not provider invoice guarantees.
Daily accounting follows UTC reservation dates. The bounded ledger needs deliberate maintenance
when it grows; deleting history is not an automatic recovery strategy.

See [controls and recovery walkthrough](../speech-safety.md) for activation boundaries and evidence.
