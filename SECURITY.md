# Security Policy

## Scope

OpenHealth Companion is a single-user, local-only prototype. It is not a medical device, clinical record system, or production-ready health application.

## Reporting a vulnerability

Do not disclose vulnerabilities publicly before maintainers have had a chance to respond. Use GitHub's private vulnerability reporting feature if enabled, or contact the repository maintainers privately. Reports must not include real patient data.

## Implemented safeguards

- Loopback-only Host allow-list in the application middleware; the documented Uvicorn command binds to 127.0.0.1.
- Browser-origin checks for API write requests.
- Content Security Policy, frame protection, no-sniff, no-referrer, restrictive Permissions Policy, and no-store response headers.
- AES-256-GCM authenticated encryption for entry kind, title, and body.
- scrypt passphrase-based key derivation and constant-time verifier comparisons.
- HttpOnly, SameSite=Strict session cookie; server-memory-only sessions expire after 30 minutes and are lost on process restart.
- Login attempt throttling per client address within the running process.
- Encrypted backup/restore with archive member allow-list, size limits, SQLite integrity check, vault verifier check, record authentication, and atomic file replacement.
- Safe migration path from the earlier plaintext entries table during first vault setup.
- Parameterized SQL and DOM text rendering.

## Known limitations

- Entry IDs and timestamps, database structure, file size, and access patterns are not encrypted.
- The local browser connection uses HTTP on loopback; the cookie is not marked Secure because the documented local server does not use HTTPS. Do not expose it beyond the local machine.
- No independent penetration test, privacy assessment, regulatory assessment, or clinical safety assessment has been completed.
- No tamper-evident audit log, multi-user model, key escrow, password recovery, secure deletion guarantee on all filesystems/SSDs, or automatic off-device backup exists.
- Local administrators, malware running as the same OS user, memory inspection, and a compromised host can access an unlocked process.
- Optional Ollama is a separate local service; do not expose it to untrusted networks or enter personal health details into the term explainer.

## Safe use

- Use a unique passphrase of at least 14 characters and store it in a password manager.
- Keep encrypted backups and the passphrase in separate secure locations.
- Verify backups periodically by restoring to a separate test copy before relying on them.
- Do not store real or highly sensitive patient information in this prototype before independent security and privacy review.
- Never submit health records, credentials, tokens, or identifying screenshots to GitHub issues or pull requests.
