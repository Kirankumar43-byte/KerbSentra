# Sigma compatibility

**Status:** Implemented and verified for Phase 5. Only the subset below is accepted; commands, results, limitations, and risks are recorded in [PHASE_5_REPORT.md](PHASE_5_REPORT.md).

## 1. Compatibility claim

KERBSENTRA implements a **narrow, deterministic Sigma-compatible subset**. It is not full Sigma compatibility and must not be described as such.

A Sigma rule is accepted only when every field, expression, modifier, logsource mapping, and condition is in the documented subset. Anything else is rejected with a stable validation error before storage or evaluation.

## 2. Accepted rule shape

Accepted top-level fields:

- `title`, `id`, `description`, `status`, `level`, `tags`, `references`, `author`;
- `logsource` with supported product/category/service values;
- `detection` with named selections and one `condition`;
- optional `falsepositives`, `fields`, and KERBSENTRA provenance extensions prefixed `x-kerbsentra-`.

Accepted detection values:

- string, number, boolean, or list of scalars;
- mappings of exact-match field conditions;
- keywords are not accepted because KERBSENTRA has no raw-message field.

Accepted condition grammar:

- selection identifiers;
- `and`, `or`, `not`;
- parentheses for grouping;
- `1 of selection*`, `all of selection*`;
- `1 of them`, `all of them`.

## 3. Accepted field mappings

Sigma field names are mapped explicitly to normalized fields or `attributes` keys. No dynamic property traversal is allowed.

| Sigma field | Normalized target |
| --- | --- |
| `EventID` | `event_code` |
| `Channel` | `attributes.channel` |
| `Provider` / `Provider_Name` | `attributes.provider` |
| `TargetUserName` | `identity_name` |
| `SubjectUserName` | `target_identity_name` |
| `Computer` / `ComputerName` | `asset_name` |
| `IpAddress` / `SourceIp` | `source_ip` |
| `CommandLine` | `attributes.command_line` |
| `Image` | `attributes.image` |
| `ParentImage` | `attributes.parent_image` |
| `LogonType` | `attributes.LogonType` |
| `Status` | `attributes.Status` |
| `SubStatus` | `attributes.SubStatus` |
| `TargetLogonId` | `session_ref` |
| `rule.level` | `attributes.rule_level` |

Unsupported fields produce `sigma.unsupported_field`. Unsupported logsource mappings produce `sigma.unsupported_logsource`.

## 4. Explicitly unsupported

- `|re`, `|contains`, `|startswith`, `|endswith`, `|base64`, `|cidr`, `|expand`, `|fieldref`, `|exists`, `|windash`, and any unknown modifier.
- Aggregation expressions such as `count() > 5`, `near`, `timeframe`, and selection-relative count syntax.
- Nested selections, lookup tables, correlation rules, and regex matching.
- Arbitrary Python, JavaScript, templates, shell commands, imports, or code execution.
- Raw event field access that is not present in the normalized schema.
- Full Sigma rule families whose required telemetry is not normalized by Phase 4.

Unsupported conditions produce `sigma.unsupported_condition`; unsupported structure produces `sigma.invalid_structure` or `sigma.invalid_detection`.

## 5. Evaluation semantics

- Evaluation is lowercase-insensitive only for boolean operators; field values are exact scalar comparisons.
- Lists mean membership/equality against any listed scalar.
- `not` applies only to a supported selection or parenthesized expression.
- Missing mapped fields evaluate to `not_evaluable`, never to `false` and never to a match.
- Rule-level required sources and fields are checked before expression evaluation.
- The same bounded replay and evidence rules apply to Sigma-backed and native rules.

## 6. Provenance and versioning

Each accepted Sigma import records:

- original rule text;
- source attribution, optional reference URL, and author;
- imported rule id and version;
- canonical converted condition and field mapping;
- content SHA-256 of the original text and canonical converted body;
- validation status and unsupported reasons when rejected.

Imported rules are disabled on creation. An administrator must explicitly publish a version and enable the rule.

## 7. Validation tests

Phase 5 tests cover:

- a valid Windows 4624 selection;
- `and`, `or`, `not`, `1 of`, and `all of`;
- unsupported modifiers, aggregations, fields, logsource, and condition syntax;
- missing-field `not_evaluable`;
- deterministic replay with synthetic fixtures;
- provenance/hash preservation;
- rejection of code-like strings and non-data YAML structures.
