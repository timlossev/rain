# RAIN and EUCS

How RAIN supports an organization pursuing the EU Cybersecurity
Certification Scheme for Cloud Services (EUCS). The
[ITSM controls mapping](itsm-controls-mapping.md) covers other
frameworks control by control; this document works by EUCS domain.

## About EUCS

EUCS is a candidate certification scheme from ENISA under the EU
Cybersecurity Act (Regulation (EU) 2019/881). Drafts have circulated
since 2020, and the scheme is still awaiting formal adoption, so the
control catalog can change. This assessment uses the scheme's stable
structure: its assurance levels and control domains.

The three assurance levels are Basic, Substantial, and High. The
catalog builds on the German BSI C5 catalogue and cross-references
ISO/IEC 27001 and the CSA Cloud Controls Matrix.

EUCS certifies cloud service providers (CSPs) and their services. RAIN
is a self-hosted tool a CSP uses to keep the records an assessor
samples. The certification itself applies to the CSP's cloud service.

## Fit by domain

- **Primary**: RAIN's records are the artifact an assessor samples.
- **Supporting**: RAIN holds evidence for a control that is mostly
  carried out elsewhere.

| EUCS domain | Fit | What RAIN contributes |
|---|---|---|
| Asset Management | Primary | Custom asset types and fields with CSV, JSON, and Excel import and export: the inventory an assessor samples. |
| Change and Configuration Management | Primary | Change tickets with approval steps, timestamps, and a full history. |
| Incident Management | Primary | Incident tickets with timelines, Event Promotion Policies, and root-cause hints. |
| Operational Security | Supporting | Tickets produced by operational procedures, fed by your own monitoring and scanning tools. |
| Human Resources | Supporting | Per-user last sign-in, exportable as CSV, to find dormant accounts. |
| Compliance | Supporting | A document repository with review dates, tracked read acknowledgments, PDF export, and a public Trust Center. |
| Identity and Access Management | Supporting | Roles, local accounts, LDAP/AD, SAML, and dormant-account reports for access to RAIN. |
| Business Continuity | Supporting | Tickets and documents that record BC exercises, plus a review date on the BC plan. |
| Organisation of Information Security | Supporting | Versioned policies with review dates and staff acknowledgment as evidence of periodic review. |
| Risk Management | Supporting | A starter Risk Register with likelihood, impact, treatment, and review-date fields. |
| Cryptography and Key Management | Supporting | An Encryption Key / Certificate register tracking lifecycle, algorithm, FIPS validation, and rotation owner. |
| Procurement Management | Supporting | A starter Subprocessor Register: vendors, data processed, hosting region, and contract and DPA review dates. |
| User Documentation | Supporting | Publishing through the document repository, PDF export, and the Trust Center. |
| Development of Information Systems | Supporting | Change tickets that record code review and release approval. |
| Government Investigation Requests | Supporting | Intake, legal review, and sign-off as an approval workflow, such as a Service Catalog item with an approval flow. Every user in a tenant can read its tickets, so keep these requests in a tenant limited to Legal. |

Physical Security, Communication Security, and Portability and
Interoperability concern the CSP's data centers, network, and service
design, and sit with those teams.

The register templates mentioned above are in
[`compliance-templates/`](compliance-templates/README.md).

## Sovereignty at High assurance

Drafts of the High level have included requirements on a CSP's exposure
to legal access requests from non-EU governments. This is the most
debated part of the scheme. It turns on corporate structure, ownership,
and hosting jurisdiction.

RAIN fits any answer to it: it is self-hosted, has no external service
dependencies, and runs fully air-gapped, so it stays wherever the CSP
places it.

## Summary

RAIN is a strong source of evidence for Asset Management, Change and
Configuration Management, and Incident Management, and supports most
other domains with registers, documents, and approval records. Use it
as the record-keeping layer beneath your EUCS control implementation.

*Based on EUCS draft materials published by ENISA. This is general
guidance, offered without legal or certification advice. Confirm the
scheme's current status and control text with ENISA or your national
cybersecurity authority.*
