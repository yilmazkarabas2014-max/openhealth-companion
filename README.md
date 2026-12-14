# OpenHealth Companion

[![Tests](https://github.com/yilmazkarabas2014-max/openhealth-companion/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/yilmazkarabas2014-max/openhealth-companion/actions/workflows/tests.yml)

**A local-first, open-source organizer for personal health notes and appointment preparation.**

OpenHealth Companion helps people collect their own notes, questions, medication notes, and measurements in one place. An optional plain-language explainer can use a locally running [Ollama](https://ollama.com/) model. The application is designed to keep personal information on the user's own computer.

> **Not a medical device.** OpenHealth Companion does not diagnose, triage, interpret personal test results, recommend treatment, or replace a qualified healthcare professional. AI explanations are general educational text and may be wrong. Never delay urgent care because of this application.

## Current prototype

- Local SQLite storage; no cloud account or telemetry.
- Create, list, filter, and delete user-authored entries.
- Optional health-term explanations through a local Ollama endpoint.
- Input validation, security headers, and automated tests.
- No real patient data is included in the repository.

## Requirements

- Python 3.11+
- Optional: Ollama installed locally and a model pulled (for example `ollama pull llama3.2`).

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The server binds to loopback only in the documented command. Do not expose it to a network or the public internet.

Optional local AI configuration:

```powershell
$env:OPENHEALTH_OLLAMA_URL = "http://127.0.0.1:11434"
$env:OPENHEALTH_OLLAMA_MODEL = "llama3.2"
```

If Ollama is not running, the AI endpoint returns HTTP 503 and the rest of the app remains available.

## Tests

```powershell
python -m pip install -r requirements.txt
pytest -q
```

## Privacy and safety

- Database file: `data/openhealth.sqlite3` by default (override with `OPENHEALTH_DB_PATH`).
- The prototype does **not** encrypt the SQLite database at rest. Use only on a trusted, personally controlled device; do not store highly sensitive information until encryption and access controls are implemented and reviewed.
- The app does not upload notes to a cloud AI service. The optional explainer sends only the typed term to the configured local Ollama endpoint.
- Do not put personal health information in GitHub issues, pull requests, logs, screenshots, or bug reports.
- Before any production or multi-user use, implement authentication, encryption at rest, backup/restore, audit logging, threat modeling, and an independent security review.

## Roadmap

1. Encryption at rest with user-controlled keys and tested recovery.
2. Export/import with explicit user consent and safe redaction.
3. Accessible Turkish and English interface.
4. Appointment preparation templates and clinician-friendly export.
5. Optional local-model evaluation suite for factuality, safety, and refusal behavior.
6. Independent privacy, security, and accessibility reviews.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). Please use synthetic examples only in tests and never submit real patient data.

## License

MIT. See [LICENSE](LICENSE).
