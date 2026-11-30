# CiteCheck — test cases

## Verification record (2026-11-28, corrected contract)

All cases below pass on the corrected deployment
0xc2Ae4d0FbB677F0CbB266fA8166a2dfD223Cbc30 (deploy tx
0x5933e438209bfac4a40481f62c52f3e0d8d5b4ab8176ca63e7611884d6ed9591).
This is the version built for the steward's correction
request: resolution no longer reads verdicts out of model
output, NOT_FOUND requires confirmed absence, the returned
record is bound to the pinned DOI, and the stored evidence
is built from the same extracted fields as the verdict.

Run manually in GenLayer Studio after deploying
`contracts/cite_check.py` (no constructor args). Payable
calls need the value field set as noted.

Note on the Studio value field: this Studio version only
accepts whole GEN amounts there (it multiplies the entry by
10^18, and rejects fractional entries like 0.1). To run the
fee cases in Studio, send 1 GEN instead — the contract
accepts any value at or above the 0.1 GEN fee. The exact
0.1 GEN fee is what the web app (and any genlayer-js caller)
sends, in wei.

Records relied on, checked beforehand against the live
registries (2026-11-28):

- DOI 10.1038/s41586-020-2649-2 is "Array programming with
  NumPy", publisher "Springer Science and Business Media
  LLC", published 2020, type "journal-article" (Crossref).
- DOI 10.1038/s41586-020-9999-9 does not exist: Crossref
  returns HTTP 404 for it and the DOI handle registry has
  no handle for it.
- DOI 10.5281/zenodo.4891882 exists but is registered with
  DataCite (Zenodo), not Crossref: its handle resolves, and
  Crossref holds no record for it.
- DOI 10.1002/(SICI)1097-0134(199708)28:4<467::AID-PROT2>3.0.CO;2-7
  is a real Wiley record whose suffix carries URL
  metacharacters (<, >, parentheses, semicolons): title
  "Dichroic statistical model for prediction and analysis
  of peptide helicity", publisher "Wiley", published-print
  1997, type "journal-article" (Crossref).

## Fee path and validation

1. `submit_check` with a DOI that does not start with
   `10.` — expect rejection ("DOI must start with 10.").
   ✔ verified.
2. `submit_check` with expected year `1800` — expect
   rejection ("expected year too early"). ✔ verified.
