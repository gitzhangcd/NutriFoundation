# A2.8-P4.5-P0.4-R1 — Native model catalog admission and high-capability probe

## Scope and immutable history

The prior Codex gpt-5.3-codex native CLI failure is retained. The live Codex app-server model/list on GoSteadyMac.local returned eight explicit visible model IDs and supported reasoning levels without a generation call. gpt-5.3-codex was absent. This is a verified configuration discrepancy, not definitive proof of the old failure cause (only stdout hash retained). The corrected independent one-shot synthetic batch P45-LIVE-CODEX-R1-001 requested gpt-6-astra / ultra, returned exit 0, passed the frozen P4 structural validator, and completed direct SSH return to node01. The original batch was not retried.

## Versioned v0.2 execution adapter

gateway_v02.py, a28_p45_gateway_audit_v02.py and Profiles_Capability_v0.2.json are new versioned files. Preserve v0.1, P4.2–P4.4, all historical packs and results. Mac receives byte-pinned adapter over authenticated SSH; no new service/daemon. Codex uses explicit model_reasoning_effort and model_provider=openai plus the existing subscription login check, ephemeral/read-only CLI. Model ID and reasoning effort are bound in task and response hashes. Effort for AGY and Cursor is encoded in the model selector; null separate effort is not a claim of equal compute. Sanitized diagnostics classify JSON error events and stderr without exporting raw errors. Plain-text stdout-only errors may remain unclassified. Failed batches are sealed and not retried. No API-key forwarding, paid API fallback, billing claim, or backend model identity attestation.

## Catalog-selected candidates

The following IDs were observed in the installed native client model catalogs. Codex advertised ultra for both selected IDs. These are a small diverse ceiling-seeking roster, not an externally validated model ranking. Non-fast highest displayed effort variants are preferred for this capability probe; no latency/cost optimum is assumed.

| Profile | Client | Model selector | Requested effort |
|---|---|---|---|
| agy_neon_xhigh | AGY | gemini-4-neon-xhigh | encoded in selector |
| codex_astra_ultra | Codex | gpt-6-astra | ultra |
| codex_61_sol_ultra | Codex | gpt-6.1-sol | ultra |
| cursor_opus55_max | Cursor | claude-opus-5-5-max | encoded in selector |
| cursor_fable52_max | Cursor | claude-fable-5-2-max | encoded in selector |
| cursor_sol56_max | Cursor | gpt-5.6-sol-max | encoded in selector |

No model family superiority is established by catalog names. The roster intentionally samples different families and two Codex profiles; it is not exhaustive. Fable and all other hosted models are admitted only for public synthetic inputs, not private scientific records. Separate data governance is required for real research inputs.

## One-shot capability probe

P45-CAP-PROBE-001/CapabilityDispatchPlan.json was sealed before dispatch (SHA256 d6b4320cb4a68ce5f5448010437e71175bbefaf0308f47553c469debf6ea67c8). Six native one-case batches on the same existing public synthetic egg_recipe case (香菇蒸鸡蛋, ingredients 香菇 and 鸡蛋); identical P4 system/user message hashes. One approved CLI attempt per profile. A failed/uncertain execution stops further tasks on that provider, no fallback, retain failure. Three independent provider workers; sequential within each client.

The audit is limited to frozen P4 structural admissibility, channel presence, evidence IDs, and descriptive manual reading of the synthetic terms. No independent semantic Gold, no historical case reference reads, no retrieval metrics, no backend identity/billing verification, no claim that requested effort equals effective effort. Native CLI system wrapping, hidden context and tool telemetry differ. This is an engineering/probe comparison only; a full multi-case evaluation requires a separate prespecified test design.

## Verification

Run tests/model_gateway/verify_gateway_v02.py (25 tests), the unchanged v0.1 gateway suite (21), and frozen P4 channel suite (19). Raw output bundles and approvals remain ignored runs artifacts. Commit code, config, tests and protocol only. Final observed results and checksums belong to the local probe receipt, not this document or Git.
