# Release checklist

This project is a local-first prototype. A version tag or GitHub Release must not imply clinical certification or production readiness.

## Before publishing a release

- [ ] Confirm the target commit is on `main`.
- [ ] Confirm GitHub Actions test matrix passes on Python 3.11, 3.12, and 3.13.
- [ ] Confirm pip-audit, Bandit, and CodeQL are successful.
- [ ] Review dependency updates and the security policy.
- [ ] Run installation, vault setup, password change, backup, and restore tests on supported Windows and Linux environments.
- [ ] Confirm fixtures, logs, screenshots, and artifacts contain no real personal or health information.
- [ ] Update README, CHANGELOG, and release notes with verified changes only.
- [ ] Confirm the independent security/privacy/clinical review issue is accurately represented. Do not mark it complete without reviewer evidence.
- [ ] Include known limitations and recovery warnings in release notes.

## Create a GitHub Release

1. Open the repository's Releases page.
2. Choose **Draft a new release**.
3. Create a new tag from the verified `main` commit (use the project's agreed semantic version).
4. Use the matching version as the release title.
5. Summarize changes, test evidence, known limitations, and migration/backup notes.
6. Keep the release marked as a pre-release while independent reviews and platform verification remain outstanding.
7. Publish only after checking the tag points to the intended commit.

## Suggested release-note disclaimer

> OpenHealth Companion is an experimental, single-user, loopback-only organizer. It is not a medical device and is not approved for clinical decisions or real/highly sensitive health information. Automated tests do not replace independent security, privacy, regulatory, or clinical-safety review. Back up data securely and remember that a lost vault passphrase cannot be recovered.

## Current release state

No GitHub Release has been published as part of this documentation change. The release page must be populated after the required platform verification and release review.