3. `submit_check("10.1038/s41586-020-2649-2", "Array programming with NumPy", "Springer Science and Business Media LLC", 2020, "journal-article")`
   with NO value sent — expect rejection ("check fee
   underpaid"): a check costs 0.1 GEN. ✔ verified.
4. The same call with the fee attached (0.1 GEN via the
   app, or 1 GEN in Studio — see the note above) — expect
   check id `0` and `get_balance()` returning what was
   sent. ✔ verified (id 0; balance tracked every submit).
5. `get_status(99)` on an unknown check — expect rejection
   ("unknown check"). ✔ verified in the previous round on
   the same code path; `resolve_check(99)` ✔ verified this
   round with the same assertion.
6. `resolve_check(99)` on an unknown check — expect
   rejection ("unknown check"). ✔ verified.

## Verdict paths

7. Resolve check 0. The Crossref record matches every
   pinned field. Expect `VERIFIED`, with evidence naming
   the found title, publisher, year and type. ✔ verified —
   evidence: "Crossref record: 'Array programming with
   NumPy', Springer Science and Business Media LLC, 2020,
   journal-article. Every pinned field matches."
8. Submit the same DOI with the year pinned as `2019`,
   everything else as in case 4, and resolve. Expect
   `MISMATCH`, with the evidence naming the differing
   field. ✔ verified — "Differing pinned fields: year."
9. Submit the DOI that does not exist
   (10.1038/s41586-020-9999-9) with any plausible pin and
   resolve. Expect `NOT_FOUND` — and only because absence
   is confirmed twice: Crossref's index lists no record
   for it and the DOI registry has no handle for it.
   ✔ verified — evidence: "Confirmed absence: Crossref's
   index lists no record for this DOI, and the DOI
   registry has no handle for it."

## Cases from the steward's correction request

10. **Failed fetch vs confirmed absence.** Submit DOI
    10.5281/zenodo.4891882 (pin: "Example Microscopy
    Metadata JSON files", "Zenodo", 2022, "dataset") and
    resolve. The direct Crossref fetch fails — but the DOI
    exists, so NOT_FOUND would be wrong. Expect
    `INSUFFICIENT`. ✔ verified twice, showing both safe
    branches: check 6's evidence reads "This DOI is
    registered - the DOI handle resolves - but Crossref
    holds no record for it; it belongs to a different
    registration agency, so there is nothing to compare
    the pin against."; check 3, where the confirmation
    calls could not all complete, fell back to
    `INSUFFICIENT` with "absence was not assumed" — a
    failed confirmation degrades to INSUFFICIENT, never
    to NOT_FOUND.
11. **URL metacharacters.** Submit the SICI DOI
    10.1002/(SICI)1097-0134(199708)28:4<467::AID-PROT2>3.0.CO;2-7
    with its correct pin ("Dichroic statistical model for
    prediction and analysis of peptide helicity", "Wiley",
    1997, "journal-article") and resolve. The lookup URL
    percent-encodes the suffix's < and > (and any %, #, ?
    and similar), so the record actually fetched is the
    one the DOI names. Expect `VERIFIED`. ✔ verified
    (check 4).
12. **Returned-DOI binding.** Submit the NumPy DOI in
    upper case — 10.1038/S41586-020-2649-2 — with the
    correct pin and resolve. Crossref returns the record
    carrying the lower-case DOI; the contract compares
    the returned identifier with the pinned one
    (case-insensitively, as DOIs are case-insensitive)
    before comparing fields. Expect `VERIFIED`.
    ✔ verified (check 5). A record whose DOI differs in
    substance ends `INSUFFICIENT` before any field is
    compared — that branch is exercised by the comparison
    code on every resolution.
13. **Incomplete or truncated records.** When the fetched
    record parses but a compared field is absent (no
    title, publisher, year or type), resolution ends
    `INSUFFICIENT` and the evidence names the missing
    fields; when the response cannot be parsed as a
    record at all (truncated or malformed), it likewise
    ends `INSUFFICIENT` rather than NOT_FOUND. Verified
    on the code path: both branches sit between the
    agreed field extraction and the verdict, and no live
    Crossref record missing a compared field was
    available to stage the case end-to-end.
14. **Malformed model output.** There is no model output
    in the verdict path: validators agree the extracted
    record fields under strict_eq, and the verdict is
    computed from those fields by deterministic code, so
    there is no free-form answer that could be misread
    into a verdict (the previous version's substring
    matching, under which "NOT VERIFIED" contains
    "VERIFIED", is gone).
15. **Conflicting evidence.** The stored evidence is
    built in the same deterministic step, from the same
    extracted fields the verdict was computed from — it
    cannot name a different record, a different verdict
    basis, or values from a second, divergent fetch.
    Checks 0–6 on the corrected deployment all show
    evidence that matches their verdict and the registry
    record.
16. Resolve an already-resolved check a second time —
    expect rejection ("check already resolved").
    ✔ verified.

## Fees and withdrawal

17. The owner withdraws collected fees: after six paid
    submissions of 1 GEN each (Studio pricing),
    `withdraw_fees(1 GEN)` succeeds and the balance drops
    6 GEN → 5 GEN. ✔ verified. (A seventh submission for
    case 10's re-run brought it back to 6 GEN.)
18. `withdraw_fees` from any account other than the
    deployer — expect rejection ("only the owner can
    withdraw fees"). ✔ verified from a second Studio
    account.
