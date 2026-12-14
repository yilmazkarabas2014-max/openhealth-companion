# OpenHealth Companion — User Guide

This guide uses synthetic examples only. Do not enter real patient data while evaluating this prototype.

## 1. Install on Windows

Open PowerShell in the project folder:

```powershell
python --version
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Keep the terminal open while using the app. Stop the server with Ctrl+C.

If PowerShell blocks virtual-environment activation, use a Command Prompt terminal and run `.venv\\Scripts\\activate.bat`, or follow your organization's PowerShell policy. Do not weaken machine-wide execution policy just for this prototype.

## 2. First launch and vault access

1. Create a unique passphrase of at least 14 characters.
2. Store it in a password manager. There is no password-reset or recovery mechanism.
3. Log in with the passphrase on later launches.
4. Log out when finished. Sessions expire after 30 minutes and are cleared when the server process exits.

## 3. Organize information

Use the app's entry categories to keep personal notes, questions for a clinician, medication notes, and measurements organized. Use fictional values during evaluation, for example:

- Note: "Ask clinician whether the follow-up appointment needs fasting."
- Question: "What should I bring to the next appointment?"
- Medication note: "Example medicine — verify instructions with the prescribing clinician."
- Measurement: "Example value 120/80 — synthetic demonstration only."

These are examples of data entry, not health recommendations. Confirm medication instructions and interpretation of measurements with a qualified clinician.

## 4. Encrypted backup and restore

1. Unlock the vault.
2. Use **Şifreli yedek indir** to create an encrypted `.ohb` backup.
3. Store the backup separately from the computer, in a protected location.
4. To test recovery, use a disposable test vault and synthetic data. Restore replaces the current database; it does not merge records.
5. A backup can only be restored with the passphrase that protected it.

Keep the passphrase and backup in separate protected locations. Do not upload backups to GitHub.

## 5. Optional local term explainer

The optional explainer can connect to a locally running Ollama service. It is for general educational terminology only; output may be inaccurate. Do not enter personal health information or use it to interpret an individual's results.

## 6. Data location and privacy

The default database path is `data/openhealth.sqlite3`; `OPENHEALTH_DB_PATH` can override it. Entry content is encrypted, but identifiers, timestamps, database structure, and some usage metadata remain visible. The prototype does not provide cloud sync, multi-user access, or an automated off-device backup.

## 7. Troubleshooting

- **Python not found:** install Python 3.11 or newer and reopen the terminal.
- **Port 8000 is busy:** stop the other local process or choose another local port; keep the host bound to `127.0.0.1`.
- **Passphrase forgotten:** the vault cannot be recovered. This is intentional; there is no password reset.
- **Restore rejected:** confirm the backup belongs to this vault and that the original passphrase is being used.
- **Ollama unavailable:** the core organizer should remain usable without the optional explainer.

## 8. Safety boundary

This is a single-user local prototype, not a medical device or production medical-record system. Do not use it for clinical decisions, emergencies, or real/highly sensitive health information. Independent security, privacy, and clinical-safety reviews and supported-platform verification are still required.

## 9. Screenshots

The repository intentionally does not include fabricated UI screenshots. Add genuine screenshots only after running the application on a test machine with synthetic data. Before committing images, inspect them for names, dates of birth, contact details, health details, browser tabs, file paths, and other identifying information. Prefer cropped screenshots of the app window and redact everything unnecessary.
