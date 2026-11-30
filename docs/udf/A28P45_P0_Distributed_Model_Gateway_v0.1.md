# A2.8-P4.5-P0 — Distributed Model Gateway v0.1

## Boundary
node01 remains the only scientific compute, data, evaluation, and Git workspace. Mac is a lightweight, user-operated subscription client gateway, not a local inference GPU or new public service. Mac initiates authenticated SSH to the existing hn alias; no inbound server, new FRP, shared credentials or Git data transfer. v0.1 accepts explicitly approved PUBLIC_SYNTHETIC requests only. Private source, reference, target, clinical data and gold are excluded. "PUBLIC_SYNTHETIC" is an operator classification, not automatic content declassification.

## Client and model profile
Use configs/model_gateway/Profiles_v0.1.json; copy to a new profile file when changing the model. Explicit provider + model ID, no auto/latest/default or silent fallback. AGY uses its native print client with plan+sandbox; Codex native exec uses ChatGPT login, read-only, ephemeral, stdin and last-message file; Cursor native print uses ask+sandbox and JSON result. Native ACP is a future transport adapter, not tested by this code. qwen_local/openai_compatible and Jev are reserved, disabled profiles; Jev has a distinct decide contract, not an implemented request handler.

## Actual synthetic workflow
On node01, run:
    python3 -B src/model_gateway/gateway.py prepare --batch P45-SMOKE-001 --cases configs/model_gateway/P4SyntheticCases_v0.1.json --profiles configs/model_gateway/Profiles_v0.1.json

On Mac, in /Users/zhangcd/Codes/NutriModelGateway (installed exact source gateway.py):
    python3 -B gateway.py pull --batch P45-SMOKE-001 --pack-sha <server-pack-sha>
    python3 -B gateway.py mock --batch P45-SMOKE-001 --pack-sha <server-pack-sha>
    python3 -B gateway.py push --batch P45-SMOKE-001 --pack-sha <server-pack-sha> --kind mock

On node01:
    CUDA_VISIBLE_DEVICES='' python3 -B scripts/a28_p45_gateway_audit.py --batch P45-SMOKE-001 --pack-sha <server-pack-sha> --kind mock

The mock path uses fixed synthetic fixture responses, never a real model. For a real synthetic batch choose a fresh batch ID (not a completed mock batch), seal exact model profiles and tasks; PI/operator must explicitly attest existing subscription login, disabled paid overage/fallback, external processing and visibility of synthetic prompts in argv. Only then create Approval.json on node with the following flags and explicit repeated --task-id entries:
    python3 -B src/model_gateway/gateway.py approve --batch <NEW-BATCH> --pack-sha <sha> --task-id <profile--case> --confirm-subscription-login --confirm-no-paid-overages --approve-external-synthetic --approve-synthetic-argv
Mac pull with --approval-sha <sha> retrieves approved pack/approval; run gateway.py live then push --kind live. Limits: at most 10 cases, 30 tasks, explicit approved subset, sequential and no automatic retry. Live batch reservation is exclusive. If interrupted, preserve DispatchIntent and any sealed response, reconcile manually, never rerun same batch or assume a failed transport means a failed model call. New CLI versions/flags need fresh preflight. No raw CLI stderr/credential-bearing diagnostics exported; only hashes of stdout/stderr and final model output. Raw completions are not edited or retried. Native CLI timeout may have already consumed quota. Stop later tasks on first failed/uncertain execution.

## Scientific comparability
Same exact task message bytes, framed into same native CLI user text. Not identical provider system-message semantics, hidden agent context, reasoning budget, token limit or decoder parameters. CLI mode requests sandbox and no tool calls; it is not a proven OS-level isolation of every provider. A tool activity observation invalidates the run for evaluation; unavailable tool telemetry and backend version remain unknown. Native CLI tests are system/client-level development comparisons, not model-only causal scaling experiments. No API-key variables forwarded, no paid API fallback implemented, no inferred billing or model identity. Actual subscription overages must be checked/attested by owner. Report cost null/UNAVAILABLE. P4 structural audit is not semantic correctness, mapping, reference scoring or publication.

## Versioning
Preserve old P4.2-P4.4 results. New profiles, batches, model responses and approvals are immutable. Node run data under ignored runs/model_gateway. Only synthetic cases, adapter code, config, tests and protocol belong in Git. Mac is a direct byte-pinned deployed copy; update only via reviewed version. No automatic model installation, account edits or background daemon.
