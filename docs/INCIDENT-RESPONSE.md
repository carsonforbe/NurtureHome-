# Incident response plan

This plan covers a suspected breach of patient, nurse or account data, a compromised credential, a
payment incident and a prolonged outage. It is written for a small team and uses the tools that
exist: audit events, request IDs, application logs, session revocation and backups.

## Roles

| Role | Responsibility |
| --- | --- |
| Incident lead | Runs the response, keeps the timeline, decides containment. Default: engineering lead. |
| Data protection officer | Advises on ODPC notification and communication with affected people. |
| Clinical lead | Advises when care records or visit safety may be affected. |
| Communications | Approves what is said to patients, nurses and the public. |

One person may hold more than one role during a pilot, but the names must be written in the
on-call sheet before go-live.

## Severity

- **SEV1** — confirmed or likely unauthorised access to clinical records or credential documents,
  or a compromise of an administrator account. Notify the DPO at once.
- **SEV2** — account takeover of a nurse or patient, payment fraud, or a data loss that is limited
  in scope.
- **SEV3** — outage, failed backups, or a security defect with no evidence of exploitation.

## Steps

1. **Detect and record.** Open an incident log with the time, reporter, request IDs and the audit
   events involved. Do not delete logs or rows.
2. **Contain.**
   - Revoke sessions for the affected account (`/auth/logout-all` or admin suspension).
   - Suspend the account, rotate `JWT_SIGNING_KEY` if tokens may be forged, and rotate provider keys
     if they may be exposed.
   - Remove a malicious document through the admin route only after it is preserved as evidence.
   - Isolate the host or database if compromise is ongoing.
3. **Assess.** Identify the data categories, the people affected and the legal basis. Check audit
   events for the actor, target and time range. Involve the DPO and clinical lead.
4. **Notify.**
   - ODPC: within the period set by the Act and ODPC guidance. The DPO owns the wording and filing.
   - Affected people: plainly, with what happened, what data, what we did, and what they should do.
   - Processors and, where relevant, the Digital Health Agency and county authority.
5. **Recover.** Restore from a verified backup if data was lost. Re-run migrations and health checks.
   Confirm one signed-in flow and one document download before closing.
6. **Review.** Write a post-incident note: cause, timeline, data affected, fixes, owner and due date.
   Add a regression test where the cause was code. Update this plan and the security checklist.

## Notification facts to capture

- Time the incident started and was detected.
- Data categories and approximate number of people.
- Whether the data was encrypted and whether keys were exposed.
- Containment actions and times.
- DPO advice and notification times.

## Tabletop rehearsal — 14 December 2026

**Scenario:** a nurse reports that a stranger used their account. Audit events show a new session
from an unfamiliar IP, a document download, and a password change that failed.

**Walkthrough and decisions:**

1. Suspend the account and revoke all sessions. Confirmed the admin suspension path invalidates
   live access tokens through `auth_version` and revokes registered sessions in one transaction.
2. Preserve evidence: audit events and request IDs are append-only; the downloaded document and its
   hash stay in place. No rows were deleted.
3. Determine scope: only visits assigned to that nurse and files they uploaded were reachable. The
   session list gives device and IP for the notification.
4. Rotate the nurse's password and recovery codes, re-enrol MFA at the next sign-in, and require
   the administrator to review the credential documents.
5. DPO assesses it as a SEV2 until the download is identified; escalate to SEV1 if clinical notes
   were read. ODPC notification decided by the DPO within the statutory period.
6. Recovery: no restore needed; the account is restored after identity is proven.
7. Follow-up: add an alert for a successful login from a new country and for a document download
   outside business hours.

**Gaps found:** no automated alerting exists yet; the on-call rota and DPO contact are not written
into this repository; there is no tested way to force a global sign-out without a deployment. These
are deployment tasks, not code defects. This was a tabletop, not a live drill.
