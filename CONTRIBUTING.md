# Contributing

Thank you for helping improve OpenHealth Companion.

## Ground rules

- Do not submit real patient data, personal health information, API keys, or credentials.
- Use clearly synthetic fixtures for tests and documentation.
- Keep the default experience local-first. Any network transfer must be explicit, documented, and opt-in.
- Do not add diagnostic, triage, treatment, or medication-change recommendations.
- Add tests for behavior changes and document privacy/security implications.

## Development

1. Create a virtual environment and install `requirements.txt`.
2. Run `pytest -q`.
3. Keep changes focused and explain user-visible behavior in the pull request.

## Pull requests

Include the problem, proposed change, tests run, and any privacy or safety impact. Never include health records or screenshots containing personal data.
