# Identity risk engine

**Status:** Implemented for Phase 7 over stored records. Deterministic and evidence-backed; no AI.

The engine builds on the inventory from [PHASE_6_REPORT.md](PHASE_6_REPORT.md) and the alert evidence rules in [DETECTION_ENGINE.md](DETECTION_ENGINE.md). API conventions are in [API_DESIGN.md](API_DESIGN.md), evidence trust boundaries are in [THREAT_MODEL.md](THREAT_MODEL.md), and verification results are recorded in [PHASE_7_REPORT.md](PHASE_7_REPORT.md).

## 1. Scope

Phase 7 adds deterministic identity risk calculation over stored records. It reads identities, normalized events, alerts, correlations, and privilege observations that already exist in PostgreSQL. It does not collect telemetry, create alerts, write to a directory, or contact a model.

A risk result is a trace to record IDs and configuration versions. It is **not** a probability of compromise, an AI explanation, analyst feedback, or a response decision. No code path connects a score to account disabling, IP blocking, or any other action.

## 2. Inputs and boundaries

- Identity inventory rows supply display data, `privilege_tier`, `kind`, and `last_logon_at`.
- `normalized_events` supply time-bounded event indicators. Phase 5 text fields and additive identity/asset links are both readable; no raw payload is read.
- Alerts supply recent alert-count and severity indicators. Alert rows must already have normalized-event evidence from the detection engine.
- Correlation rows supply the `correlated_evidence` indicator only when `basis` is `observed`.
- `identity_privilege_observations` supply privilege-change and group-membership evidence. Unsupported privilege claims remain unknown rather than being invented.
- Records are bounded by the configured risk window, recent-alert window, and analytics event/alert caps before evaluation.
- Missing telemetry is never treated as a clean result. It produces `insufficient_telemetry` status and a low sufficiency value.

## 3. Calculation pipeline

1. Resolve the identity and load bounded events, alerts, correlations, and privilege observations from stored records.
2. Apply the window filters using `occurred_at`; records without a usable time are excluded from windowed indicators.
3. Evaluate each indicator against the loaded records. Event and alert IDs are consumed at most once so duplicate evidence cannot inflate the score.
4. Sum configured integer weights for the surviving indicators and cap the result at 100.
5. Derive category, status, sufficiency, calculation version, and config hash.
6. Persist a snapshot plus one row per indicator, using a stable dedupe key so identical recalculations do not create duplicate rows.

Evaluation is synchronous, pure with respect to the supplied records and config, and ordered deterministically. The calculation module is `backend/app/analytics/risk.py`; the calculation version is `phase7-risk-v1` at `backend/app/analytics/risk.py:8`.

## 4. Indicators and explanations

Indicator keys are `auth_failures`, `success_after_failures`, `multiple_alerts`, `high_severity_alert`, `privileged_identity`, `privilege_change`, `account_creation`, `multi_endpoint`, `suspicious_powershell`, `kerberos_suspicious`, `correlated_evidence`, and `dormant_activity`.

Each explanation row records:

- stable indicator key and human-readable label;
- integer contribution from configuration;
- reason text derived from counts, times, or inventory classification;
- typed evidence references such as `event`, `alert`, `identity`, `correlation`, or `privilege_observation`, each with a record ID;
- observation kind `observed` or `potential`.

`privileged_identity` is `potential` because it comes from inventory classification. Event-derived and observed-correlation indicators are `observed`. Explanations contain record IDs, reason text, and counts only; no raw payload, credential, token, or model-generated text is returned.

## 5. Scores, categories, status, sufficiency

- `score` is the capped sum of indicator contributions, from 0 to 100.
- `category` is `Low`, `Guarded`, `Elevated`, `High`, or `Critical`, based on configured thresholds.
- `status` is `observed` when any indicator is observed, otherwise `potential` when any indicator is potential, otherwise `unknown` when windowed events have an unknown outcome, otherwise `insufficient_telemetry`.
- `sufficiency` is `insufficient`, `limited`, `moderate`, or `strong`, derived only from evidence count and indicator count. It is a data-coverage statement, not a confidence or compromise probability.
- Status and sufficiency are independent: a high score with one indicator stays `limited`, and an identity with no usable data can be `insufficient_telemetry`.

