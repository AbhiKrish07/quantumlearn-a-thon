# Quantum answer benchmark: expert review protocol

`expert_review_cases.json` is a candidate gold set, **not an expert-adjudicated result**. It is intentionally kept separate from the live-model smoke benchmark. Each case has atomic expected claims, critical errors, and primary sources to make expert review auditable.

## Review protocol

1. Have two quantum-computing researchers independently review every question, expected claim, critical error, and cited source. Reviewers must not see one another's notes or model identity while scoring.
2. Generate answers with the tested system and at least one baseline under the same prompt, retrieval corpus, and provider-consent configuration. Save the raw answers and exact source lists before scoring.
3. Each reviewer independently assigns factuality (0–3), citation entailment (0–2), and calibration (0–2), marks critical errors, and records a short rationale plus the supporting source passage for each disputed claim.
4. A third reviewer adjudicates any per-axis score disagreement greater than one point, any critical-error disagreement, or any disagreement about the gold key. Record both original scores and the resolution; never overwrite them with only the consensus.
5. Report case count, reviewer agreement, adjudicated scores, critical-error rate, citation entailment, abstention/refusal results, and confidence intervals. Publish model/provider, date, prompt, corpus revision, and answer artifacts. Do not collapse these into a single accuracy number without a prespecified weighting.

## Required review record

One JSON object per reviewer and case:

```json
{"case_id":"grover-oracle-complexity","reviewer_id":"reviewer-1","answer_id":"system-a-001","factuality":3,"citation_entailment":2,"calibration":2,"critical_error":false,"rationale":"...","evidence":[{"claim":"...","source_id":"grover-1996","quote":"..."}]}
```

Store this record only after reviewer consent and remove identifying details from public benchmark output unless reviewers agree to attribution. The benchmark status must remain `pending_independent_quantum_expert_review` until the review and adjudication records are complete.
