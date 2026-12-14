# Security Policy

## Scope

OpenHealth Companion is an early, single-user, local-only prototype. It is not suitable for production, shared-device, or multi-user deployment, and it must not be used as a medical record system.

## Reporting a vulnerability

Do not disclose vulnerabilities publicly before maintainers have had a chance to respond. Use GitHub's private vulnerability reporting feature if enabled, or contact the repository maintainers privately.

## Current safeguards

- The documented server command binds to loopback (127.0.0.1).
- Requests with an Origin header that attempt API writes are restricted to the same origin.
- Host headers are restricted to loopback names (plus the test host used by automated tests).
- Browser security headers include a Content Security Policy, frame protection, no-sniff, and no-store.
- SQL statements use bound parameters and user text is rendered with DOM text APIs, not HTML injection.

These safeguards reduce common browser-origin and injection risks. They do not replace authentication or operating-system security.

## Important limitations

- SQLite data is **not encrypted at rest**.
- There is no application login, session management, role system, or audit trail.
- There is no encrypted backup/restore or tested disaster-recovery process.
- The local AI endpoint is configurable; only point it to a trusted local service. Do not expose Ollama to untrusted networks.
- The application has not undergone an independent security or privacy assessment.

Do not store real or highly sensitive health information. Do not bind the development server to a public interface or expose it to an untrusted network.

## Safe reports

Never submit real patient data, credentials, tokens, or identifying screenshots. Include reproducible technical details using synthetic data only.