## 6. Persistence and immutability

Migration `0007_phase7_identity_intelligence` adds `identity_risk_snapshots` and `identity_risk_indicators`.

- `identity_risk_snapshots` stores the identity FK, score, category, status, sufficiency, calculation version, config hash, window, evidence count, data class, and calculated timestamp. Constraints restrict score to 0–100 and validate the status and sufficiency enums.
- `identity_risk_indicators` stores the snapshot FK, key, label, contribution, reason, JSONB evidence, and observation kind. It is unique by `(snapshot_id, key)`.
- A snapshot is unique by `dedupe_key`. Recalculation inserts only snapshots whose dedupe key is not already stored; it does not rewrite or delete existing snapshots or indicators.
- Profile reads expose snapshot history ordered by calculated time, so the config hash and version that produced each result remain auditable.

## 7. API surface

All routes are under `/api/v1` and use the shared bearer-token, validation, error-envelope, pagination, and audit conventions in [API_DESIGN.md](API_DESIGN.md).

| Route | Permission | Purpose |
| --- | --- | --- |
| `GET /api/v1/analytics/identity-risk` | `identities.read` | Paginated risk overview with category/status filters. |
| `GET /api/v1/identities/{identity_id}/risk` | `identities.read` | Profile with breakdown, evidence, and snapshot history. |
| `POST /api/v1/analytics/risk/recalculate` | `analytics.replay` | Bounded deterministic recalculation; audited. |

Read routes are available to roles holding `identities.read`. Recalculation requires `analytics.replay`, granted only to Super Administrator and SOC Administrator. The server enforces permissions; UI controls are not authoritative.

## 8. Configuration and versioning

`backend/app/analytics/config.py` builds a frozen `AnalyticsConfig` from settings and computes a deterministic SHA-256 `config_hash` over sorted weights, thresholds, windows, minimum counts, dormant days, privileged tiers, correlation windows, and baseline parameters. The hash is stored with every snapshot so a result can be tied to the exact configuration that produced it.

Changing weights or thresholds produces a new hash and therefore a new dedupe key on the next recalculation. Older snapshots remain readable with their original version and hash. The calculation version is independent of the config hash: `phase7-risk-v1` identifies the algorithm, and the hash identifies its parameters.

## 9. Security impact

- Risk input is limited to already-authorized stored records; no new data source is introduced.
- Explanations expose record IDs and reason text, not raw payloads or secrets, and remain subject to the existing read permissions.
- Recalculation is bounded by configured event/alert caps and writes an audit record with actor and source IP.
- Inferred correlation data cannot become an observed risk indicator; only `observed` correlations are consumed.
- Result types are explicit: a score is not a detection, a statistical anomaly, an incident, or an approved action.
- The residual risks in [THREAT_MODEL.md](THREAT_MODEL.md) still apply, including a privileged operator who can alter stored records or hashes.

## 10. Limitations

- No live lab, production telemetry, real identity directory, or Wazuh manager was available. All verification uses labeled synthetic records.
- No AI or Ollama integration is used or claimed.
- This Phase 7 risk engine adds no incidents, case management, response actions, or directory writes; Phase 9 adds case and simulation-response records separately.
- No probability-of-compromise model, learned classifier, or analyst feedback loop exists.
- A score depends on record completeness; missing or unknown telemetry lowers sufficiency and changes status rather than proving safety.
- Risk windows and caps are finite; older or over-limit records are not part of the calculation.
- Verification is local only. No CI pipeline or public deployment was exercised.

## 11. Verification

Backend checks from `backend/`:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
python -m ruff format --check app tests migrations
python -m ruff check .
node node_modules/pyright/index.js
python -m pytest -q
```

Frontend checks from `frontend/`:

```powershell
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```

Phase 7 tests cover deterministic reproducibility, config-hash stability, weight and threshold boundaries, duplicate evidence, status/sufficiency distinction, snapshot idempotency, profile history, RBAC, validation, and audit records. Exact commands, outputs, and any non-failing warnings are recorded in [PHASE_7_REPORT.md](PHASE_7_REPORT.md).
