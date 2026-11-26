# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import typing


@gl.evm.contract_interface
class _Wallet:
    class View:
        pass

    class Write:
        pass


def _pay(recipient: Address, amount: u256) -> None:
    # An account lives on the chain layer, so paying it is an
    # external message: it goes through this contract's ghost
    # contract and is delivered when the transaction finalizes.
    if int(amount) > 0:
        _Wallet(recipient).emit_transfer(value=amount)


class CiteCheck(gl.Contract):
    """
    CiteCheck - does this DOI really carry the citation that
    was pinned for it?

    Citations get copied wrong, DOIs get pasted from the wrong
    paper, and a reference list is easy to pad with entries
    nobody ever opened. A DOI by itself proves nothing about
    what it points at: the claim "this DOI is the 2020 Nature
    paper on NumPy, published by Springer" is only worth
    anything if the registry record for that DOI actually
    says so.

    This contract runs that check as a service. Submitting a
    check costs a flat fee of 0.1 GEN, paid with the
    submission; the fee is what the verification costs,
    whether the pin turns out right or wrong. And the caller
    commits first: a check pins, on-chain and before anyone
    looks anything up, the DOI, the expected title, the
    expected publisher, the expected publication year and the
    expected work type. Validators then fetch the DOI's
    record from Crossref - the public registry the DOI
    resolves through - and compare every pinned field against
    the record.

    The verdict is about the pin, not about the paper:

      VERIFIED    - the record exists and every pinned field
                    matches it
      MISMATCH    - the record exists but at least one pinned
                    field differs from it
      NOT_FOUND   - Crossref has no record for this DOI
      INSUFFICIENT - the record could not be read well enough
                    to compare the pinned fields

    Matching is deliberately tolerant where registries are
    messy and strict where they are not: titles compare
    ignoring case and punctuation, a publisher matches when
    either name contains the other (a registry's full legal
    name against the common short form), and the year and the
    work type must match exactly. The verdict word is agreed
    under strict_eq; the evidence - the metadata actually
    found, and which pinned fields matched or differed - is
    agreed under prompt_comparative and stored with the
    check, so a reader can see what the DOI really carries
    without trusting the verdict alone. Fees accrue to the
    contract and can be withdrawn by its owner.
    """

    owner: Address

    check_count: u256
    dois: TreeMap[u256, str]
    expected_titles: TreeMap[u256, str]
    expected_publishers: TreeMap[u256, str]
    expected_years: TreeMap[u256, str]
    expected_types: TreeMap[u256, str]
    statuses: TreeMap[u256, str]
    evidence_notes: TreeMap[u256, str]

    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    MISMATCH = "MISMATCH"
    NOT_FOUND = "NOT_FOUND"
    INSUFFICIENT = "INSUFFICIENT"

    # Flat fee per check: 0.1 GEN, in wei.
    FEE_WEI = 100000000000000000

    def __init__(self):
        self.owner = gl.message.sender_address
        self.check_count = u256(0)

    @gl.public.write.payable
    def submit_check(
        self,
        doi: str,
        expected_title: str,
        expected_publisher: str,
        expected_year: int,
        expected_type: str,
    ) -> int:
        doi = doi.strip()
        expected_title = expected_title.strip()
        expected_publisher = expected_publisher.strip()
        expected_type = expected_type.strip()

        assert doi.startswith("10."), "DOI must start with 10."
        assert len(doi) >= 8, "DOI too short"
        assert len(doi) <= 120, "DOI too long"
        assert len(expected_title) >= 5, "expected title too short"
        assert len(expected_title) <= 300, "expected title too long"
        assert len(expected_publisher) >= 2, "expected publisher too short"
        assert len(expected_publisher) <= 120, "expected publisher too long"
        assert expected_year >= 1900, "expected year too early"
        assert expected_year <= 2100, "expected year too late"
        assert len(expected_type) >= 3, "expected type too short"
        assert len(expected_type) <= 40, "expected type too long"
        assert gl.message.value >= u256(self.FEE_WEI), "check fee underpaid: a check costs 0.1 GEN"

        cid = self.check_count
        self.dois[cid] = doi
        self.expected_titles[cid] = expected_title
        self.expected_publishers[cid] = expected_publisher
        self.expected_years[cid] = str(expected_year)
        self.expected_types[cid] = expected_type
        self.statuses[cid] = self.PENDING
        self.evidence_notes[cid] = ""
        self.check_count = cid + u256(1)
        return int(cid)

    @gl.public.write
    def resolve_check(self, check_id: int) -> str:
        cid = u256(check_id)
        assert cid in self.statuses, "unknown check"
        assert self.statuses[cid] == self.PENDING, "check already resolved"

        # Copy storage into locals: non-deterministic blocks may not
        # touch contract storage, they may only capture local values.
        doi = self.dois[cid]
        expected_title = self.expected_titles[cid]
        expected_publisher = self.expected_publishers[cid]
        expected_year = self.expected_years[cid]
        expected_type = self.expected_types[cid]
        record_url = "https://api.crossref.org/works/" + doi

        def judge_pin() -> str:
            try:
                page = gl.nondet.web.render(record_url, mode="text")
            except Exception:
                page = ""
            prompt = f"""Compare a pinned citation against the Crossref registry record for its DOI, using only the record below.

Pinned expectation:
- DOI: {doi}
- Title: {expected_title}
- Publisher: {expected_publisher}
- Publication year: {expected_year}
- Work type: {expected_type}

Crossref record:
{page[:4000]}

Compare every pinned field against the record:
- Title: matches when the record's title is the same, ignoring case and punctuation.
- Publisher: matches when either name contains the other, ignoring case (a full legal name against a common short form still matches).
- Year: the record's publication year (print or online) must equal the pinned year exactly.
- Type: the record's type must equal the pinned type exactly.

Reply with exactly one word, nothing else:
VERIFIED - the record exists and every pinned field matches
MISMATCH - the record exists but at least one pinned field differs
NOT_FOUND - there is no record for this DOI (the response is an error, empty, or states the DOI was not found)
INSUFFICIENT - a record came back but it is too incomplete or unreadable to compare the pinned fields"""
            raw = gl.nondet.exec_prompt(prompt).strip().upper()
            if "NOT_FOUND" in raw or "NOT FOUND" in raw:
                return "NOT_FOUND"
            if "MISMATCH" in raw:
                return "MISMATCH"
            if "VERIFIED" in raw:
                return "VERIFIED"
            return "INSUFFICIENT"

        verdict = gl.eq_principle.strict_eq(judge_pin)

        def summarize_record() -> str:
            try:
                page = gl.nondet.web.render(record_url, mode="text")
            except Exception:
                page = ""
            prompt = f"""Summarize what the Crossref record for one DOI actually says, in one or two short sentences, using only the record below.

DOI: {doi}
Pinned expectation: title "{expected_title}", publisher "{expected_publisher}", year {expected_year}, type "{expected_type}".

Crossref record:
{page[:4000]}

Name the title, publisher, publication year and type the record carries, and say which pinned fields match and which differ - for example: "Record: 'Array programming with NumPy', Springer Science and Business Media LLC, 2020, journal-article; all pinned fields match." If there is no record for this DOI, say exactly that."""
            return gl.nondet.exec_prompt(prompt).strip()

        note = gl.eq_principle.prompt_comparative(
            summarize_record,
            principle="Two summaries are equivalent when they report the same found title, publisher, year and type, and the same set of pinned fields matching or differing. Different wording does not make them different.",
        )

        self.statuses[cid] = verdict
        self.evidence_notes[cid] = note
        return verdict

    @gl.public.write
    def withdraw_fees(self, amount_wei: int) -> int:
        # The contract owner collects the accumulated check
        # fees. Nobody else can.
        assert gl.message.sender_address == self.owner, "only the owner can withdraw fees"
        amount = u256(amount_wei)
        assert amount > u256(0), "amount must be positive"
        assert amount <= self.balance, "amount exceeds the collected fees"
        _pay(self.owner, amount)
        return int(self.balance)

    @gl.public.view
    def get_check(self, check_id: int) -> typing.Any:
        cid = u256(check_id)
        assert cid in self.statuses, "unknown check"
        return {
            "id": check_id,
            "doi": self.dois[cid],
            "expected_title": self.expected_titles[cid],
            "expected_publisher": self.expected_publishers[cid],
            "expected_year": self.expected_years[cid],
            "expected_type": self.expected_types[cid],
            "status": self.statuses[cid],
            "evidence": self.evidence_notes[cid],
        }

    @gl.public.view
    def get_status(self, check_id: int) -> str:
        cid = u256(check_id)
        assert cid in self.statuses, "unknown check"
        return self.statuses[cid]

    @gl.public.view
    def get_fee_wei(self) -> int:
        return self.FEE_WEI

    @gl.public.view
    def get_balance(self) -> int:
        return int(self.balance)

    @gl.public.view
    def get_check_count(self) -> int:
        return int(self.check_count)
