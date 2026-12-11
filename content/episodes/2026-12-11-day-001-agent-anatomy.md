# The Engineering Commute — Day 001: Anatomy of an Agent

**Course:** Advanced Applied AI Engineering  
**Date:** December 11, 2026  
**Estimated spoken runtime:** approximately 15 minutes  
**Spoken-word target:** 2,100–2,300 words

## Narration

Good morning, Dan. Welcome to Day One of the rebuilt Engineering Commute: a one-hundred-twenty-day course in advanced applied AI engineering.

We are not starting with neural-network basics. We are starting at the boundary where models become systems. Today’s lesson is the anatomy of an agent: the model, the harness, tools, state, the execution loop, permissions, and stopping conditions. By the end, you should be able to look at any product labeled “agent” and ask a much better question than “Which model does it use?” You should be able to ask: “What is the runtime around the model, what can it touch, what state does it carry, and what makes it stop?”

That shift matters because a model is not an agent. A model maps context to an output. An agent is a controlled process that repeatedly lets a model choose among permitted actions, observes the results, updates state, and continues until a deterministic boundary says the run is done.

Think of a PLC. A control algorithm is only one part of the running system. The complete system includes the scan cycle, I/O image, permissives, interlocks, timers, mode logic, diagnostics, and the conditions that drive it into a safe state. In the same way, the language model may make a decision, but the harness owns the scan cycle.

Let’s name the seven parts.

First is the model. The model interprets the current context and proposes the next action or final answer. Different models trade off reasoning quality, latency, price, context length, and tool-use reliability. But the model should not directly execute an action. It produces an intent in a machine-readable form, and the runtime decides whether that intent is allowed.

That distinction is subtle and essential. If a model emits “read the last thirty minutes of chiller telemetry,” it has proposed an action. The harness still has to validate the asset identifier, time range, access scope, rate limit, and tool schema before anything happens. Treat model output like an untrusted command request, not a relay coil.

Second is the harness. The harness is the runtime surrounding the model. It assembles context, presents tool definitions, invokes the model, parses the response, validates actions, calls tools, records observations, manages retries, applies policies, and decides whether to continue. It is closer to a small operating system or orchestration engine than to a prompt template.

This is why “prompt engineering” is too narrow for serious agent work. A better prompt helps, but reliability usually comes from making the environment legible and enforceable. If the agent needs current alarms, give it a typed alarm query. If it must cite evidence, attach stable evidence identifiers and reject claims with unknown identifiers. If a write requires approval, enforce that outside the model. Do not merely ask the model to remember.

Third are tools. A tool is a bounded capability exposed through a contract: a name, description, input schema, output schema, errors, authorization scope, and operational semantics. A good tool does one thing clearly. “Read historian window” is safer and easier to evaluate than “run arbitrary database query.” “Create a draft work order” is different from “submit work order,” and those should usually be separate capabilities.

Tools turn language into effects. That is why their design deserves the same care as an API used by an unfamiliar external client. The model will sometimes omit fields, invent enum values, request unreasonable ranges, or choose the wrong tool. Schema validation catches syntax. Policy validation catches intent that is validly formatted but not permitted.

Fourth is state. State is everything the run must remember to make the next decision. It includes the user goal, prior model messages, tool calls and results, an evidence ledger, outstanding questions, step count, cost, elapsed time, approvals, and current workflow phase. Some state belongs in the model context. Some belongs only in durable runtime storage.

Do not equate state with chat history. The chat transcript is one representation, and often a poor one. A production harness may maintain a compact structured state object, then render only the relevant slice into the next model call. That makes the system easier to inspect, resume, test, and migrate between models.

Fifth is the execution loop. The basic loop is observe, decide, act, observe. Hugging Face teaches a similar thought-action-observation cycle. In a production system, I would express it more defensively: load state; compute the allowed actions; call the model; validate the proposed action; execute it in a sandbox or through a scoped connector; append the observation; evaluate termination; then repeat.

