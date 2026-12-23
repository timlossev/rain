# Controls that depend on IT service management records

This document maps compliance controls to the records that satisfy
them: a change ticket, an incident record, an inventory entry, an
access approval. It starts with FedRAMP and NIST SP 800-53, then shows
the same requirements in other frameworks.

In a reference FedRAMP High authorization package, 33 of 409
implemented controls depend on a structured system of record for the
evidence an assessor accepts. Running RAIN as your ticketing, asset,
and document system produces that evidence through everyday use.

## Contents

- [Why a system of record](#why-a-system-of-record)
- [Coverage in the reference package](#coverage-in-the-reference-package)
- [The 33 controls](#the-33-controls)
- [Summary](#summary)
- [Moderate and Low baselines](#moderate-and-low-baselines)
- [Controls with dedicated RAIN features](#controls-with-dedicated-rain-features)
- [More controls RAIN can evidence](#more-controls-rain-can-evidence)
- [Other frameworks](#other-frameworks)

## Why a system of record

NIST SP 800-53 Rev 5 defines the outcome each control requires and
leaves the method to you. For controls about authorization, tracking,
and accountability, the evidence that holds up at scale comes from a
system of record: tickets, inventory entries, and approval chains.

FedRAMP serves as the reference because its control language is
public, itemized, and rigorously assessed. The same requirements
appear in every major framework (see [Other frameworks](#other-frameworks)).
The reference package is a FedRAMP High authorization with 409
implemented controls and enhancements across 18 families.

## Coverage in the reference package

Of the 409 controls, 33 have implementation statements that call for
ticketing, an inventory, or workflow-driven approval.

| Metric | Count | Share of package |
|---|---|---|
| Controls and enhancements in the package | 409 | 100% |
| Controls that need a system of record | 33 | about 8% |
| ITSM is the primary mechanism | 22 | about 5.4% |
| ITSM is a supporting mechanism | 11 | about 2.7% |

These 33 sit in the families that assessors (3PAOs) scrutinize most:
Configuration Management, Incident Response, and Access Control. A
finding in any of them can lead to a POA&M item that delays or
conditions the authorization.

### By family

| Family | Controls | Count | Share of family |
|---|---|---|---|
| CM: Configuration Management | CM-2, CM-2(2), CM-3, CM-3(1), CM-3(2), CM-8, CM-8(2), CM-9 | 8 | 24% |
| IR: Incident Response | IR-4, IR-5, IR-5(1), IR-7, IR-7(1) | 5 | 21% |
| AC: Access Control | AC-2, AC-3, AC-4, AC-6(5), AC-6(7) | 5 | 10% |
| MA: Maintenance | MA-2, MA-5, MA-5(1) | 3 | 25% |
| AU: Audit and Accountability | AU-5, AU-5(2), AU-12(3) | 3 | 11% |
| PS: Personnel Security | PS-4, PS-4(2), PS-5 | 3 | 27% |
| SI: System and Information Integrity | SI-2, SI-5, SI-6 | 3 | 9% |
| SA: System and Services Acquisition | SA-10, SA-4(9) | 2 | 8% |
| SC: System and Communications Protection | SC-7(4) | 1 | 3% |

MA and PS depend on records most heavily, at over a quarter of each
family. CM has the most controls.

## The 33 controls

### Change tickets and change advisory boards (CAB / TRB)

A change ticket enforces a formal, multi-person approval chain at
scale.

| Control | Title | What the ticket provides |
|---|---|---|
| CM-3 | Configuration Change Control | Requester, approver, implementer, test evidence, and outcome in one traceable record. |
| CM-3(1) | Automated Documentation, Notification, and Prohibition of Changes | A workflow that requires sign-offs before closing and notifies at each step. |
| CM-3(2) | Testing, Validation, and Documentation of Changes | Attached test results and impact assessments that show testing came before deployment. |
| CM-2 | Baseline Configuration | An approval trail for every change to the baseline. |
| CM-2(2) | Automation Support for Accuracy and Currency | Who requested, reviewed, approved, and implemented each change, and when. |
| CM-9 | Configuration Management Plan | Structured change requests and an inventory that show the plan in practice. |
| SA-10 | Developer Configuration Management | Code, schema, and deployment changes reviewed through the CAB, with an audit trail. |
| SA-4(9) | Functions, Ports, Protocols, and Services in Use | Security review through TRB approval before any new port or service opens. |
| SC-7(4) | External Telecommunications Services | CAB approval for each traffic exception, and remediation tickets from periodic reviews. |
| AU-12(3) | Changes by Authorized Individuals | A formal multi-person review before audit scope is reduced. |
| SI-2 | Flaw Remediation | Scanner findings as time-bound remediation tickets, approved before production patching. |

### Inventory (CMDB)

| Control | Title | What the inventory provides |
|---|---|---|
| CM-8 | System Component Inventory | The authoritative record of each component's identity, relationships, owner, and status. |
| CM-8(2) | Automated Maintenance | Automated discovery feeding the inventory, with alerts on discrepancies. |
| CM-9 | Configuration Management Plan | The registry that puts configuration item management into practice. |

### Incident tickets

| Control | Title | What the ticket provides |
|---|---|---|
| IR-4 | Incident Handling | One record from detection to closure, with timestamps and chain of custody. |
| IR-5 | Incident Monitoring | Status, priority, owner, resolution notes, and timestamps for each incident. |
| IR-5(1) | Automated Tracking, Data Collection, and Analysis | Tickets created automatically from the SIEM, with trend and SLA analysis. |
| IR-7 | Incident Response Assistance | Automated ticketing, which NIST names as a standard support resource. |
| IR-7(1) | Automation Support for Availability of Information and Support | Automatic ticket creation with SLA escalation. |

### Access requests and approval workflows

| Control | Title | What the ticket provides |
|---|---|---|
| AC-2 | Account Management | Requester, justification, approver, and date for each account action. |
| AC-3 | Access Enforcement | A documented requester, approver, and implementer chain. |
| AC-4 | Information Flow Enforcement | Board review of every firewall exception before it's implemented. |
| AC-6(5) | Privileged Accounts | Per-account justification and owner approval, for least-privilege reviews. |
| AC-6(7) | Review of User Privileges | A remediation ticket with a due date for each review finding. |

### Maintenance tickets

| Control | Title | What the ticket provides |
|---|---|---|
| MA-2 | Controlled Maintenance | What was done, by whom, and under what approval. |
| MA-5 | Maintenance Personnel | Who received access, who escorted them, and when access ended. |
| MA-5(1) | Individuals Without Appropriate Access | A closure review confirming escort, sanitization, and access revocation. |

### Audit and accountability tickets

| Control | Title | What the ticket provides |
|---|---|---|
| AU-5 | Response to Audit Logging Process Failures | An automatic, SLA-bound ticket that records the response. |
| AU-5(2) | Real-time Alerts | Alert-to-ticket routing, closed by a person once handled. |
| AU-12(3) | Changes by Authorized Individuals | See change tickets above. |

### Personnel workflow tickets

| Control | Title | What the ticket provides |
|---|---|---|
| PS-4 | Personnel Termination | A parent off-boarding record with a task per team, so each access point is revoked and recorded. |
| PS-4(2) | Automated Actions | Automatic notifications and a deadlined task on off-boarding. |
| PS-5 | Personnel Transfer | Access revoked and re-granted with the same rigor as a hire or termination. |

### System integrity tickets

| Control | Title | What the ticket provides |
|---|---|---|
| SI-2 | Flaw Remediation | See change tickets above. |
| SI-5 | Security Alerts, Advisories, and Directives | A ticket per advisory, recording its review. |
| SI-6 | Security Function Verification | Corrective work with a deadline for each verification failure, such as an antivirus gap. |

## Summary

| Capability | Controls | Typical findings when it's missing |
|---|---|---|
| Change tickets with CAB/TRB approval | 11 | CM-3, SI-2, AC-4, SA-10 |
| Inventory of configuration items | 3 | CM-8, CM-9 |
| Incident tickets with lifecycle tracking | 5 | IR-4, IR-5, IR-7 |
| Access request tickets with an approval chain | 5 | AC-2, AC-3, AC-6 |
| Maintenance records with escort and work detail | 3 | MA-2, MA-5 |
| Alert-to-ticket automation | 2 | AU-5 |
| Personnel workflow tickets | 3 | PS-4, PS-5 |

For these controls, FedRAMP High assessors ask for ticket numbers,
timestamps, approval records, closure notes, and trend data. An ITSM
system produces those continuously.

## Moderate and Low baselines

The 33-control count comes from a High package, and 19 of the 33 are
base controls that carry into the smaller baselines. The same share,
roughly one in ten, holds at Moderate and Low.

## Controls with dedicated RAIN features

The analysis above is a snapshot of one SSP. Since then, these controls
have gained dedicated features:

- **AC-2(3) Disable Accounts.** Every sign-in stamps `last_login_at`,
  exportable as CSV from Admin > Users.
- **PL-4 Rules of Behavior and PS-6 Access Agreements.** A document's
  "Requires acknowledgment from" setting tracks pending
  acknowledgments, shows them in the client portal, sends email, and
  can trigger Platform Response Rules.
- **PL-2 System Security Plan** (supporting). Documents carry a review
  date with an overdue flag and filter. The
  [Security Control register](compliance-templates/bundles/security-control-register.rain)
  holds per-control implementation statements, and Export Recipes
  combine three OSCAL exports into a complete `system-security-plan`.
  See the [OSCAL SSP walkthrough](oscal-ssp-showcase.md).

The headline stays at 33 of 409, because it was counted control by
control against one package's implementation statements. A new total
would need the same method and source material.

## More controls RAIN can evidence

These controls fit RAIN's tickets, documents, registers, and calendar
with some implementation judgment. Most have starter templates in
[`compliance-templates/`](compliance-templates/README.md).

- **CA-5 POA&M.** A POA&M item has the shape of a ticket: finding,
  owner, due date, and closure. `poam-tracking-fields.rain` adds
  FedRAMP fields (POA&M ID, finding source, CVE or finding ID, original
  risk rating, scheduled completion, point of contact, deviation type).
  Milestones are recorded in the comment thread and status history.
- **FedRAMP 2026 Consolidated Rules (CR26).** From January 1, 2027, a
  quarterly Ongoing Certification Report (OCR) replaces the monthly
  POA&M, and POA&Ms become mainly agency-owned. `fedramp-ocr-fields.rain`
  covers OCR content alongside the POA&M template. CR26 also replaces
  Significant Change Requests with Significant Change Notifications;
  `fedramp-scn-fields.rain` and `fedramp-scn-export.jq` cover them. See
  the [CR26 walkthrough](fedramp-cr26-showcase.md).
- **FedRAMP Certification Package.** For a tenant that is itself a
  FedRAMP-certified provider, `fedramp-certification-package.rain`,
  `fedramp-package-contacts.rain`, and `fedramp-package-repositories.rain`
  hold the metadata for FedRAMP's Certification Package Overview
  schema: provider and service identity, contacts, repository links,
  assessor, and next OCR date. `subprocessor-register.rain` includes
  the schema's third-party resource fields. The schema's Trust Center
  URL can point at RAIN's own Trust Center, where documents marked
  shareable are published.
- **FedRAMP 20x Key Security Indicators.** `fedramp-ksi-starter-kit.rain`
  loads the 46 published indicators, and an Export Recipe produces the
  Security Decision Record. See the [KSI walkthrough](fedramp-ksi-showcase.md).
- **RA-5 and RA-7 Vulnerability Scanning and Risk Response.** RAIN
  tracks remediation for your scanner's findings. Tickets > Import
  reads Nessus `.nessus` files, OpenVAS/GVM XML, and Amazon Inspector
  JSON, and creates a vulnerability ticket for each finding above Info.
  `vulnerability-scan-finding-fields.rain` adds check ID, CVSS, port,
  protocol, and risk factor under vendor-neutral names. A dedup key
  makes re-imports safe: open matches stay as they are, and closed
  matches reopen and are flagged as recurring.
- **RA-3 Risk Assessment.** `risk-register.rain` adds a risk register
  in one import.
- **CP-4, PE-3, PE-6, SR-2, SR-6, and MP-6** (contingency testing,
  physical and visitor access, supply chain reviews, media
  sanitization). Each is recorded as a ticket or a recurring calendar
  entry. SR-2 and SR-6 also use `subprocessor-register.rain`.
- **IA-2 and PE-2, with PS-3.** `piv-cac-card-issuance.rain` tracks the
  credential (serial or FASC-N, card type, issuing agency, issue and
  expiration dates, status), the sponsoring official, and the
  background investigation tier.
- **CM-10 Software Usage Restrictions.** `software-license-register.rain`
  tracks vendor, license type, seats, renewal date, and status.
- **CM-8(3) and SI-7.** A document refreshed from a scheduled discovery
  run alerts when the snapshot changes, catching changes that skipped
  the approval process. See the [drift detection walkthrough](drift-detection-showcase.md).
  `cloud-environment-register.rain` records the account each monitor
  covers.
- **SC-12 and SC-13.** `encryption-key-cert-register.rain` tracks each
  key and certificate: issue and expiration dates, algorithm, issuer,
  rotation owner, status, FIPS validation status, certificate number,
  and crypto module. It holds the inventory; key material stays in your
  key management system.
- **CM-8 with a CR26 SBOM.** `software-inventory-register.rain` tracks
  component type, version, source, license, and whether each component
  is in the authorization boundary.
- **CA-7 Continuous Monitoring.** `conmon-submission-register.rain`
  records each monthly ConMon package: scan and POA&M summaries,
  finding counts, recipients, and acknowledgment.
- **CA-3 System Interconnections.** `system-interconnection-register.rain`
  tracks each connection, its authorization and review dates, and
  status, with the ISA linked as a document.
- **PS-7 External Personnel Security.** `contractor-access-register.rain`
  tracks individual contractors: sponsor, access level, background
  check, and engagement dates.
- **RA-2 Security Categorization.** `data-inventory-register.rain`
  tracks category, classification, owner, and retention for each data
  holding.

## Other frameworks

Change tickets, incident records, inventories, access workflows, and
personnel lifecycle records are required, in different words, by
security frameworks worldwide.

### European Union

**Germany: BSI IT-Grundschutz.** Required for federal agencies and
widely used in critical infrastructure and finance.

| ITSM practice | IT-Grundschutz |
|---|---|
| Change tickets / CAB | OPS.1.1.3: documented change requests, impact assessment, approval before implementation |
| Inventory | ORP.4 and the SYS modules: maintained inventories of systems and components |
| Incident tickets | DER.2.1: detection, reporting, and tracking through a defined process |
| Access workflows | ORP.4: formal provisioning and revocation with documented authorization |
| Personnel lifecycle | ORP.2: documented onboarding, transfers, and off-boarding with tracked revocation |

**France: ANSSI SecNumCloud and RGS.** SecNumCloud qualifies cloud
providers at a level comparable to FedRAMP High; RGS is the public
administration baseline.

| ITSM practice | ANSSI |
|---|---|
| Change tickets / CAB | SecNumCloud §10: a formal change process, traceable from request to closure |
| Incident tickets | SecNumCloud §13: a ticketed lifecycle with escalation and reporting timelines |
| Inventory | SecNumCloud §8: a continuously maintained asset inventory |
| Access workflows | SecNumCloud §9: documented provisioning and revocation with approval records |

SecNumCloud qualification requires a third-party audit of how the
process runs in practice.

**Netherlands: BIO.** Required across Dutch public administration and
based on ISO/IEC 27001 and 27002.

| ITSM practice | BIO / ISO 27002:2022 |
|---|---|
| Change tickets / CAB | §8.32: formal request, risk assessment, approval, post-implementation review |
| Inventory | §5.9: a maintained, accurate asset inventory |
| Incident tickets | §5.26: documented response with containment, eradication, and recovery evidence |
| Access workflows | §5.18: formal provisioning, review, and revocation with authorization |
| Personnel lifecycle | §6.5: timely, documented revocation on departure or role change |

Because BIO builds on ISO 27001, an ISO 27001 certification covers
most of BIO.

**Spain: ENS.** Required for public administration and for providers
processing public data, at Basic, Medium, and High levels.

| ITSM practice | ENS |
|---|---|
| Change tickets / CAB | op.exp.5: formal documentation, approval, traceability |
| Incident tickets | op.exp.7: recording, classification, and tracking |
| Inventory | op.inv.1: a current, accurate asset inventory |
| Access workflows | op.acc.4: documented provisioning and revocation with an audit trail |
| Personnel lifecycle | mp.per.3: documented revocation of credentials and access on departure |

ENS High assessors ask for evidence artifacts.

**Poland: KSC Act and NIS2.** The KSC Act implements the EU NIS
Directive and references ISO/IEC 27001 and the NIST CSF.

| ITSM practice | KSC / NIS2 |
|---|---|
| Incident tickets | Art. 8: detection, handling, and reporting to the national CSIRT within set timeframes |
| Change tickets | ISO 27001 Annex A 8.32, as referenced by KSC |
| Inventory | Art. 8(1)(b): identification and management of in-scope systems and assets |
| Access workflows | Art. 8(1)(d): documented authorization and revocation |

NIS2 (Directive 2022/2555), which every EU member state implements,
requires incident handling, business continuity, supply chain
security, and access control with evidence, and sets fines of up to
€10M or 2% of global turnover.

### Canada

**ITSG-33 and GC PBMM** derive from NIST SP 800-53:

| ITSM practice | ITSG-33 / GC |
|---|---|
| Change tickets / CAB | CM-3 |
| Inventory | CM-8 |
| Incident tickets | IR-4, IR-5 |
| Access workflows | AC-2, AC-3 |
| Personnel lifecycle | PS-4, PS-5 |

The records that satisfy FedRAMP satisfy the Canadian federal
equivalents. OSFI Guideline B-13 asks federally regulated financial
institutions for the same three: change management, incident
management with response timelines, and asset inventories, each with
artifact evidence.

### Asia-Pacific

**Singapore: MAS TRM.** Applies to all financial institutions.

| ITSM practice | MAS TRM |
|---|---|
| Change tickets / CAB | §7.2: risk assessment, approval, testing, post-implementation review, traceability |
| Inventory | §6.1: a complete, current IT asset inventory |
| Incident tickets | §11: documented response with actions taken and lessons learned |
| Access workflows | §9.1: formal request, approval, provisioning, and revocation with an audit trail |
| Personnel lifecycle | §10.2: periodic access review and immediate revocation on role change or departure |

MAS TRM requires the first incident notification within one hour,
which calls for automated ticketing that records onset, notification,
and escalation times.

**Singapore: MTCS SS 584 and CSA STAR.** MTCS is Singapore's
multi-tier cloud security standard; government cloud work usually
needs Level 3. CSA STAR is the Cloud Security Alliance's global
certification, built on its Cloud Controls Matrix (CCM). Singapore's
IMDA has cross-mapped the two, so evidence for one carries over to the
other.

| ITSM practice | CCM / MTCS domain |
|---|---|
| Change tickets / CAB | Change Control and Configuration Management |
| Inventory | Infrastructure and Virtualization Security |
| Incident tickets | Security Incident Management, E-Discovery, and Cloud Forensics |
| Access workflows | Identity and Access Management |
| Personnel lifecycle | Human Resources |

Both catalogs are licensed, so this mapping stays at the domain level.
`data/extract_ccm_controls.py` in
[`compliance-templates/`](compliance-templates/data/README.md) builds a
Security Control register from your own downloaded copy of the CCM, as
the C5 script does for BSI C5.

**Japan.** The METI Cybersecurity Management Guidelines (Ver 3.0,
2023) call for documented change management, incident tracking, a
living asset inventory, and access lifecycle records. The FISC Security
Guidelines for financial institutions call for CAB-style change review
(Ch. 3) and ticketed incident tracking with regulatory reporting
timelines (Ch. 5).

**Australia: Essential Eight and the ISM.**

| Essential Eight strategy | ITSM dependency |
|---|---|
| Patch applications | Time-bound remediation tickets with SLAs |
| Restrict administrative privileges | Justification and approval through access request tickets |
| Application control | Changes to approved application lists through change tickets |

The ISM, required for government agencies and used by IRAP assessors,
has more than 800 controls. Its change (ISM-1406, ISM-1219), incident
(ISM-0140, ISM-0576), asset (ISM-1401), and access (ISM-0430, ISM-0441)
controls closely parallel the FedRAMP controls above, and IRAP asks for
documentary evidence.

### Commercial frameworks

**PCI DSS v4.0**, in effect since March 2025 and assessed by QSAs:

| ITSM practice | PCI DSS v4.0 |
|---|---|
| Change tickets / CAB | Req 6.5: documented request, impact analysis, approval, testing, rollback |
| Inventory | Req 12.5.1: a documented, current inventory |
| Incident tickets | Req 12.10: documented response with roles, timelines, and evidence; 12.10.2 annual test |
| Access workflows | Req 7.2.2 and 7.2.4: documented authorization, with access reviewed every 6 months |
| Personnel lifecycle | Req 8.3.4 and 8.8: managed, documented access for departing users |
| Document review dates | Req 12.1.2: policy reviewed at least annually |
| Document acknowledgment | Req 12.6: a per-person acknowledgment record for the QSA to sample |
| Vendor register | Req 12.8: a maintained list of service providers; `subprocessor-register.rain` starts the 12.8.1 list |
| Key and certificate inventory | Req 3.6 and 3.7: documented key lifecycle; `encryption-key-cert-register.rain` covers the inventory |
| Vulnerability remediation | Req 11.3: quarterly scans with tracked remediation; `poam-tracking-fields.rain` adds risk rating and deadlines |

The customized approach in v4.0 also calls for documented risk analysis
and evidence that controls work.

**SOC 2 Type II.** A CPA firm reports on how controls operated over an
observation period, usually 6 to 12 months.

| ITSM practice | SOC 2 Common Criteria |
|---|---|
| Change tickets / CAB | CC8.1: changes authorized, designed, tested, approved, and implemented |
| Inventory | CC6.1: logical access over information assets, scoped against a current inventory |
| Incident tickets | CC7.2 to CC7.5: identify, respond to, and recover from incidents |
| Access workflows | CC6.2 and CC6.3: provisioning and removal of authorized access |
| Personnel lifecycle | CC6.5: access removed on termination or role change |
| Vulnerability management | CC7.1: detect and monitor vulnerabilities and anomalies |

Auditors sample tickets and records during fieldwork.
`data/soc2-type2-controls.csv` (60 controls across all five Trust
Services Criteria) loads into `security-control-register.rain`.

**SOX IT general controls**, for U.S. public companies, tested under
PCAOB AS 2201:

| ITGC domain | ITSM dependency |
|---|---|
| Change management | A ticket with request, approval, test sign-off, and implementation date for each change |
| Logical access | Access request tickets, off-boarding records, and periodic access reviews |
| Computer operations | Incident records with timestamps, owners, and resolution notes |
| Program development | Change and project tickets with approval gates |

A material weakness in ITGCs, such as undocumented changes to
financial systems, can bring SEC scrutiny, restatements, and personal
liability for the CEO and CFO under Sections 302 and 906.

**ISO/IEC 27001:2022.** Certified on a three-year cycle with annual
surveillance, and recognized through NIS2 in the EU and in the UK,
Canada, Australia, Japan, Singapore, and elsewhere.

| ITSM practice | Annex A control |
|---|---|
| Change tickets / CAB | 8.32 Change Management |
| Inventory | 5.9 Inventory of Information and Other Associated Assets |
| Incident tickets | 5.26 Response to Incidents; 5.27 Learning from Incidents |
| Access workflows | 5.18 Access Rights |
| Personnel lifecycle | 6.5 Responsibilities After Termination |
| Alert-to-ticket automation | 8.16 Monitoring Activities |
| Document review dates | 5.1 Policies for Information Security |
| Document acknowledgment | 6.3 Awareness and Training; 5.10 Acceptable Use |
| Supplier and cloud register | 5.19 to 5.23 Supplier Relationships: `subprocessor-register.rain`, `cloud-environment-register.rain` |
| Key and certificate inventory | 8.24 Use of Cryptography: `encryption-key-cert-register.rain` |
| Configuration and drift detection | 8.9: see the [drift detection walkthrough](drift-detection-showcase.md) |
| Data classification | 5.12 and 5.13: `data-inventory-register.rain` |
| Vulnerability management | 8.8: `poam-tracking-fields.rain` adds remediation deadlines |

ISO 27001 auditors sample changes, incidents, access events, and
off-boarding and ask for the matching records, the same standard as
FedRAMP assessors, PCI QSAs, and SOX auditors.

**CMMC**, for DoD contractors handling Federal Contract Information
(FCI) or Controlled Unclassified Information (CUI). Level 2's practices
are the NIST SP 800-171 Rev 2 requirements, and Level 3 adds NIST SP
800-172.

| ITSM practice | CMMC Level 2 practice |
|---|---|
| Change tickets / CAB | CM.L2-3.4.4: analyze the security impact of changes before implementation |
| Inventory | CM.L2-3.4.1: baseline configurations and inventories |
| Incident tickets | IR.L2-3.6.2: track, document, and report incidents |
| Access workflows | AC.L2-3.1.1: limit access to authorized users, processes, and devices |
| Personnel lifecycle | PS.L2-3.9.2: protect CUI systems during and after terminations and transfers |
| Vulnerability remediation | RA.L2-3.11.2 and 3.11.3: periodic scanning and risk-based remediation; `vulnerability-scan-finding-fields.rain` and `poam-tracking-fields.rain` |

Level 1's 17 practices cover basic FCI safeguarding under FAR
52.204-21(b); change, incident, and inventory practices start at
Level 2. `data/cmmc-level-1-controls.csv`, `-level-2-`, and `-level-3-`
(134 distinct practices, since Level 2 includes Level 1's 17) load into `security-control-register.rain`,
whose Last Assessment Date, Result, and Assessor fields apply to every
catalog.

### The common thread

Compliance is shown by evidence that the policy was followed, each
time, for everything in scope. A ticket shows that a specific change
was approved. The control IDs differ (CM-3, 8.32, Req 6.5, op.exp.5),
and the artifact is the same: a timestamped record of what was
proposed, who approved it, what was done, and when it closed.

---

*Derived from the implementation statements of one FedRAMP High
authorization package: 409 implemented controls and enhancements as of
the SSP snapshot analyzed. Baseline per FedRAMP Rev 5 / NIST SP 800-53
Rev 5.*
