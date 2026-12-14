# Regulatory evidence — ODPC and Digital Health Agency

This file maps the product's controls to Kenyan data-protection and digital-health expectations. It
is evidence for a reviewer, not a claim of registration or certification. Legal review is required.

## Legal frame

- **Data Protection Act, 2019** and ODPC guidance: lawful basis, data minimisation, storage limits,
  security safeguards, data-subject rights, breach notification, processor contracts and records of
  processing.
- **Digital Health Act, 2023** and the Digital Health Agency: assessment of digital health products,
  health-data handling, interoperability and clinical governance expectations.
- **Nursing Council of Kenya**: professional registration and scope of practice for nurses.
- **Health Act, 2017** and county health rules: facility and service obligations, records retention.

Health data is sensitive personal data. The platform holds identity, contact, location, booking,
payment, visit and clinical-observation data about patients and nurses.

## Evidence map

| Obligation | Implementation evidence | Status |
| --- | --- | --- |
| Lawful basis and notice | Public privacy notice and booking consent text; `BOOKING_CONSENT_VERSION`; consent time stored per appointment | Partial — wording needs counsel review |
| Consent for family bookings | Relationship, written authorisation note and explicit consent are required and stored | Done |
| Data minimisation | Booking notes exclude clinical detail; SMS uses allowlisted placeholders; nurse summary is visit-scoped | Done |
| Purpose limitation | Payment data used for settlement; location used for visit navigation only; messaging is service messages, not marketing | Done |
| Storage limitation | `purge_expired` retention command with dry run: sessions 90 days, tokens 30, read notifications 180, finished messages 180 | Operational records only; clinical retention still a policy decision |
| Security safeguards | See `SECURITY-CHECKLIST.md`: Argon2, MFA, hashed tokens, role checks, encrypted documents, audit trail, HTTPS/HSTS in production | Internal controls done; external test open |
| Breach notification | `INCIDENT-RESPONSE.md` with severity, containment, ODPC notification and a tabletop record | Procedure drafted and rehearsed; no live incident |
| Data-subject access and correction | `GET /privacy/export` returns a JSON copy; `POST /privacy/requests` logs export, correction or erasure with a 30-day due date; staff answer with a written note; policy in `CONSENT-AND-DSAR.md` | Done in product; self-service deletion is out of scope by design |
| Processor contracts | Hosting, SMS, email, payment and backup providers listed in `DEPLOYMENT.md`; contracts are commercial work | Open |
| Records of processing | This file plus `ARCHITECTURE.md` data model | Partial — formal RoPA to be signed by the DPO |
| DPO and ODPC registration | Not done in this workspace; the operating company must register and appoint | Open — legal |
| Digital Health Agency assessment | Product description, data-flow and clinical-scope evidence are ready in `ARCHITECTURE.md` and `MILESTONE-7-REPORT.md`; the application itself is not filed | Open — legal |
| Clinical governance | No diagnosis, prescribing or triage; emergencies excluded; nurse identity and licence verified before assignment; records attributable | Done in product; clinical sign-off separate |
| Data localisation / cross-border | Hosting region and processors must be chosen and disclosed; PesaCore, Resend or SMTP and SMS may process outside Kenya | Open — depends on deployment |

## Data inventory (summary)

| Category | Examples | Storage | Retention |
| --- | --- | --- | --- |
| Account identity | Name, email, phone, role, hashed password | PostgreSQL | Life of account |
| Authentication secrets | TOTP secret (encrypted), recovery-code hashes, token hashes, session rows | PostgreSQL | Sessions 90 days; tokens 30 days |
| Care recipients | Name, relationship, authorisation note, consent time | PostgreSQL | Life of the care record |
| Appointments and visits | Service, area, address, optional pin, status, nurse notes, observations, consent | PostgreSQL | Clinical retention policy to be set |
| Payments | Amounts, references, provider status; no card data | PostgreSQL | Financial retention policy |
| Messages | Rendered subject/body, recipient, state, error | PostgreSQL | 180 days after finish |
| Credential documents | Encrypted PDF/PNG/JPEG, hash, size, owner | Encrypted files under `MEDIA_ROOT`, metadata in PostgreSQL | Life of the credential plus policy |
| Audit events | Actor, action, target, request ID, IP | PostgreSQL, append-only | Long-lived; legal hold |
| Application logs | Request IDs, errors, no clinical text | JSON lines on disk, shipped by `scripts/ship-logs.sh` | Per deployment policy |

## Open legal and regulatory work

1. Register the operating company as a data controller/processor and appoint a DPO.
2. File the Digital Health Agency assessment and keep the correspondence.
3. Complete a DPIA covering clinical records, family authorisations, minors and cross-border
   processors.
4. Sign processor agreements for hosting, SMS, email, payments and backup storage.
5. Publish the reviewed privacy notice, retention schedule and data-subject request route.
6. Confirm clinical governance, indemnity and scope-of-practice limits with the clinical lead.
7. Record the facility/licensing position with the relevant county health authority.
