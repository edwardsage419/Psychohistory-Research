# v0.12 训练准备 | Sparse structured ranker

**Status** — Offline preflight and fixture inference. Base `1921d823`, integrated checkout `610b97c1`, local `origin/main` `b669944e`. No fitting, corpus acquisition, independent holdout access, deployment, or runtime admission was performed.

## Method and boundaries

A query groups candidate structures, such as alternative attachments or labeled spans. The upstream producer supplies stable candidate IDs and sparse numeric features from observable input. Labels identify supported candidates during preparation. Keep the meaning of every feature fixed under `sparse-structured-v1`. Candidate generation and label alignment are upstream tasks. If an example is ambiguous, labels are incomplete, or the generator misses all supported structures, route it to coverage review before forming binary pairs. Preserve these misses in the generator coverage denominator.

A candidate receives `s(c) = w·φ(c)`. For each positive and negative candidate in a train query, preflight can emit the sparse difference `Δ = φ(c⁺) − φ(c⁻)`. A proposed future objective is mean `softplus(-w·Δ)` plus `λ‖w‖²/2` for fixed or development-selected `λ`. The preparer emits every pair, so queries with more pairs carry more weight under that mean. Fitting is available only through the separate offline command described below. Python callers can stream differences with `training_pairs(prepare(bundle, receipt))`. The CLI's `--emit-pairs` materializes them for small local checks.

Sort by decreasing score, breaking ties by candidate ID. The distance-only fixture uses `distance: -1`. The cue fixture adds `cue: 3`. For the supplied candidates, the cue artifact ranks `cue` first with 1.0. Rollback restores `near` first with −1.0. A cue inside a quotation or negated clause can favor an unsupported structure. A missing correct candidate cannot be recovered by scoring. Scores convey ordering without probabilities or authority over semantics, facts, constraints, or decisions.

## Data-track source and preparation gate