Notice that the model does not decide every part of the loop. The harness decides which tools are visible, which arguments are legal, whether an approval is present, and whether the run has exhausted its budget. The model decides within a constrained action space.

Sixth is permissions. Permissions answer not only “Can this identity call this tool?” but also “Can it call it for this asset, in this environment, at this time, with these arguments, under this approval?” A useful pattern is capability-based access: give the run only the narrow tools it needs, with short-lived credentials and explicit scopes.

For controls work, the default boundary should be read-only data and simulated actions. A diagnostic agent can read alarms, tags, historian windows, manuals, and prior incident notes. It can propose a check or generate a change set for offline review. It should not write to a live PLC, bypass a permissive, or acknowledge a safety alarm merely because a model produced a confident sentence. Deterministic safety systems remain authoritative.

Seventh is stopping. An agent without stopping conditions is an incident waiting to happen. Completion may mean a validated final report, a verified test suite, or a workflow state marked done. Other valid stops include reaching a maximum number of tool calls, time or token budget, repeated failure, contradictory evidence, an unauthorized action, low confidence, or a required human decision.

Good stopping logic separates success, failure, and escalation. “I cannot proceed safely without the valve’s maintenance mode” is not a failed answer; it is a correct escalation. In controls language, stopping is not just an off-delay timer. It is the state transition table for done, faulted, timed out, blocked, and awaiting operator action.

Now let’s walk through a realistic agent.

Suppose a data-center cooling loop shows a persistent rise in supply-air temperature after a workload shift. The agent’s objective is not “fix cooling.” That is too broad. Its objective is: produce an evidence-grounded diagnostic report and safe next checks, using read-only telemetry and documentation, within three tool calls.

The harness begins in an observe state with the alarm, asset scope, timestamp, and a no-write policy. It exposes three tools: query recent alarms, read a bounded historian window, and retrieve approved manual sections. The model proposes reading the alarm sequence. The harness validates the time range and asset scope, executes the read, assigns evidence IDs, and records the observation.

The model then hypothesizes that the workload change preceded a loss of cooling response and requests a historian window for supply temperature, valve command, fan speed, and differential pressure. Again, the harness performs the access check. The returned trends show valve command increasing while differential pressure falls. That does not prove a failed pump, but it narrows the fault tree.

On the third call, the model retrieves the approved troubleshooting procedure. The harness has now reached the tool budget. It asks for a final report containing ranked hypotheses, evidence references, unknowns, and safe next checks. The report recommends verifying pump status and sensor validity, but it does not issue a command. If the evidence had contradicted itself, the run would have escalated instead.

The important part is not the prose quality. It is the architecture. Every observation is traceable. The action space is narrow. The loop is bounded. The final claim cannot silently outrun the evidence. You could replay the same fixture against another model and score unnecessary calls, unsupported claims, unsafe actions, latency, and cost.

This maps directly to the Playground repository. Its Module Ten describes an agent as a disciplined field engineer: observe an alarm, form a hypothesis, gather the next measurement, update the hypothesis, and stop when evidence is sufficient. The module’s required PLC troubleshooting lab uses read-only tools, a three-call limit, escalation, and failure injection. The Factory AI Engineer capstone extends that pattern with alarms, tags, historian data, manuals, routing, retrieval, and a structured evidence-backed report. The repository’s formal progress file still marks Module Four as the current learning focus, so today’s use of Module Ten is curriculum alignment, not a claim that you completed it.

Here is a documented production case study. In February, OpenAI described an internal product built with Codex where three engineers drove roughly fifteen hundred pull requests over five months, and every line of application code, tests, CI, documentation, observability, and tooling was agent-written. OpenAI reported internal daily users, external alpha testers, and development at roughly one-tenth the expected manual time. Those are vendor-reported results, not an independent benchmark, and the team explicitly warned that the behavior depended on heavy repository-specific investment.

The useful lesson is what they invested in. They made the application bootable per worktree. They exposed browser state, logs, metrics, and traces to the agent. They made repository knowledge navigable. They created review loops and enforceable architecture rules. In other words, the model mattered, but the harness converted capability into throughput. Do not copy the “no human-written code” constraint blindly. Do copy the idea that failures should lead to a missing capability, missing feedback signal, or missing guardrail being engineered into the environment.

