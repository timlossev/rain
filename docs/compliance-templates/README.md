# Compliance starter templates

Ready-made registers, ticket fields, and export formats for common
compliance work. Import one, and you skip building it by hand. None are
required to use RAIN.

## What's here

| Folder | Contains | Import it at |
|---|---|---|
| `bundles/` | `.rain` config bundles: asset types, ticket fields, export profiles, recipes | Admin > Config Bundles > Tenant > Import |
| `data/` | Control catalogs as `.csv`, plus the scripts that build them ([details](data/README.md)) | Assets > Import |
| `transforms/` | `.jq` filters that turn an export into a standard format | The "JSON transform" option on Tickets or Assets export, or a saved document |

A bundle imports into whichever tenant you're working in. It adds only
what it describes, such as an asset type and its fields, and leaves
everything else alone. Afterwards you can rename, add, or remove
fields, as with anything you built yourself.

## Pick by goal

### Track controls against a framework

1. Import `bundles/security-control-register.rain`. It creates a
   Security Control asset type: control ID, statement ID, question,
   implementation status, narrative, responsible role, parameters,
   remarks, and last assessment date, result, and assessor.
2. Import a catalog from `data/` into it, so you start with every
   control listed:

| Catalog | File | Rows |
|---|---|---|
| FedRAMP Rev 5 Low / Moderate / High (NIST SP 800-53) | `nist-800-53-rev5-low.csv`, `-moderate.csv`, `-high.csv` | 424 / 688 / 791 |
| ISO/IEC 27001:2022 Annex A | `iso-27001-2022-annex-a-controls.csv` | 93 |
| SOC 2 Type II | `soc2-type2-controls.csv` | 60 |
| CMMC Level 1 | `cmmc-level-1-controls.csv` | 17 |
| CMMC Level 2 (NIST SP 800-171) | `cmmc-level-2-controls.csv` | 110 |
| CMMC Level 3 (additions to Level 2, from NIST SP 800-172) | `cmmc-level-3-controls.csv` | 24 |
| FedRAMP 20x Key Security Indicators | `fedramp-20x-key-security-indicators.csv` | 46 |
| BSI C5:2026 | Run `extract_c5_controls.py` | 629 |
| CSA Cloud Controls Matrix (CSA STAR, Singapore MTCS) | Run `extract_ccm_controls.py` | Varies |

C5 and the CCM ship as scripts, because their licenses don't allow
redistributing converted data. You can import several catalogs into
the same register. See [`data/README.md`](data/README.md).

3. To track audits, import `bundles/assessment-register.rain`. It holds
   one row per engagement (scope, assessor, dates, overall result).
   Per-control results go on the Security Control rows, updated by
   re-importing the register's CSV. File a ticket for each finding and
   link it to the control.

Walkthrough: [OSCAL SSP showcase](../oscal-ssp-showcase.md).

### Keep registers that auditors ask for

Each of these creates one asset type.

| Bundle | Register | Supports |
|---|---|---|
| `risk-register.rain` | Risks | NIST RA-3 |
| `subprocessor-register.rain` | Third-party vendors and processors, including FedRAMP third-party resources | NIST SR-2, SR-6; PCI DSS 12.8; ISO 27001 5.19 to 5.23 |
| `contractor-access-register.rain` | Individual contractor access | NIST PS-7 |
| `data-inventory-register.rain` | Data assets | NIST RA-2; ISO 27001 5.12, 5.13 |
| `system-interconnection-register.rain` | System interconnections | NIST CA-3 |
| `software-inventory-register.rain` | Running software components (SBOM) | FedRAMP CR26 inventory review |
| `software-license-register.rain` | Software licenses and renewals | NIST CM-10 |
| `cloud-environment-register.rain` | Cloud environments | NIST CM-2, CM-8(3), SI-7 (see [drift detection](../drift-detection-showcase.md)) |
| `encryption-key-cert-register.rain` | Keys and certificates, with FIPS validation details | NIST SC-12, SC-13; ISO 27001 8.24; FedRAMP CR26 crypto module review |
| `piv-cac-card-issuance.rain` | PIV/CAC card issuance | NIST IA-2, PE-2, PS-3 |
| `six-sigma-infraction-register.rain` | Process defects with DMAIC phase and corrective action | ISO 9001:2015 clause 10.2 |

### Add compliance fields to tickets

Each of these adds custom fields to one or more ticket types.

| Bundle | Adds | To |
|---|---|---|
| `poam-tracking-fields.rain` | POA&M tracking (NIST CA-5) | Vulnerabilities |
| `vulnerability-scan-finding-fields.rain` | Scanner details from Nessus, OpenVAS/GVM, or Amazon Inspector imports (NIST RA-5) | Vulnerabilities |
| `case-management-fields.rain` | Investigation fields: subject, suspected violation, status, findings, disposition | Incidents |

