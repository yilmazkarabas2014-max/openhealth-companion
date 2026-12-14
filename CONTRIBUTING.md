# Contributing

Thank you for helping improve OpenHealth Companion.

## Ground rules

- Never submit real patient data, personal health information, API keys, or credentials.
- Use clearly synthetic fixtures for tests and documentation.
- Keep the default experience local-first. Any network transfer must be explicit, documented, and opt-in.
- Do not add diagnostic, triage, treatment, or medication-change recommendations.
- Changes to encryption, authentication, backups, or data migrations require tests for failure paths and data preservation.
- Document privacy and security implications honestly; do not claim independent certification without evidence.

## Development

1. Use Python 3.11 or 3.12.
2. Create and activate a virtual environment.
3. Install `requirements.txt`.
4. Run `python -m compileall -q app.py tests`.
5. Run `python -m pytest -q`.

## Pull requests

Include the problem, proposed change, tests run, and any privacy or safety impact. Never include health records or screenshots containing personal data.