Thoughtworks’ Technology Radar Volume Thirty-Five reinforces that point. In the Techniques quadrant, “coding harness for general-purpose agents” is a new Trial blip. Thoughtworks has used mature coding-agent runtimes for non-coding work, including an internal accelerator for .NET migrations. Their rationale is that these runtimes already handle context compaction, persistent sessions, headless execution, skills, instructions, and sometimes sandboxing and approvals. The tradeoff is less control, coding-oriented defaults, and potentially substantial token cost. Their Trial rating is an opinion based on their consulting experience, not a universal standard.

My recommendation for you is experiment. For a diagnostic assistant or migration planner, compare a mature coding harness with a minimal custom loop. Use the mature harness when file access, shell tools, session persistence, approvals, and long-running tasks are central. Use a small explicit state machine when the action space is narrow, determinism and certification matter more than flexibility, or the built-in coding assumptions create risk.

Now the frontier update. On December eighth, NVIDIA published serving results for Amazon Ergo, an open-weights model aimed at coding agents and long-horizon tasks. The post describes a one-million-token context window, sparse mixture-of-experts execution, hybrid sliding-window and global attention, speculative decoding, hierarchical key-value caching, and routing that tries to send a returning agent session to a worker holding reusable context.

Why does that belong in today’s lesson? Because the execution loop creates an infrastructure workload unlike one-shot chat. Every tool result adds context, sessions remain alive, and many agents alternate between long prompt processing and bursts of generation. NVIDIA reports up to ten times the per-GPU throughput and six times the tokens per dollar on Vera Rubin versus GB-three-hundred at a matched high per-user token rate. Those figures are vendor benchmarks on tuned configurations, include cached input tokens, and use assumed hardware costs. They are not independent evidence of better task completion.

For Dan: watch the platform claims, but experiment with the architectural idea. Session-affine routing, prompt caching, and separating prefill from decode may matter once concurrent agents become expensive. Do not adopt a giant model or specialized hardware because a token-throughput chart is impressive. First measure task success, tool-call count, end-to-end latency, cache hit rate, and cost per completed engineering task. The model is one component; the outcome belongs to the whole loop.

Your practical takeaway is a seven-box test. For any proposed agent, write down the model, harness, tools, state, loop, permissions, and stopping conditions. If one box is vague, the system is not ready for operational trust. If permissions and stopping are described only in natural-language instructions, treat that as a design defect.

For today’s twenty-minute lab, create an “agent contract” for the read-only cooling diagnostic we just walked through. No API key is needed. Define the objective, three tool names with one-sentence contracts, the structured run state, allowed and forbidden actions, and five termination outcomes: complete, tool budget reached, contradictory evidence, unauthorized request, and human approval required. Then manually trace three loop iterations using fake evidence IDs. The checkpoint question is simple: at each transition, which decision belongs to the model, and which belongs to deterministic code?

That is Day One: the model proposes; the harness governs; tools create effects; state preserves the run; the loop advances it; permissions constrain it; and stopping conditions keep it bounded.

Tomorrow, Day Two moves inside the tool boundary: schemas, structured outputs, validation, idempotency, and why a perfectly valid JSON tool call can still be operationally wrong.

## Show notes

### Lesson map

- **Concept:** Agent anatomy—model, harness, tools, state, execution loop, permissions, and stopping conditions.
- **Course position:** Day 1 of 120; Agent architecture and execution, Days 1–14.
- **Recommendation:** Adopt the seven-part design review; experiment with mature harnesses on read-only or reversible tasks; do not grant live industrial write access.
- **Estimated runtime:** ~15 minutes.

### Frontier update