MASSIVE 1.1 is the public, CC BY 4.0 corpus candidate from the data-track readiness record. Use `zh-CN` for a future auxiliary intent/slot task. Professional translations of single-turn assistant commands provide intent and slot supervision. They have limited coverage of cross-turn context, evidence, obligations, and real personal decisions. The track verified the publisher's data-license statement and recorded the 1.1 archive and repository reference `f966f21846043aabef9b0f974fa7970027f43738`. Exact archive bytes and archive-specific license remain pending. The track also recorded Chinese GSDSimp for syntax diagnostics, with separate underlying text rights still open. CrossWOZ requires clarification of dataset-specific terms. [Data-track readiness record](../../../research/decision_hub/2026-11-25-autonomous-language-data-resource-readiness.md) · [Publisher's release and license](https://www.amazon.science/blog/amazon-releases-51-language-dataset-for-language-understanding) · [Dataset paper](https://aclanthology.org/2023.acl-long.235/) · [Pinned source README](https://github.com/alexa/massive/tree/f966f21846043aabef9b0f974fa7970027f43738) · [1.1 archive](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz)

Before real preparation, the data track must review the exact archive and its data license for the proposed use, measure both SHA-256 hashes, and retain attribution, license link, and change notices. Build a local normalized bundle from upstream train and dev. Keep the original semantic utterance ID as `source_group` across translations and variants. Assign `family` using shared scenarios or templates before splitting. Audit near duplicates and shared template families upstream. Keep publisher test and any independently managed evaluation data outside the bundle. Build candidates from observable text before joining gold intent and slot labels. Record the source-to-row transformation, generator version, alignment failures, and coverage before any authorized fit. This delivery consumes prepared bundles. It includes no raw MASSIVE adapter.

The schema accepts both train and dev, and rejects other split labels, repeated normalized query IDs, and cross-split matches on family, source group, or normalized text. Normalization applies NFKC, case folding, and whitespace collapse. This catches declared grouping and exact normalized duplicates. The gate depends on correctly assigned provenance and does not discover semantic near duplicates or relabeled files.

A real bundle must match the exact `MASSIVE_SOURCE` declaration and carry a local license receipt containing `source`, `archive_sha256`, `license_sha256`, `examples_sha256`, `scope` with value `offline_ranker_training`, `reviewer`, and `attribution`. Compute `examples_sha256` with `psychohistory.sparse_ranker.digest(bundle["examples"])`. The software checks receipt shape, scope, and binding to examples. The reviewer attests to the archive and license hashes. The preflight cannot verify the legal determination or archive bytes from a receipt alone. A separate decision is required to authorize training.

## Fixture artifact and rollback

The local SQLite store contains versioned canonical JSON for two hand-authored fixtures, indexed by SHA-256. Reads require an exact match with the built-in fixture and feature-space schema. Activation and rollback use a transaction and compare the caller's expected active digest. Rollback can recover from a corrupt active payload and verifies the preceding artifact before committing the pointer change. Rolling back the first activation clears selection. The CLI uses one artifact snapshot per inference batch. The store is intended for fixture replay and is outside the service and product runtime.

Run from `platform/future_model` using a fresh local database path.

```bash
export PYTHONPATH=src
export PYTHONDONTWRITEBYTECODE=1
ranker() { /workspace/.psychohistory-env/venv/bin/python -m psychohistory.sparse_ranker "$@"; }
fixture=examples/v12_sparse_ranker_fixture.json
store=./ranker-fixture.sqlite
ranker validate "$fixture" --emit-pairs
ranker activate "$store" distance --expect none
ranker activate "$store" cue --expect cfc39baa44728626369148352e5012ea18789213f38aa130429e400dac134ab7
ranker infer "$store" "$fixture"
ranker rollback "$store" --expect c31c85af96a505ee1d81facfc8d7ef33a44c64acda777091cd214db5cc492df0
ranker infer "$store" "$fixture"
```

The focused tests cover split hygiene, missing comparison labels, nonfinite feature values, license receipt binding, train-only pair export, stale activation expectations, artifact integrity, and rollback. The CLI replay emitted one train pair and reproduced the expected ranking change and restoration. These results are engineering evidence. A future, separately authorized evaluation should freeze features and candidate budgets, compare with distance and the current deterministic parser on the same inputs, and report candidate recall, top-k ranking, abstentions, critical semantic errors and resource usage. The independent track should run the frozen comparison under its own custody before any admission decision.

## Verification record

The requested virtualenv with `PYTHONPATH=src` passed 11 ranker tests and 110 tests in the selected ranker, candidate, logic, scoring, quantity, resource, and core suites. The wider platform run excluded the two independent holdout modules and stopped after it stalled without a final result. The focused rollback regression verifies recovery from a corrupt active payload and rejection of a corrupt predecessor.

## Future authorized fitting and development evaluation

`psychohistory.sparse_ranker_fit` offers three offline commands. `check` validates the complete gate and stops. `fit-eval` requires both explicit invocation with `--authorize-fit` and an exact-dataset authorization receipt. `evaluate` verifies a saved model against the same bundle and license receipt, then computes development metrics using the saved weights.

The dataset owner supplies a local JSON authorization receipt with exactly these fields.

| Field | Value |
| --- | --- |
| `schema` | Integer `1` |
| `purpose` | `offline_sparse_ranker_fit_eval` |
| `owner` | The authorizing owner's recorded identity |
| `bundle_sha256` | `sparse_ranker.digest(bundle)` over the full parsed JSON, including row order and source |
| `license_receipt_sha256` | `sparse_ranker.digest(license_receipt)` over the complete parsed license receipt |
| `configuration` | An object with `iterations` in 1–10,000 and finite positive `l2` in 1e-12–1e12 |

The hashes bind canonical JSON content independently of indentation. The gate trusts the locally supplied owner attestation. The owner field and hashes provide an audit record and content binding, with no signature or identity verification. Fixture bundles are ineligible. Maintain receipts under owner control and supply only reviewed public train/dev files.

Use the following commands from `platform/future_model`. Only the `check` and `evaluate` paths are non-fitting. The `fit-eval` example is for a later explicitly authorized run.

```bash
export PYTHONPATH=src
fit() { /workspace/.psychohistory-env/venv/bin/python -m psychohistory.sparse_ranker_fit "$@"; }
fit check --bundle bundle.json --license-receipt license.json --authorization authorization.json --authorize-fit
fit fit-eval --bundle bundle.json --license-receipt license.json --authorization authorization.json --authorize-fit --output offline-model.json
fit evaluate --bundle bundle.json --license-receipt license.json --model offline-model.json
```

The optimizer starts at zero, materializes sparse train differences once, and performs the receipt's number of full-batch gradient steps for the pairwise logistic L2 objective. Its fixed step is `1 / (λ + max‖Δ‖²/4)`. Feature vocabulary and gradients use train pairs only. Development evaluation reports query count, top-1 accuracy, and mean reciprocal rank against distance-only scoring over the same candidate lists. It runs after fitting with no development-based stopping or tuning.

The optional model output is a separate checksummed JSON artifact published to a new path without replacing an existing file. It carries the authorizing receipt and weights. The fixture store and runtime have no loader for this format. No fitting was executed for this delivery. Tests exercised successful authorization through `check`, rejected fit invocations, and replayed development metrics with hand-authored test weights.

## First authorized study on M4 or the existing cloud

Use a frozen candidate generator and sparse features from source spans, relation and dimension compatibility, argument order, scope nesting, and distance. Use MASSIVE Chinese for auxiliary supervision and separately annotated decision scenarios for hard obligations, revisions, ownership, and conditions. The current fixture is a flow check. The first pilot needs 2,000 qualified train queries, 500 disjoint developer evaluation queries, and an independent evaluation managed by the acceptance track. Subsample whole training families at 250, 500, 1,000 and 2,000 queries. Measure positive-candidate recall before scoring, and keep generator misses in end-to-end accuracy.

For a pilot with one verified positive, up to seven negatives and up to 32 nonzero difference features per pair, 2,000 queries yield at most 14,000 pairs and 448,000 nonzero entries. Twenty to fifty optimizer iterations imply roughly 9–22 million sparse margin and gradient visits each. Memory is linear in materialized pairs, nonzeros and feature vocabulary. These are planning estimates. Run each size on one CPU process, record elapsed time, CPU time, peak RSS and artifact size. Use a 15-minute and 2 GiB pilot budget on the existing cloud or M4 16 GB. Stop and reduce pair storage or use minibatch processing if either limit is exceeded. Record critical misses, false proposals, abstention, necessary questions and the edit cost of manual labels alongside top-1 and MRR.

The research hypothesis is a 5 percentage point increase in exact top-1 over deterministic ranking on developer families with novel expression structure. Compare with the same generator under distance ranking and with the v0.11 and v0.12 deterministic parsers at matched authority. Retain the deterministic engine if the candidate recall is insufficient, gains disappear across families, critical hard-constraint/attribution errors increase, or the independent comparison fails its preregistered acceptance threshold. Freeze the selected artifact by digest for independent testing. Offline fitted artifact rollback is selection of a previous frozen digest or removal of the artifact from evaluation. Product activation remains a separate engineering and scientific decision.
