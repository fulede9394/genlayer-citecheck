# CiteCheck — test cases

## Verification record (2026-11-26)

All 11 cases pass, verified on the shipped deployment
(0x972372A5F7513158E2bae204e553400299D253B9): VERIFIED,
MISMATCH and NOT_FOUND on the live Crossref record; every
rejection carried the exact assertion quoted in the case;
the owner withdrew 1 GEN of collected fees (balance 3 GEN
→ 2 GEN afterwards, from the Studio-priced submissions)
and a second account's withdrawal was rejected.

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

The live cases use a real, stable Crossref record, checked
beforehand (fetched 2026-11-26): DOI
10.1038/s41586-020-2649-2 is "Array programming with
NumPy", Nature, publisher "Springer Science and Business
Media LLC", published 2020, type "journal-article". A DOI
that does not exist (10.1038/s41586-020-9999-9) returns
HTTP 404 from the Crossref API.

## Fee path and validation

1. `submit_check` with a DOI that does not start with
   `10.` — expect rejection ("DOI must start with 10.").
2. `submit_check` with expected year `1800` — expect
   rejection ("expected year too early").
3. `submit_check("10.1038/s41586-020-2649-2", "Array programming with NumPy", "Springer Science and Business Media LLC", 2020, "journal-article")`
   with NO value sent — expect rejection ("check fee
   underpaid"): a check costs 0.1 GEN.
4. The same call with the fee attached (0.1 GEN via the
   app, or 1 GEN in Studio — see the note above) — expect
   check id `0`, `get_check_count()` returns `1`, and
   `get_balance()` returns exactly what was sent
   (100000000000000000 for 0.1 GEN).
5. `get_status(99)` on an unknown check — expect rejection
   ("unknown check").
6. `resolve_check(99)` on an unknown check — expect rejection
   ("unknown check").

## Non-deterministic verdict paths

7. Resolve the check from case 4. The Crossref record
   matches every pinned field. Expect `VERIFIED`, with
   evidence naming the found title, publisher, year and
   type.
8. Submit the same DOI with one pinned field wrong —
   expected year `2019`, everything else as in case 4,
   value 0.1 GEN — and resolve it. The record exists but
   the year differs. Expect `MISMATCH`.
9. Submit a DOI that does not exist —
   `10.1038/s41586-020-9999-9` with any plausible pinned
   fields, value 0.1 GEN — and resolve it. Crossref has no
   record for it. Expect `NOT_FOUND`.
10. Resolve an already-resolved check a second time —
    expect rejection ("check already resolved"). The
    verdict stays with its own record; a corrected pin is
    a new check.
11. `withdraw_fees` from any account other than the
    deployer — expect rejection ("only the owner can
    withdraw fees"). The owner can withdraw up to the
    total fees collected (0.3 GEN after three checks that
    each paid exactly 0.1 GEN).
