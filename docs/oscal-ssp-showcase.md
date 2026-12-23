# OSCAL System Security Plan walkthrough

The control-implementation section of a System Security Plan is a long
list of questions, one or more per control: how is this done here?
This walkthrough answers them in RAIN using the FedRAMP Rev 5 High
baseline, on a live instance. You import the control set, answer part
of it, and export OSCAL.

The files live in [`compliance-templates/`](compliance-templates/README.md).

## 1. Import the baseline as a control register

[`security-control-register.rain`](compliance-templates/bundles/security-control-register.rain)
adds a Security Control asset type with these fields: Control ID,
Statement ID, Control Question, Implementation Status, Narrative,
Responsible Role, Parameters, and Remarks.

[`nist-800-53-rev5-high.csv`](compliance-templates/data/nist-800-53-rev5-high.csv)
is the FedRAMP Rev 5 High baseline, parsed from the resolved OSCAL
catalog in
[oscal-compass/compliance-trestle-fedramp](https://github.com/oscal-compass/compliance-trestle-fedramp).
It has 791 rows, one per FedRAMP response point (each spot the catalog
marks for an SSP author's answer), covering all 410 controls and
enhancements. Low and Moderate ship the same way, with 424 and 688
rows.

![Assets Import screen with the High baseline CSV selected](screenshots/oscal-01-import-high-baseline.png)

Choose asset type Security Control, format CSV, and the baseline file.
The CSV headers match the asset type's field labels, so the mapping
screen fills in every column:

![Column mapping, fully auto-suggested](screenshots/oscal-02-import-mapping.png)

```
791 CREATED   0 UPDATED
```

![Import result](screenshots/oscal-03-import-result.png)

In a few seconds the whole baseline is a browsable register.

## 2. Work the register

Each row is an asset, so you answer a control with Edit, fill in, and
Save. Before:

![AC-2(a), unanswered](screenshots/oscal-04-control-before.png)

The Control Question comes from the baseline: "Define and document the
types of accounts allowed and specifically prohibited for use within
the system." Implementation Status and Narrative start blank for your
team to fill in. After:

![AC-2(a), answered](screenshots/oscal-05-control-after.png)

Status `Implemented`, a narrative, and a responsible role. Six more
controls were answered across the AC, AU, CP, IA, SC, and SI families.
One, SC-7(a), is `Partially Implemented`: boundary protection is in
place while the exception inventory is reconciled.

## 3. Browse and assign at scale

The Assets list, filtered to Security Control, shows the register:

![The Security Control register, filtered](screenshots/oscal-06-register-list.png)

The filter narrows the tenant's 793 assets to the 791 controls. Every
asset feature applies: search by Control ID or title, assign an owner,
link the ticket that tracks a gap, attach evidence documents, and flag
controls due for review.

## 4. Export OSCAL

Assets > Export, format JSON, with the
[`oscal-control-implementation.jq`](compliance-templates/transforms/oscal-control-implementation.jq)
transform attached:

![Export screen, all Security Control columns selected](screenshots/oscal-07-export-screen.png)

The result is an OSCAL `control-implementation` section built from all
791 rows: 410 `implemented-requirements`, one per control, each with a
valid, unique `uuid`. A control answered as a whole exports flat.
`ia-2.1` (Multi-factor Authentication to Privileged Accounts) came out
as:

```json
{
  "uuid": "00000000-0000-4000-8000-000009000347",
  "control-id": "ia-2.1",
  "props": [
    { "name": "implementation-status", "value": "implemented" }
  ],
  "description": "All privileged accounts authenticate via the corporate SSO provider with TOTP-based MFA enforced at the identity provider; break-glass accounts use hardware security keys stored in a sealed physical safe with dual-custody access logging.",
  "responsible-roles": [ { "role-id": "isso" } ]
}
```

A control tracked by lettered part nests its parts in `statements`.
`ac-2` (Account Management) has parts a through l, and only part a is
answered so far, which the export reflects:

```json
{
  "uuid": "00000000-0000-4000-8000-000009000030",
  "control-id": "ac-2",
  "props": [ { "name": "implementation-status", "value": "implemented" } ],
  "statements": [
    {
      "statement-id": "ac-2_smt.a",
      "uuid": "00000000-0000-4000-8000-000000000030",
      "description": "Account types (standard user, service, and privileged administrator) are defined in the Account Management SOP and enforced through the identity provider's group taxonomy; only these three types may be provisioned in any environment."
    },
    { "statement-id": "ac-2_smt.b", "uuid": "00000000-0000-4000-8000-000000000031", "description": "" },
    { "statement-id": "ac-2_smt.c", "uuid": "00000000-0000-4000-8000-000000000032", "description": "" }
  ]
}
```

You can export at any stage. Each export is a snapshot of progress,
here 7 of 410 controls answered.

## 5. The full System Security Plan

A complete SSP also needs `system-characteristics` (system name, FIPS
categorization) and `system-implementation` (the component inventory).
Export Recipes produce all three sections in one file: they run several
saved exports and merge the results.

### Quickest setup

[`oscal-ssp-starter-kit.rain`](compliance-templates/bundles/oscal-ssp-starter-kit.rain)
includes three asset types (FedRAMP Certification Package, Software
Component, and Security Control), their fields, three export profiles,
and the recipe.

1. Admin > Config Bundles > Tenant > Import the kit.
2. Fill in one Certification Package row and your software inventory.
3. Create a Document from each of the four `transforms/oscal-*.jq`
   files and attach them to the recipe (see the table below).

### What the recipe runs

| Step | Source | Filter |
|---|---|---|
| `characteristics` | FedRAMP Certification Package | `oscal-system-characteristics.jq` |
| `components` | Software Component | `oscal-system-implementation.jq` |
| `controls` | Security Control (sections 1 to 4) | `oscal-control-implementation.jq` |

The assembly filter, `oscal-ssp-assembly.jq`, combines the three into
one `system-security-plan`.

### If you already have the register

Import [`oscal-ssp-export-recipe.rain`](compliance-templates/bundles/oscal-ssp-export-recipe.rain)
for the three profiles and the recipe on their own. It expects
`fedramp-certification-package.rain`, `software-inventory-register.rain`,
and `security-control-register.rain` to be imported already.

Config bundles carry configuration, and filter Documents are data, so
in both cases you create the four filter Documents from `transforms/`
and attach them under Export Recipes.

### Placeholders

`system-implementation.users` and `back-matter.resources` export
empty. Everything else comes from your data.

## Alongside a GRC platform

RAIN gives you a control register at baseline scale, per-control owners
and status, evidence links to tickets and documents, field-level
history, and OSCAL export, in the system that already holds your
tickets and assets.

Dedicated GRC platforms add cross-framework answer reuse, continuous
monitoring tied to live infrastructure, assessment-cycle workflows, and
assessor-facing reports. If you use one, RAIN's OSCAL export is the
hand-off format to feed it.

## Try it yourself

1. Admin > Config Bundles > Tenant > Import
   `security-control-register.rain`.
2. Assets > Import: asset type Security Control, format CSV,
   `nist-800-53-rev5-high.csv` (or the `-low` or `-moderate` file).
3. Answer controls: Assets, filter to Security Control, then Edit.
4. Assets > Export: format JSON, with `oscal-control-implementation.jq`
   as the transform. Upload it, or save it as a `.jq` Document to reuse
   on later exports.
