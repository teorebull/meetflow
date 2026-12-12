# 08 - Evaluation, failure cases, security, and ethics

## What must be measured

MeetFlow's most important error is not an ugly summary. It is an **incorrect historical claim presented as fact**. Evaluate each stage separately.

| Area | Metric / measurement | Critical failure |
| --- | --- | --- |
| Extraction | Precision, recall, F1 for commitments/decisions/blockers | Treats suggestion as promise |
| Slot extraction | Accuracy of actor, deadline, task, status; unknown handling | Fabricates owner/date |
| Cross-meeting resolution | Accuracy of linking new statement to prior commitment | Merges unrelated commitments |
| Change classification | Precision/recall for deadline/status/owner/reversal | Calls discussion a finalized reversal |
| Explicit reason attribution | Precision and unsupported-causality rate | Says "because" without explicit support |
| Retrieval | Source recall@k for gold evidence | Omits the meeting that proves a change |
| Citation quality | Valid-reference rate and human-supported-claim rate | Invented/cross-workspace citations |
| Answering | Exact factual correctness; appropriate abstention | Definitive answer when source is silent |
| Processing | Idempotency, latency, request cost and error recovery | Duplicate events on reimport |

## Baseline acceptance gates (for the tiny deterministic demo)

These are engineering acceptance tests, **not empirical model accuracy claims**:

- 100% of returned evidence IDs resolve to the correct workspace's segments.
- 0 unsupported explicit-cause claims in the four-meeting gold set.
- 0 duplicate events after repeated identical import.
- 100% exact answers for the deterministic gold questions specified in `11_demo_scenario_and_gold_answers.md`.
- Unknown data remains unknown; ambiguous identity must be reviewable.
- Before turning on external action adapters, a human must confirm exact recipient/destination and content.

For probabilistic models, report actual measured metrics on larger, varied held-out cases. Do not promise perfect performance or use uncalibrated model self-confidence as a reliability score.

## Gold-standard fixture design

Include a small benchmark with:

- explicit commitment (`I will finish pagination by Friday`);
- mere suggestion (`we might add pagination someday`);
- explicit dependency vs implicit topical co-occurrence;
- speaker alias across meetings (`Anna`, `A. Soler`) with manual identity resolution;
- contradictory/ambiguous due dates (`next Thursday`) with correct meeting timezone;
- commitment cancellation, task handoff and decision reversal;
- negative case: two people discuss a problem but **do not** agree it caused a delay;
- repeated identical import, revised transcript, and corrected speaker name;
- query asking for fact not present in the workspace;
- question with no valid citation in retrieved evidence.

## Threat model and safeguards

1. **Prompt injection in transcripts:** user-provided meeting text is untrusted data. Do not execute instructions embedded in it.
2. **Privacy leakage:** default to local processing; remote inference is explicit opt-in and should show what data will be transmitted.
3. **Overbroad search:** queries must filter workspace; multi-user releases need authorization at query *and* evidence-link resolution.
4. **Sensitive reputational impact:** a wrongly attributed commitment can unfairly affect a colleague. Corrections and review must be central.
5. **External write errors:** duplicate GitHub issues or accidentally sent mail can be consequential; require review, exact destination confirmation, and idempotency.
6. **Model unreliability:** malformed structured output, attribution errors, hallucinated sources, unsupported causal language, multilingual issues.
7. **Retention:** provide deletion and export controls; don't indefinitely retain raw voice recordings without a justified policy.

## Data protection and recording

Audio recordings, identifiable voices, names, and meeting statements may be personal data. EU GDPR rules can apply even to a free app. A lawful basis, transparent notice, data minimization, access controls, appropriate retention, and deletion/export processes matter. **Employee consent may not be freely given in an employment relationship; never assume consent is the right legal basis.** Consult the relevant employer policies and legal/privacy expertise before processing real workplace material.

For development, **use synthetic meetings only**. Never share real employer or client material with personal AI subscriptions, public repos, or external services without authorization.

Official starting references: EDPB [Data protection basics](https://www.edpb.europa.eu/sme/learn-the-basics/data-protection-basics_en), [Lawful processing](https://www.edpb.europa.eu/sme/be-compliant/process-personal-data-lawfully_en), [Privacy by design](https://www.edpb.europa.eu/sme/be-compliant/be-compliant_en).

## Product ethics

- Don't score employees by "promise keeping," productivity, reliability or personality.
- Present only sourced project-history statements; distinguish meeting record from truth outside the meeting.
- Provide clear "correct interpretation" and "not established" pathways.
- Don't attribute causes or motives from chronology alone.
- Avoid covert recording/capture features.

## Portfolio proof

Ship an evaluation report alongside the app showing dataset creation, examples of failures, actual metrics, source-citation correctness and benchmark changes between model/provider configurations. This shows more AI Engineering depth than an impressive demo alone.
