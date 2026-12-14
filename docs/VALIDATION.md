# Validation record

Date: 2026-12-14

## Fresh Windows validation of current main

Commit tested: `66a5a91e0bb88afd4fda7140d58d34e7caba1a6b`

Environment: Windows, Python 3.12.

- Cloned the current `main` branch into a new temporary directory.
- Created a clean Python virtual environment.
- Upgraded pip and installed all dependencies from `requirements.txt`.
- Ran `python -m compileall -q app.py tests`: passed.
- Ran the complete automated test suite: **31 passed**.
- Test execution completed with one upstream Starlette deprecation warning from its TestClient/httpx integration; no test failed.
- The suite includes the regression test for the first-run health endpoint, encryption-at-rest checks, password change, encrypted backup/restore, legacy migration, loopback restrictions, and local AI failure handling.

This was a clean-install and automated-test validation on one Windows/Python environment. It is not a complete manual acceptance test of every UI flow, a cross-platform validation, or an independent security/privacy/clinical review.

## GitHub CI for the tested commit

The merged health-status fix passed:
- Python tests on Python 3.11, 3.12, and 3.13.
- Python static analysis (Analyze Python).

The PR's CodeQL check also completed successfully before merge. CI is automated evidence, not a substitute for an independent penetration test.

## Remaining verification and release gates

- Independent security and privacy review, including a manual penetration test and residual-risk report.
- Independent clinical-safety review of intended use, wording, and foreseeable misuse.
- Linux installation, migration, backup, and restore validation.
- Full manual UI acceptance across desktop and mobile browsers.
- Verify backup recovery procedures on supported operating systems before any production-use claim.

Until the independent reviews are completed and accepted, the project remains a prototype. Do not use it for clinical decisions or real/highly sensitive patient information.