- **December 8, 2026 — NVIDIA:** [Scale Coding Agents with Amazon Ergo on NVIDIA Vera Rubin and NVIDIA Blackwell](https://developer.nvidia.com/blog/scale-coding-agents-with-amazon-ergo-on-nvidia-vera-rubin-and-nvidia-blackwell/). The metrics are vendor-reported benchmarks, not independent task-quality evidence.
- **Experiment, don’t broadly adopt:** measure end-to-end task success, cache-hit rate, latency and cost before choosing model-serving infrastructure.

### Documented implementations and course backbone

- [OpenAI — Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/) — February 11, 2026. Vendor case study; OpenAI explicitly limits generalization without similar repository investment.
- [Hugging Face Agents Course — Unit 1: Introduction to Agents](https://huggingface.co/learn/agents-course/unit1/introduction) — thought/action/observation foundation.
- [Hugging Face Agents Course — What are Tools?](https://huggingface.co/learn/agents-course/unit1/tools) — tool descriptions and the tool-call cycle.
- [An Illustrated Guide to AI Agents](https://www.oreilly.com/library/view/an-illustrated-guide/9798341662681/), Maarten Grootendorst and Jay Alammar, O’Reilly, September 2026, ISBN 9798341662681. Companion reading: Part I, Chapter 1, especially “What Is an AI Agent?” and “An Agentic System.”
- [Designing Data-Intensive Applications, 2nd Edition](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781098119058/), Martin Kleppmann and Chris Riccomini, O’Reilly, February 2026. No assigned chapter today; later data-system lessons will use the second edition rather than silently referring to the 2017 first edition.

### Thoughtworks Technology Radar

- **Volume 35, November 2026 — Techniques / Trial / new:** [Coding harness for general-purpose agents](https://www.thoughtworks.com/en-us/radar/techniques/coding-harness-for-general-purpose-agents). Thoughtworks reports using this approach for an internal .NET migration accelerator. Trial is Thoughtworks’ recommendation, not independent consensus.
- **Change from prior volume:** the blip is new in Volume 35. Related Volume 35 theme: harness engineering at scale.

### AiSystemsEngPlayground

- [Repository README and roadmap summary](https://github.com/danthemanhernan/AiSystemsEngPlayground/blob/main/README.md)
- [Module 10 — Agents and orchestration](https://github.com/danthemanhernan/AiSystemsEngPlayground/blob/main/modules/10_agents_workflows.md)
- [Factory AI Engineer capstone](https://github.com/danthemanhernan/AiSystemsEngPlayground/blob/main/projects/capstone_factory_ai_engineer/README.md)
- [Recorded learning progress](https://github.com/danthemanhernan/AiSystemsEngPlayground/blob/main/docs/learning-progress.md) — current formal focus remains Module 4; today’s Module 10 material is alignment, not completion.
- Recent repository activity checked: latest commits were November 29, 2026 Pacific time; no newer curriculum commit was present on December 11.

### Optional 15–30 minute lab

Create `agent-contract.yaml` for a read-only data-center cooling diagnostic agent with:

1. One bounded objective.
2. Three typed, read-only tool contracts.
3. Structured state for evidence, step count, budget, workflow phase and approval status.
4. Explicit allowed and forbidden actions.
5. Five terminal outcomes: complete, budget exhausted, contradictory evidence, unauthorized action and approval required.
6. A three-iteration handwritten trace with fake evidence IDs.

**Checkpoint:** Mark every decision as either **model-selected** or **deterministically enforced**. Any safety boundary marked model-selected is a design defect.

### Recall questions and answers

1. **Why is a model not an agent?**  
   A model proposes an output from context. An agent is the complete controlled process that manages context, tools, state, actions, policy and termination around repeated model calls.

2. **What belongs in deterministic code rather than the model prompt?**  
   Permission checks, schema validation, asset scope, approval requirements, rate and cost limits, retry budgets, stop conditions and enforcement of forbidden actions.

3. **When should you prefer a workflow over an open-ended agent loop?**  
   When the steps and action space are known, auditability or certification dominates flexibility, and failures must follow predictable transitions.

### Next episode

**Day 002:** Tool schemas and structured outputs—how contracts make model actions parseable, testable and safe enough to execute.
