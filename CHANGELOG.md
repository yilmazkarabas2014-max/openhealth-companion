# Changelog

All notable changes to this project are documented here. This project is currently an experimental prototype; entries below describe repository changes and do not imply clinical or production approval.

## Unreleased

- Expanded encrypted backup restore rejection coverage for empty uploads, malformed ZIP contents, duplicate members, invalid SQLite data, tampered ciphertext, and unsupported manifest versions.
- Verified rejected restore attempts preserve access to the currently unlocked vault's existing data.
- Consolidated tested dependency updates for FastAPI, Uvicorn, HTTPX, cryptography, and pytest.
- Updated GitHub Actions checkout, Python setup, and CodeQL actions.
- Added genuine synthetic-data screenshots for vault setup and desktop/mobile dashboards.
- Improved documentation for validation evidence, user setup, release preparation, and known safety limitations.

## 0.2.0 — Prototype baseline

- Added a local-first FastAPI and SQLite health-note organizer.
- Added AES-256-GCM encryption for entry content and scrypt-based passphrase key derivation.
- Added vault setup, login/logout, session expiry, password change, and legacy plaintext migration.
- Added encrypted backup and validated restore.
- Added optional local Ollama term explanations.
- Added loopback-only restrictions, same-origin write checks, security headers, automated tests, dependency auditing, Bandit, CodeQL, and Dependabot.
- Added Windows user guide and validation record.

## Safety status

No independent penetration test, privacy assessment, regulatory assessment, or clinical-safety review has been completed. Do not use this prototype for clinical decisions or real/highly sensitive patient data. See [SECURITY.md](SECURITY.md) and [issue #2](https://github.com/yilmazkarabas2014-max/openhealth-companion/issues/2).