Case management adds fields only. Every user with access to the tenant
can see every ticket, so it doesn't restrict who can see a sensitive
investigation.

### Produce FedRAMP submissions

These bundles add the fields FedRAMP's 2026 schemas need. The matching
transforms turn your tickets and assets into the submission files.

| Submission | Bundle | Transform | Source data |
|---|---|---|---|
| Significant Change Notification | `fedramp-scn-fields.rain` | `fedramp-scn-export.jq` | Change tickets |
| Vulnerability Detail Report (VER-RPT-VDT) | `fedramp-ver-fields.rain` and `fedramp-ocr-fields.rain` | `fedramp-vdt-export.jq` | Vulnerabilities not accepted, for a period |
| Accepted Vulnerability Info (VER-RPT-AVI) | `fedramp-ver-fields.rain` and `fedramp-ocr-fields.rain` | `fedramp-avi-export.jq` | Accepted vulnerabilities, for a period |
| Historical VER report | `fedramp-ver-fields.rain` | `fedramp-historical-ver-export.jq` | All current vulnerabilities |
| Incident Report (initial, ongoing, final) | `fedramp-incident-report-fields.rain` | `fedramp-incident-report-export.jq` | Incident tickets |
| Ongoing Certification Report | `fedramp-ocr-fields.rain` | `fedramp-ocr-export.jq` | Accepted vulnerabilities, major changes, reportable incidents |
| Certification Package Overview | `fedramp-certification-package.rain`, `fedramp-package-contacts.rain`, `fedramp-package-repositories.rain` | `fedramp-package-overview-export.jq`, `-contacts-export.jq`, `-repositories-export.jq` | Three asset types, combined with an Export Recipe |
| Security Decision Record | `fedramp-ksi-starter-kit.rain` | `fedramp-security-decision-record-export.jq`, `fedramp-ksi-export.jq`, `fedramp-ksi-sdr-assembly.jq` | Security Control and KSI registers, combined by the kit's recipe |
| Continuous Monitoring submissions | `conmon-submission-register.rain` | None | One row per monthly package delivered |

The Certification Package bundles only apply to a tenant that is itself
a FedRAMP cloud service provider.

Some transforms have constants at the top, such as your certification
package URL or the reporting period. Set them once; each file's header
explains how. A required field RAIN can't fill from your data comes out
as an empty placeholder, so the output is valid JSON but needs those
gaps filled by hand. The Ongoing Certification Report is mostly
narrative, so expect to write its summary sections each quarter.

Walkthroughs: [FedRAMP CR26](../fedramp-cr26-showcase.md) (Significant
Change Notifications, SBOM, crypto modules, ConMon) and
[FedRAMP 20x KSIs](../fedramp-ksi-showcase.md).

### Build an OSCAL System Security Plan

A full SSP combines three sources: system characteristics, components,
and control implementation.

| Bundle | Use when |
|---|---|
| `oscal-ssp-starter-kit.rain` | Starting fresh. Creates the three asset types (Certification Package, Software Component, Security Control), three export profiles, and the recipe. |
| `oscal-ssp-export-recipe.rain` | You already have those asset types. Adds only the profiles and recipe. |

The transforms involved are `oscal-control-implementation.jq` (usable on
its own, for a control-implementation fragment),
`oscal-system-characteristics.jq`, `oscal-system-implementation.jq`, and
`oscal-ssp-assembly.jq`. After import, attach the recipe's filters as
documents; bundles carry configuration and never documents.

Walkthrough: [OSCAL SSP showcase](../oscal-ssp-showcase.md), section 5.

### Answer FedRAMP 20x Key Security Indicators

FedRAMP 20x measures a cloud service against 46 Key Security Indicators
(KSIs) in 10 families. FedRAMP publishes them as machine-readable data
in [github.com/FedRAMP/rules](https://github.com/FedRAMP/rules). As a
U.S. government work, they ship here as a ready CSV.

1. Import `bundles/fedramp-ksi-starter-kit.rain`. It creates the Key
   Security Indicator asset type and its own copy of Security Control,
   so it works without the control register.
   (`fedramp-ksi-export-recipe.rain` adds just the recipe, if you have
   both registers already.)
2. Import `data/fedramp-20x-key-security-indicators.csv`.
3. For each indicator, fill in implementation status, narrative,
   validation, assessment, tests, and evidence.
4. Run the recipe with the destination "Save to a Document" and the
   Trust Center option on. The Security Decision Record is published
   on the tenant's Trust Center at once.

File a ticket for any indicator that is partly or not implemented, and
link it to the indicator. For an indicator that calls for continuous
evidence, a recurring calendar entry makes a good re-check reminder.

Walkthrough: [FedRAMP 20x KSI showcase](../fedramp-ksi-showcase.md).

## Missing a framework?

If you work against a framework that isn't covered here, contact us
(see Support in the [root README](../../README.md#support)) and we'll
look at adding it.
