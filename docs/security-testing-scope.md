# Security Testing — Authorisation Scope and Rules of Engagement

**Template. Complete, sign, and reference before any scan runs against a system TestHub does not own.**

The Security engine can run an active OWASP ZAP scan against any URL it is given. That capability
is indistinguishable, from the target's side, from an attack: the same requests, the same logs, the
same alerts to the same SOC. What separates authorised testing from an incident is this document
existing beforehand and naming what was permitted.

Written authorisation is required before a scan touches a client system. Verbal approval in a stand-up
is not authorisation. Neither is a Jira ticket.

---

## 1. Engagement identity

| Field | Value |
|---|---|
| Client / system owner | |
| Application or API under test | |
| Environment | *(non-production only unless §4 says otherwise)* |
| Authorisation reference | *(change record, signed SOW, or security approval ID)* |
| Requested by | |
| Approved by (client) | *(name, role, date — must be able to authorise testing of this system)* |
| TestHub engagement lead | |
| Valid from → until | |

Record the authorisation reference in the Studio's Security engine when generating the plan. It is
written into the generated ZAP plan and the coverage document so the artifact carries its own
permission, and evidence produced without one is identifiable after the fact.

---

## 2. Targets in scope

List explicitly. A scan is authorised against these hosts and paths and nothing else.

| # | Host / base URL | Paths in scope | Notes |
|---|---|---|---|
| 1 | | | |

**Wildcards are not scope.** `*.client.co.za` is not a target list. Shared hosts, API gateways and
reverse proxies frequently front systems belonging to teams who have not agreed to anything.

## 3. Explicitly out of scope

- Any host not listed in §2, including ones discovered by the spider during the run
- Production environments, unless §4 grants an exception
- Third-party and vendor-hosted components — authorisation from the client does not extend to their
  suppliers (payment providers, identity providers, CDNs, embedded SaaS)
- Shared platform infrastructure: gateways, service meshes, load balancers, WAFs
- Any authentication flow using real customer credentials

---

## 4. Permitted techniques

| Technique | Permitted | Conditions |
|---|---|---|
| Passive scan (observation only) | ☐ | Safe by default; no traffic beyond normal use |
| Spider / crawl | ☐ | Bound to §2 paths; set a depth limit |
| Active scan (injects payloads) | ☐ | Non-production only unless separately approved in writing |
| Authenticated scanning | ☐ | Test accounts only, provisioned by the client — never real user credentials |
| Fuzzing | ☐ | Requires named approval; can persist junk data |

**Never permitted under this template**, regardless of what is ticked above: denial-of-service or
stress testing as a security technique, exploiting a finding beyond what proves it exists,
exfiltrating real data, lateral movement to systems outside §2, social engineering, physical access,
or modifying and deleting data to demonstrate impact.

If a finding *could* be escalated further, stop and write it up. Proving it harder proves nothing new
and converts a report into an incident.

## 5. Timing and rate

| | |
|---|---|
| Permitted window | *(date/time, client's timezone)* |
| Rate limit / concurrent threads | *(keep active scans modest — this is not a load test)* |
| Client contact during the window | *(name, number — reachable, not a shared mailbox)* |
| TestHub contact | |

Notify the client's SOC and monitoring teams before the window opens. A scan nobody was warned about
consumes an on-call engineer's night and burns the relationship this work exists to build.

## 6. Stop conditions

Halt immediately, notify the §5 contact, and do not resume without fresh written approval if:

- The target degrades or becomes unavailable
- A scan reaches a host not listed in §2
- Real customer data appears in any response
- Any production system is implicated
- The client asks you to stop, for any reason or none

## 7. Data handling

Scan output routinely contains request and response bodies — which in a regulated environment means
it can contain personal information even from a test environment seeded with production-like data.
Under POPIA that output is subject to the same obligations as the data it came from.

- Store reports in the engagement's controlled location only; never in a public or personal repository
- Do not commit raw scan output containing response bodies to source control
- Redact personal information before a report is circulated beyond the engagement team
- Retention: *(state period)*; delete or hand over at engagement close
- Findings are confidential to the client and are not reused as marketing material without written consent

## 8. Reporting

Findings go to the client's named security contact first, not to a delivery channel. Anything rated
critical or high is reported within *(state period — hours, not days)* of discovery rather than held
for the final report.

---

## Sign-off

Testing may not begin until all three are complete.

| Role | Name | Signature | Date |
|---|---|---|---|
| Client system owner / authoriser | | | |
| TestHub engagement lead | | | |
| Tester executing the scan | | | |

---

### Note for the Studio

The Security engine requires an authorisation reference before it will generate a plan. That check is
a prompt to have this conversation, not evidence that it happened — a reference typed into a form is
only as good as the signed document behind it.
