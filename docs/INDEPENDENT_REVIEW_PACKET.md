# Independent review packet

**Project status:** experimental prototype  
**Review status:** not yet independently reviewed  
**Intended review audience:** independent application-security, privacy, and clinical-safety reviewers

This document organizes the evidence requested in [issue #2](https://github.com/yilmazkarabas2014-max/openhealth-companion/issues/2). It is a review brief, not an audit report, certification, or acceptance decision.

## 1. Intended use and explicit exclusions

OpenHealth Companion is a single-user, local-first organizer for personal notes, questions to discuss with clinicians, medication notes, and measurements. The optional term explainer is intended only for general educational definitions through a locally configured Ollama service.

It must not be used to diagnose, triage, interpret an individual's test results, recommend treatment, direct medication changes, or replace a qualified clinician. It is not a medical device or clinical record system.

## 2. Architecture and trust boundaries

- Python/FastAPI application served on loopback; the documented Uvicorn command binds to `127.0.0.1`.
- SQLite database stored locally; entry kind, title, and body are encrypted with AES-256-GCM.
- A key is derived from a user passphrase using scrypt (N=32768, r=8, p=1) and a per-vault random salt.
- Session tokens are held in server process memory and expire after 30 minutes.
- Optional Ollama integration is restricted by application checks to a loopback URL.
- Encrypted backup is a ZIP archive with a manifest and SQLite database; restore validates archive contents, SQLite integrity, vault verifier, and each encrypted record before replacement.

Trust boundaries requiring review include the local OS account and administrators, browser-to-loopback traffic, other local processes, the SQLite file and filesystem, backup destinations, and the optional Ollama process.

## 3. Data and privacy properties

Encrypted at rest: entry kind, title, and body.

Not encrypted: entry IDs, timestamps, database structure, database size, and access patterns. The application cannot protect an unlocked process from malware or administrators with access to the same machine. Local HTTP is used; the session cookie is not marked Secure because the documented service is loopback HTTP. This prototype has no multi-user model, cloud sync, audit trail, key escrow, or password recovery.

Reviewers should independently verify these statements against code and runtime behavior.

## 4. Required security review

- Threat model, including malicious websites, DNS rebinding, local network exposure, compromised OS account, malware, and backup theft.
- Authentication, passphrase strength, scrypt parameters, verifier design, key lifetime, memory handling, session invalidation, and login throttling.
- AES-GCM nonce generation, AAD/versioning, encrypted data integrity, and password rotation.
- Legacy plaintext migration, SQLite WAL/free pages, crash consistency, secure-delete limitations, and filesystem/SSD behavior.
- Host/Origin validation, cookie attributes, CSP, browser behavior, and loopback-only enforcement.
- Ollama URL validation, prompt injection/data exposure boundaries, and error handling.
- Backup archive parsing, decompression/resource exhaustion, restore atomicity, and recovery failure modes.
- Dependency vulnerabilities, static analysis findings, and manual penetration testing.

## 5. Required privacy and clinical-safety review

- Data minimization, metadata exposure, retention/deletion expectations, backup handling, and local AI data flow.
- Accessibility and clarity of warnings.
- Foreseeable misuse, misleading medical language, over-reliance on generated explanations, and emergency-care messaging.
- Whether intended use and disclaimers are consistent throughout the UI, README, and documentation.
- Applicable regulatory implications in jurisdictions where distribution or use is proposed.

## 6. Evidence reviewers must provide

1. Reviewer name/organization, relevant qualifications, and review date.
2. Exact commit SHA and environment reviewed.
3. Scope, tools, methods, and test cases.
4. Findings with severity, reproducibility, and affected files/lines.
5. Residual risks and explicit limitations.
6. Retest evidence for remediated findings.
7. Signed report or another verifiable written acceptance record.
8. Separate security/privacy and clinical-safety go/no-go recommendations.

Do not include real patient data, secrets, credentials, or identifying screenshots in the report or public issue.

## 7. Maintainer evidence available

- [README](../README.md)
- [Security policy](../SECURITY.md)
- [Validation record](VALIDATION.md)
- [User guide](USER_GUIDE.md)
- [Release checklist](RELEASING.md)
- [Open review gate](https://github.com/yilmazkarabas2014-max/openhealth-companion/issues/2)

## 8. Current decision

**NO-GO for production deployment and real/highly sensitive health information.** Automated tests and CodeQL are useful engineering checks, but they do not constitute independent security, privacy, regulatory, or clinical-safety acceptance. Keep issue #2 open until the required external evidence is reviewed and accepted.
