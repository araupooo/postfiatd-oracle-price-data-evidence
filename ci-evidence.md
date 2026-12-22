# Archived CI run evidence

Repository: https://github.com/araupooo/postfiatd-oracle-price-data-evidence
Evidence commit for both runs: 0924cee (full SHA recorded in submission)
Pinned upstream postfiatd commit: 0085a1ff885d6a446369cf73a4430f75af22be55

## evidence workflow (ci.yml), push run

- Run: https://github.com/araupooo/postfiatd-oracle-price-data-evidence/actions/runs/51154678071
- Run ID: 51154678071, Run #2
- Conclusion: SUCCESS, total duration 12s, verify job 6s
- Job: https://github.com/araupooo/postfiatd-oracle-price-data-evidence/actions/runs/51154678071/job/157984012307
- Steps succeeded: Set up job; Run actions/checkout@v4; Run harness;
  Verify upstream postfiatd pin; Verify manifest; Tamper detection;
  Clean-clone check; Post Run actions/checkout@v4; Complete job.
- Harness totals from committed logs: 29/29 cases, overall_pass true,
  constants SHA-256
  b80ed00c6cdbdcf4aa198a66bad2e4926eec01ddaa01dfe6e16951ef50d960b4
  (logs/harness.json, logs/harness.log)

## tamper-abort-expected-failure workflow, manual dispatch

- Run: https://github.com/araupooo/postfiatd-oracle-price-data-evidence/actions/runs/51154846307
- Run ID: 51154846307, Run #1
- Conclusion: FAILURE as expected, total duration 11s, job 5s
- Annotation: "tamper-abort — Process completed with exit code 1."
- Failed step: "Tamper one byte then verify manifest (expected to FAIL)"
  (.github/workflows/tamper-abort.yml lines 9-15; line 12 appends one
  byte to a copy of REPORT.md, line 15 runs sha256sum -c)
- sha256sum output lines for that step:
  REPORT.md: FAILED
  INDEX.md: OK
  harness/model.py: OK
  scripts/verify-upstream-pin.sh: OK
  logs/harness.json: OK
  logs/harness.log: OK
  clean-clone-transcript.txt: OK
  sha256sum: WARNING: 1 computed checksum did NOT match

## Manifest ordering in ci.yml

Step order: Run harness (writes only harness-output.json at repo root;
does not regenerate evidence logs or MANIFEST.sha256), Verify upstream
pin, Verify manifest (sha256sum -c MANIFEST.sha256), Tamper detection,
Clean-clone check. No step regenerates the manifest or committed logs.
