# OpenHealth Companion

[![Tests](https://github.com/yilmazkarabas2014-max/openhealth-companion/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/yilmazkarabas2014-max/openhealth-companion/actions/workflows/tests.yml)

**A local-first, open-source organizer for personal health notes and appointment preparation.**

OpenHealth Companion helps people organize notes, questions for clinicians, medication notes, and measurements on their own computer. The optional term explainer uses a locally running [Ollama](https://ollama.com/) service.

> **Not a medical device.** This application does not diagnose, triage, interpret personal test results, recommend treatment, or replace a qualified healthcare professional. AI explanations are general educational text and may be wrong. Never delay urgent care because of this application.

## Features

- Encrypted local vault with AES-256-GCM authenticated encryption for entry content.
- Password-derived key using scrypt; the application does not store the plaintext password.
- First-run vault setup, login, logout, 30-minute in-memory sessions, and password change with data re-encryption.
- Safe migration of the earlier plaintext SQLite schema when the vault is first configured.
- Encrypted SQLite backup and restore with archive validation, SQLite integrity checks, vault-password verification, and atomic replacement.
- Create, list, filter, and delete notes, clinician questions, medication notes, and measurements.
- Optional general health-term explanations through a local Ollama endpoint only.
- Same-origin write checks, loopback Host allow-list, browser security headers, input validation, and automated tests.

## Requirements

- Python 3.11+
- Optional: Ollama installed locally and a model pulled (for example `ollama pull llama3.2`).

## Run (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The documented command binds to loopback only. Do not expose the application or Ollama to a network or the public internet.

On first launch, create a strong passphrase of at least 14 characters. Use a unique passphrase and keep it in a reputable password manager. The passphrase cannot be recovered by the application.

## Encryption and data model

- Entry kind, title, and body are encrypted together using AES-256-GCM with a fresh 96-bit nonce per entry.
- The encryption key is derived from the passphrase with scrypt (N=32768, r=8, p=1) and a random per-vault salt.
- A keyed verifier is stored to validate the passphrase; the plaintext passphrase is never stored.
- Entry IDs and created/updated timestamps remain visible in SQLite. Database structure and access patterns are not hidden.
- The session key exists in server memory only. Sessions expire after 30 minutes and are invalidated when the server process exits.
- Changing the passphrase re-encrypts all entries with a newly derived key and salt.

## Backups and recovery

Use **Şifreli yedek indir** while the vault is unlocked. Store the resulting `.ohb` file somewhere protected (preferably on encrypted removable storage or another secure backup destination).

To restore, unlock the vault with the same passphrase that protected the backup, choose the backup file, and confirm replacement. Restore validates the archive, database integrity, vault verifier, and encrypted records before replacing the local database. It is not a merge operation.

**If you forget the passphrase, the application cannot recover the vault.** A backup does not bypass the passphrase. Keep at least one verified backup and your passphrase separately.

## Optional local AI

```powershell
$env:OPENHEALTH_OLLAMA_URL = "http://127.0.0.1:11434"
$env:OPENHEALTH_OLLAMA_MODEL = "llama3.2"
```

Only the typed term is sent to the configured Ollama endpoint. Do not enter personal health information into the explainer. If Ollama is unavailable, the rest of the app remains usable.

## Tests

```powershell
python -m pip install -r requirements.txt
python -m compileall -q app.py tests
python -m pytest -q
```

GitHub Actions runs tests, dependency auditing, and Bandit static analysis on Python 3.11, 3.12, and 3.13. CodeQL runs on pull requests, main-branch pushes, and a weekly schedule. Dependabot checks Python and GitHub Actions dependencies weekly. Encrypted backup files are limited to 25 MB in this prototype.

## Privacy and safety limits

- Database file: `data/openhealth.sqlite3` by default (override with `OPENHEALTH_DB_PATH`).
- This is a single-user, loopback-only prototype, not a production medical-record system.
- The encryption protects entry content at rest, but not timestamps, IDs, database size, or all usage metadata.
- Local machine administrators, malware running as your user, memory inspection, and physical compromise of an unlocked device are outside the protection this prototype can provide.
- No independent penetration test, privacy assessment, regulatory assessment, or clinical safety assessment has been completed.
- No audit trail, multi-user access model, cloud sync, or automated off-device backup is provided.
- Never put real patient information in GitHub issues, pull requests, logs, screenshots, or bug reports.

Do not use this prototype for clinical decisions, emergency care, shared devices, or storing highly sensitive health information until an independent security and privacy review has been completed.

## Documentation

- [User guide](docs/USER_GUIDE.md) — Windows setup, vault use, backup/restore, and troubleshooting.
- [Release checklist](docs/RELEASING.md) — release verification and publication steps.
- [Screenshots](screenshots/README.md) — genuine desktop and mobile UI captures from the Windows test run.
- [Changelog](CHANGELOG.md) — notable repository changes and prototype milestones.
- [Validation record](docs/VALIDATION.md) — automated and Windows validation evidence.
- [Independent review packet](docs/INDEPENDENT_REVIEW_PACKET.md) — scope and evidence required before production consideration.
- [Citation metadata](CITATION.cff) — citation information for research and software reuse.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). Use synthetic examples only.

## License

MIT. See [LICENSE](LICENSE).
