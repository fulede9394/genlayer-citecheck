# CiteCheck — portal submission draft (Projects, type 41)

Form: https://portal.genlayer.foundation/submit-contribution/?type=41
Submit with the account that owns this repo. Character counts
verified against the form limits.

## Project name
CiteCheck

## Primary tag
Developer Tools

## One-liner (limit 180)
Pin what a DOI is supposed to say — title, publisher, year, type — and GenLayer validators check the pin against the DOI's Crossref record, field by field, for a 0.1 GEN fee.

## What is this project? (limit 1000)
CiteCheck is a citation-verification service. A DOI alone proves nothing about what it points at: the claim "this DOI is the 2020 Nature paper on NumPy, published by Springer" only counts if the DOI's registry record actually says so. CiteCheck makes that claim checkable. The caller pins the expected metadata on-chain — DOI, title, publisher, year and work type — and pays a flat 0.1 GEN fee. GenLayer validators then fetch the DOI's record from Crossref, the registry the DOI resolves through, and compare every pinned field. The verdict is VERIFIED when every field matches, MISMATCH when the record exists but a pinned field differs, NOT_FOUND when Crossref has no record for the DOI, and INSUFFICIENT when the record cannot be read well enough to compare. Matching is tolerant where registries are messy (titles ignore case and punctuation; publisher names match by containment) and strict where they are not (year and type must match exactly). Evidence is stored with each check.

## How-to steps
1. Open the live demo (Website link below). The seeded checks load from the contract with no wallet connected.
2. Connect MetaMask on GenLayer StudioNet and submit the known-good pin: DOI 10.1038/s41586-020-2649-2, title "Array programming with NumPy", publisher "Springer Science and Business Media LLC", year 2020, type "journal-article". The 0.1 GEN fee is attached automatically.
3. Resolve the check: it ends VERIFIED, with evidence naming the record's metadata.
4. Submit the same DOI with the year pinned as 2019 and resolve it: it ends MISMATCH.
5. Submit DOI 10.1038/s41586-020-9999-9 with any plausible pin and resolve it: it ends NOT_FOUND.

## Expected verification outcome (limit 500, stewards only)
The seeded check on DOI 10.1038/s41586-020-2649-2 with the correct pin resolves VERIFIED (record: "Array programming with NumPy", Springer Science and Business Media LLC, 2020, journal-article; all pinned fields match). The same DOI pinned with year 2019 resolves MISMATCH (year differs, the rest match). DOI 10.1038/s41586-020-9999-9 resolves NOT_FOUND. Each submission collects the 0.1 GEN fee into the contract. All three are already executed on the linked contract — read checks 0, 1 and 2.

## Website (required)
https://genlayer-citecheck.vercel.app/

## GitHub
https://github.com/fulede9394/genlayer-citecheck

## Contract link (optional field)
https://explorer-studio.genlayer.com/address/0x972372A5F7513158E2bae204e553400299D253B9

## Evidence
- GitHub Repository (required): https://github.com/fulede9394/genlayer-citecheck
- GenLayer Explorer Contract: https://explorer-studio.genlayer.com/address/0x972372A5F7513158E2bae204e553400299D253B9

## Logo
Optional in the form — none yet; one can be generated before submitting.
