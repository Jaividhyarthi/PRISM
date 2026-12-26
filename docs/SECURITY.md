# Security boundary

## Controls implemented
- PBKDF2-HMAC-SHA256 with unique random salt and 310,000 iterations.
- Random 256-bit opaque session tokens, SHA-256 token digests stored in SQLite, eight-hour expiry, HttpOnly/SameSite=Strict cookies; optional Secure flag for HTTPS.
- CSRF token on authenticated writes. No CORS enablement.
- Server-side role checks; surveyors see only their own assigned records, admin assigns work, reviewer/viewer have cross-record read access in this single district prototype.
- Admin account disable, reset password and role change revoke all sessions. Self password change also revokes sessions.
- Login rate limiting by IP; localhost-only demo binding; HTTPS required for public deployment.
- Parameterized SQL, escaped user-supplied UI content, MIME allowlist, file size limit, randomized storage names and optional image decode validation; evidence hash check on serving.
- Access control on evidence reads. Evidence is stored outside the static web root. No SVG, PDF or executables accepted.
- Audit events for sign-in, sign-out, record updates, assignment, submission, review, evidence addition and account changes.
- Security headers: CSP, frame denial, nosniff, referrer policy, no-store.
- Review state locks survey editing after submission. Reports are screening records, not legal documents.

## Limitations / production gate
- The local HTTP server and SQLite are for one-machine demo. No TLS termination, MFA, tenant isolation, encryption at rest, tamper-evident audit ledger, disaster recovery, malware sandbox or external identity provider is included.
- Audit rows and evidence bytes can be changed by the owner of the host filesystem. Hash checks detect altered bytes but do not prove original acquisition or prevent a privileged actor modifying both the stored bytes and hash. Store data in a protected directory and keep controlled backups.
- Uploads may include metadata (e.g. GPS in EXIF); redact personally identifying information and strip metadata before collecting real sites. No automatic face redaction is implemented.
- Cookie sessions use SameSite Strict. Login rate limiting is memory-based, IP-wide, and resets on restart. Not a distributed rate limiter.
- Account roles are district-wide and do not implement fine-grained organizational boundaries. Do not store real personal or government data until privacy, retention, data residency, permission and audit requirements are assessed.
- Model execution is separate and local; do not upload sensitive building photos to unapproved external providers.
- Independent security audit, accessibility usability testing, deployment hardening and qualified rule validation remain required.
