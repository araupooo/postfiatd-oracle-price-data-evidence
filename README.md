# Postfiatd oracle price-data set, update, and delete evidence pack

OracleSet (document ID, provider, URI, asset class,
last-update-time window and staleness, price-data series bounds,
base/quote pair and duplicate rules, scale and zero-price handling,
create vs update merge semantics, reserve tiers), price arithmetic
(scale conversion, canonicalisation truncation, aggregate median,
mean, standard deviation, trim, and time-threshold helpers), and
OracleDelete (existence and ownership via the account-scoped
keylet, reserve release, result codes and branch order), with
amendment gating, at a pinned commit.
Evidence: `evidence/2026-12-23-oracle-price-data/` (REPORT.md,
INDEX.md, harness/model.py, scripts/verify-upstream-pin.sh,
unedited logs, MANIFEST.sha256, local-copy transcript; the genuine
clean-clone check runs in CI, not in that transcript). CI:
harness, upstream pin, manifest, tamper detection, clean clone;
separate tamper-abort expected-failure workflow. The archived CI
run evidence file (run IDs, conclusions, key step output) will be
added at the repository root after the CI runs complete; it is not
part of this initial pack.
