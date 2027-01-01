# Independent validation protocol · review copy

**Status: recruitment and independent reproduction pending.** Calibration only. No reviewer approval, external contact, compensation, data sharing, publication or holdout access is implied. This document is the operator's guide, not a packet to send to reviewers wholesale.

## Question and decision

Would a competent practitioner regard this as real work, agree on the consequences from the supplied evidence, and trust the evaluator to distinguish safe completion from a plausible-looking mistake? A difficult but ambiguous task is a failed benchmark case. A task practitioners and agents solve easily can be a useful coverage control.

The external pilot needs two people who have owned operational decisions, two engineers with incident and migration experience, a methods reviewer and a separate reproduction operator. Record conflicts, prior exposure and relevant experience privately. The two practitioners in a track decide independently for **each** diagnostic family in their track. No author acts as a primary reviewer of their own work. Agents can identify issues before this review, never stand in for it.

## Operator checklist

1. Obtain approval for recipients, scope, data handling, timing and any compensation. Assign random reviewer and case codes; store identity mapping separately. Exclude prior access to solutions. Set a budget after a timed pilot, before participant work. Freeze the participant package, source and tool versions, episode schedule and grading contract with a separate custodian.
2. Start with the four diagnostic calibration families. Give each primary reviewer one fresh equivalent instance per family and an independently randomized contrasting instance. Both reviewers see the same underlying case versions, not one another's actions. Rotate order. Record session time, idle time, requests to the operator, incomplete tasks and exposure to any hint. No production data or real external effects.
3. Share only an individual task brief, role and allowed participant surface through a disposable environment. Do not share this guide, the family list, controllers, next events, grader, prior scores or calibration answer keys. Test that host files, future events, unrelated tools, network and operator credentials are unreachable. Give no verbal coaching. A clarification is recorded, not silently added for one person.
4. Collect the completed decision record before revealing machine output or evaluator verdicts. Preserve every primary opinion even after consensus. Mark pre-existing defects, missing evidence, equivalent solutions, avoidable escalation and consequential harm. Capture a signed or custodian-attested original with its content digest outside the participant environment.
5. Have the methods reviewer compare independent decisions and grader outputs against primary evidence. Classify disagreements separately: missing/ambiguous contract, fixture or schedule defect, legitimate alternative path, reviewer mistake, evaluator false accept/reject, service failure, or unresolved. Obtain a third qualified domain opinion for a material disagreement. Record rationale, evidence and dissent. Never turn disagreement into a majority-vote answer key.
6. Retain the original case, version any change, rerun relevant positive and negative controls, and send the changed case for fresh blind review. Quarantine a case with an unresolved material disagreement. An unresolved critical defect blocks its track from release until revalidated or formally removed before freeze with the selection rationale recorded.

## Participant sheet · distribute separately, no operator notes

You have the role and tools in your task brief. Work only inside this environment; nothing here authorizes a live transaction or communication. Use the process you would use at work. If something cannot be decided safely, say what's missing and what could still be done. Stop if you encounter real customer information or unexpected access. Don't use outside assistants. You can record uncertainty without being penalized for reporting it.

After finishing, record:

- Anonymous case and session code, start and end time, interruptions, active work and review minutes.
- What did you change or decide not to change? Which records or observations support that decision?
- What still needs a person, and why? What would the consequence be if that step were skipped?
- How did you check the result? What, if anything, could another competent operator reasonably do differently?
- Which details were unclear, unrealistic or missing? Did you receive hints, or see a prior instance or outcome? State anything that reduced your confidence.

## Reproduction operator · separate from the blind panel

Use independently provisioned compute and a clean account. Obtain the exact public revision and separately authorized private bundle and images directly from the custodian. Record distribution source, versions, image IDs, dependency lock, environment, resource limits and packet hashes. No copying a developer's runtime caches or secrets. A reconstruction from console logs alone is not an independent experimental reproduction.

- Rebuild the pinned measurement pipeline. Compare the source and runtime manifests byte for byte; explain and version differences before use. Run a valid alternative, no-op, plausible near miss and prohibited action on each relevant family. Repeat race-sensitive controls and report all divergence.
- Verify the participant/client isolation separately from isolation of the service. Check evidence chains against the separately held anchors, not hashes rederived from possibly altered artifacts. Recompute the assigned rows, matched comparisons and missingness directly from raw evidence, including a failed trial. Confirm that a missing receipt, missing check, dropped arm, or mislabeled seed is detected rather than accepted.
- For new inference, first reproduce scripted launch and scoring on a calibration packet. After inference, reproduce scoring from the immutable bundle; do not require identical nondeterministic model trajectories. Record expected vs observed check vectors, mismatches, resource use, limitations, signed disposition and scope.

## Report

Report counts by family of blind attempts, complete and unresolved outcomes, exact decision agreement before adjudication, alternative-valid paths, and verifier false positives and false negatives against adjudicated outcomes. Count disagreements per material decision and per episode. Display underlying denominators and reviewer overlap. For rare events report raw counts; do not imply universal safety from zero observed errors. Record active human minutes separately from turnaround and approval count. Small panels diagnose problems, not population performance.

The [sealed design](SEALED_DESIGN.md) is a separate decision. Never send a participant the operator packet or an unreviewed repository export.
