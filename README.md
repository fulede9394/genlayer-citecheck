# CiteCheck — does this DOI really carry the citation pinned for it?

**Live demo:** https://genlayer-citecheck.vercel.app/
**Contract (StudioNet):** 0xc2Ae4d0FbB677F0CbB266fA8166a2dfD223Cbc30
**Explorer:** https://explorer-studio.genlayer.com/address/0xc2Ae4d0FbB677F0CbB266fA8166a2dfD223Cbc30
**Deploy tx:** 0x5933e438209bfac4a40481f62c52f3e0d8d5b4ab8176ca63e7611884d6ed9591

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
   DOI resolves through. The validators extract the record's
   fields and agree them under strict_eq; the comparison
   against the pin is then deterministic code:
   - `VERIFIED` — the record exists and every pinned field
     matches it.
   - `MISMATCH` — the record exists but at least one pinned
     field differs from it.
   - `NOT_FOUND` — the DOI does not exist: Crossref's index
     lists no record for it and the DOI registry confirms
     there is no handle for it.
   - `INSUFFICIENT` — the record could not be read well
     enough to compare the pinned fields, or the DOI exists
     but Crossref holds no record for it.
3. **Read the evidence.** The stored evidence is built from
   the same extracted fields the verdict was computed from,
   so it always names the record the verdict rests on —
   and which pinned fields matched or differed.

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

## How resolution stays honest

Four failure modes are handled explicitly, because each of
them once had a plausible wrong answer:

- **A failed fetch is not an absence.** `NOT_FOUND` is
  returned only after two independent confirmations that
  there is nothing to find: Crossref's index (which answers
  even for DOIs it does not hold) lists no record for the
  DOI, and the DOI handle registry does not resolve it. A
  DOI that exists but belongs to another registration
  agency — a Zenodo/DataCite DOI, say — ends `INSUFFICIENT`,
  with the evidence saying so.
- **The lookup is bound to the pin.** The record Crossref
  returns carries its own DOI; that identifier is compared
  with the pinned DOI before any field is compared. A
  lookup that comes back carrying a different identifier
  ends `INSUFFICIENT` and proves nothing about the pin.
- **No verdict comes from model prose.** The verdict is
  computed from the record's parsed fields by deterministic
  code — there is no free-form answer in which a word like
  "VERIFIED" could be substring-matched out of a negation.
- **DOIs are fetched as written.** Lookup URLs
  percent-encode the metacharacters old DOIs carry in
  their suffixes (`<`, `>`, `#`, …), so the identifier that
  is checked is the identifier that was pinned.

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
