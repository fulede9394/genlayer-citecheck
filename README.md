# CiteCheck — does this DOI really carry the citation pinned for it?

**Live demo:** https://genlayer-citecheck.vercel.app/
**Contract (StudioNet):** 0x972372A5F7513158E2bae204e553400299D253B9
**Explorer:** https://explorer-studio.genlayer.com/address/0x972372A5F7513158E2bae204e553400299D253B9
**Deploy tx:** 0x89df7212a899e5bb8d8e680e9f6d76dcc241a650c51f7647618c1f49dc66a1e8

A citation-verification service on GenLayer: pin what a DOI
is supposed to say, pay a flat 0.1 GEN fee, and let
validators check the pin against the DOI's Crossref record
— field by field, with the evidence stored on-chain.

## The problem

Citations get copied wrong, DOIs get pasted from the wrong
paper, and a reference list is easy to pad with entries
nobody ever opened. A DOI by itself proves nothing about
what it points at: the claim "this DOI is the 2020 Nature
paper on NumPy, published by Springer" is only worth
anything if the registry record for that DOI actually says
so. Checking that by hand, reference by reference, is
exactly the kind of slow, skippable work that doesn't get
done.

## How CiteCheck works

1. **Pin first.** `submit_check(doi, expected_title,
   expected_publisher, expected_year, expected_type)` stores
   the whole expectation on-chain, with the 0.1 GEN fee —
   before anyone looks anything up. The pin cannot be
   quietly adjusted after the record is seen; that is what
   makes the verdict worth reading.
2. **Resolve.** `resolve_check` sends GenLayer validators
   to the DOI's record at Crossref, the public registry the
   DOI resolves through, to compare every pinned field:
   - `VERIFIED` — the record exists and every pinned field
     matches it.
   - `MISMATCH` — the record exists but at least one pinned
     field differs from it.
   - `NOT_FOUND` — Crossref has no record for this DOI.
   - `INSUFFICIENT` — the record could not be read well
     enough to compare the pinned fields.
3. **Read the evidence.** The verdict word is agreed under
   strict_eq; what the record actually carries — and which
   pinned fields matched or differed — is agreed under
   prompt_comparative and stored with the check.

The verdict is about the pin, not about the paper: a real
DOI with a wrong year pinned against it is a `MISMATCH`,
not a bad paper. Fees accrue to the contract and can be
withdrawn by its owner (`withdraw_fees`).

## Matching rules

Deliberately tolerant where registries are messy, strict
where they are not: titles compare ignoring case and
punctuation; a publisher matches when either name contains
the other (a registry's full legal name against the common
short form); the year and the work type must match exactly.

## The app

`app/` is a dependency-free web app (plain HTML/CSS/JS +
genlayer-js from CDN) that talks to the deployed contract
on StudioNet:

- Live check count and collected fees (reads need no
  wallet).
- Submit-a-check form (the 0.1 GEN fee is attached
  automatically) and one-click resolve.
- Check list with the pinned expectation, the verdict, and
  the evidence found in the record.
- Writes go through MetaMask on StudioNet and follow the
  full transaction lifecycle (submitted → accepted →
  finalized) in the UI.

Run it locally with any static server, e.g.
`npx serve app`, or open the live demo above.

## Repository layout

- `contracts/cite_check.py` — the Intelligent Contract.
- `app/` — the web app (deployed on Vercel).
- `tests/test_cases.md` — manual test cases for Studio,
  including the fee path.

## Verify it yourself

1. Open the live demo: the seeded checks load from the
   contract with no wallet.
2. Connect MetaMask (StudioNet) and submit the known-good
   pin: DOI `10.1038/s41586-020-2649-2`, title "Array
   programming with NumPy", publisher "Springer Science and
   Business Media LLC", year 2020, type "journal-article"
   (0.1 GEN fee).
3. Resolve it: the check ends `VERIFIED`, with evidence
   naming the record's metadata. Re-submit the same DOI
   with the year pinned as 2019 and resolve — expect
   `MISMATCH`.
