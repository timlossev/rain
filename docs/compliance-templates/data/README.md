# Control catalogs

Control lists as CSV files, ready for Assets > Import into the Security
Control register (`bundles/security-control-register.rain`) or the KSI
register (`bundles/fedramp-ksi-starter-kit.rain`).

## How to import

1. Import the matching bundle first, so the asset type exists.
2. Go to Assets > Import, pick that asset type, and upload the CSV.
3. Confirm the column mapping. Every file uses the register's own field
   names (`Name`, `External ID`, `Control ID`, `Statement ID`,
   `Control Question`), so RAIN maps them for you. The KSI file adds
   `Family` and `Related Controls`.

`Statement ID` is blank in every file. It's there so you can split a
control into lettered parts later, as several rows sharing one
`Control ID`.

You can load several catalogs into one register, for example NIST
Moderate and SOC 2. Control IDs only need to be unique within a
catalog.

## Ready to import

| File | Rows | Catalog |
|---|---|---|
| `nist-800-53-rev5-low.csv` | 424 | FedRAMP Rev 5 Low baseline, one row per FedRAMP response point |
| `nist-800-53-rev5-moderate.csv` | 688 | FedRAMP Rev 5 Moderate baseline |
| `nist-800-53-rev5-high.csv` | 791 | FedRAMP Rev 5 High baseline |
| `iso-27001-2022-annex-a-controls.csv` | 93 | ISO/IEC 27001:2022 Annex A (37 organizational, 8 people, 14 physical, 34 technological) |
| `soc2-type2-controls.csv` | 60 | SOC 2 Type II, all five Trust Services Criteria |
| `cmmc-level-1-controls.csv` | 17 | CMMC Level 1 (FAR 52.204-21(b) basic safeguarding) |
| `cmmc-level-2-controls.csv` | 110 | CMMC Level 2: the NIST SP 800-171 Rev 2 requirements with CMMC practice IDs |
| `cmmc-level-3-controls.csv` | 24 | CMMC Level 3 additions, a DoD-selected subset of NIST SP 800-172. Import with Level 2 for all 134. |
| `fedramp-20x-key-security-indicators.csv` | 46 | FedRAMP 20x Key Security Indicators, 10 families |

## Build it yourself

Two catalogs can't be shipped as data because of their licenses. Run
the script against your own downloaded copy. Each script's docstring
gives the download link and expected filename.

| Catalog | Why there's no CSV | Script |
|---|---|---|
| BSI C5:2026 (629 rows) | Licensed CC BY-ND, which forbids sharing adapted versions. Building one for your own use is fine. | `extract_c5_controls.py`, run on BSI's machine-readable YAML |
| CSA Cloud Controls Matrix v4, for CSA STAR and Singapore MTCS SS 584 | CSA requires a license to customize or embed the CCM, and MTCS SS 584 is a paid standard. | `extract_ccm_controls.py`, run on CSA's CCM spreadsheet. Its column matching is loose, and it prints any columns it can't find. It hasn't been tested on a real copy, because CSA's download needs an account. |

## Regenerating the shipped files

The other scripts (`extract_fedramp_baseline.py`,
`extract_iso27001_controls.py`, `extract_soc2_controls.py`,
`extract_cmmc_level1.py`, `extract_cmmc_level2.py`,
`extract_cmmc_level3.py`, `extract_fedramp_ksi.py`) produced the CSVs
above. You only need them when an upstream source publishes a new
version. Each docstring names its source.
