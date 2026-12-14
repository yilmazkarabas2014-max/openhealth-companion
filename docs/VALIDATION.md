# Validation record

Date: 2026-12-14

## Fresh Windows validation

Tested commit: `f0e54b949a429b65933084a02cdc11de7b068cd4` (PR #15 head; merged to main as `6ae84062dcdbba47ea790f1695df83406e955262`).

Environment: Windows, Python 3.12, fresh clone and clean virtual environment.

- Installed dependencies from `requirements.txt`.
- Ran `python -m compileall -q app.py tests`: passed.
- Ran `python -m pytest -q`: **38 passed, no warnings**.
- Added restore rejection regression cases for empty upload, missing ZIP member, unexpected ZIP member, duplicate ZIP member, invalid SQLite payload, tampered encrypted entry ciphertext, and unsupported manifest version.
- Each rejected restore case verifies that the existing unlocked vault remains accessible.

This is automated validation on one Windows/Python environment. It is not a complete manual acceptance test of every UI flow, a cross-platform validation, or an independent security/privacy/clinical review.

## GitHub Actions

The merged commit `6ae84062dcdbba47ea790f1695df83406e955262` passed the post-merge GitHub Actions checks:
- Python tests on Python 3.11, 3.12, and 3.13.
- Analyze Python static analysis.

The PR checks also passed CodeQL, Gitar, and the Python test/dependency-audit workflow. Automated CI is not a substitute for an independent penetration test or human review.

## Remaining verification and release gates

- Independent security and privacy review, including manual penetration testing and a residual-risk report.
- Independent clinical-safety review of intended use, wording, and foreseeable misuse.
- Linux installation, migration, backup, and restore validation.
- Full manual UI acceptance across desktop and mobile browsers.
- Verify backup recovery procedures on supported operating systems before any production-use claim.

Until the independent reviews are completed and accepted, the project remains a prototype. Do not use it for clinical decisions or real/highly sensitive patient information.
