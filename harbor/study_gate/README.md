# Harbor study gate · evidence lint only

Default disposition: **HOLD**. `check.py` is read-only. Exit 0 means only that
supplied metadata passed the checks and its referenced files matched their stated
digests. It does not grant holdout access, authorize contact or spending, approve,
seal, or release a study. Human signoff stays outside the program.

Use [the review protocol](../REVIEW_PROTOCOL.md) and [sealed design](../SEALED_DESIGN.md)
as the governing documents. Keep all real records and supporting files in an
access-restricted, ignored run directory. Do not put reviewer identities, holdout
scenarios, reserve assets, or signed records in this public directory.

## Run

```sh
uv run --offline --frozen python -B harbor/study_gate/check.py \
  harbor/runs/research-v3/gate/empty-records.json --evidence-root harbor/runs/research-v3/gate
uv run --offline --frozen python -B harbor/study_gate/verify.py
```

Exit 1 means missing or inconsistent evidence; exit 2 means unreadable or invalid
JSON, including duplicate keys. All block readiness. `verify.py` checks the CLI
and components with real files, including the empty state, the digest of this
README, digest drift, malformed types and paths, symlinks, empty files, and FIFOs.
It does not create a reviewer roster, approval, or signoff.

## Data dictionary

Use `blank-record.json` as an intentionally incomplete form. Duplicate the review
row for each applicable case, not just one per track. IDs and versions are
non-placeholder tokens using letters, digits, dots, underscores and hyphens (up
to 128 characters, starting with a letter or digit). Use pseudonyms, not names.
ID collision checks ignore letter case; the controlled version must match exactly.

- `controlled_version`: exact version of the package under review.
- `review_records`: `stage` (`calibration` or `holdout`) and `track` (`ambient`
  or `seam`); both stages require both tracks. Include a unique `case_id`,
  stable `family_id` and `lineage_id`, the exposure fields below, and matching
  `artifact_version`. Attach evidence references for `artifact`, `preregistration`,
  `criteria`, `custody`, `budget`, `operator`, and `adjudication_evidence`.
- `primary_decisions`: exactly two independent human primary decisions per review
  case. Each entry has a distinct `reviewer_id`, `role` (`business` for Ambient,
  `engineering` for Seam), `decision` (`accept`, `reject`, or `uncertain`), and
  digest-checked references for `qualification_ref` and the original `record`.
  These files do not by themselves establish that a reviewer is qualified or independent.
- `final_disposition`: `accepted` requires two primary accepts. A rejection or
  uncertainty in the primary record cannot be changed to ordinary acceptance;
  `override_accepted` requires separate `override_rationale` evidence. Keep both
  primary decisions and record the protocol's methods review, any required third
  domain opinion, and rationale in the adjudication evidence. `rejected`,
  `override_rejected`, and `unresolved` always block. `material_disputes` must be
  `none_open` regardless of disposition. Leave the override reference blank or
  omit it when there is no override.
- `inventory`: at least one entry each for `development` and `reserve`, with one
  row per family in each inventory; record only `stage`, `family_id`,
  `lineage_id`, exposure fields, `provenance`, and `custody`. Inventory references
  must point to **metadata-only** supporting files, never reserve case contents,
  reviewer solves, or per-case decisions. Do not open reserve cases to satisfy
  this lint. Exact family and lineage IDs may not overlap across stages.
- `exposure_status` and `exposure_history`: state `exposed`, `unexposed`, or
  `unknown` accurately and attach a digest-bound history reference in every row.
  Known development/calibration exposure should be recorded as `exposed`, not
  relabeled; uncertainty there must be documented. Holdout and reserve block on
  `exposed` or `unknown`. The recorded holdout status concerns prior or
  compromising exposure, not the authorized blind review documented in the
  review packet. Reserve must remain unopened; its history is custody metadata.
- `attestations`: one `methods` and one separate `reproduction` entry, each with
  `reviewer_id`, `disposition: "attested"`, and a `record` evidence reference.
  Reviewer IDs may not cross roles; no agent substitutes for a person.
- `signoff`: reference to the externally recorded human signoff. The lint never
  generates it or verifies a signature.

## References and limits

Every evidence reference is an object with `path` and `sha256` (64 lowercase
hexadecimal characters). Paths consist of clean relative filename components
beneath the selected root: no `.` or `..`, repeated separators, placeholder
components, or symlinks. The root may not traverse `..` or symlinks either. Files
must be regular and nonempty, not whitespace-only. The tool hashes bytes locally
without interpreting or executing evidence. A digest mismatch blocks; the
custodian still must compare digests against separately held anchors. Changing
both evidence and its declared digest is not detectable by this lint alone.

People must verify qualifications, conflicts, actual independence and provenance,
near-duplicate or mislabeled lineages, source rights, adequate validation and
sampling, custody and budget authority, the substance of adjudication, and that
supporting files really are metadata-only where required. The tool cannot certify
any of those things. Section minima check presence, not study size or statistical
adequacy. Missing or failed evidence remains HOLD.
