# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
import typing
import json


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


def _norm_text(text: str) -> str:
    # Comparison form for titles and publisher names: lower
    # case, letters and digits only. Registries are messy
    # about case and punctuation; they are not messy about
    # the words themselves.
    out = ""
    for ch in text.lower():
        if ch.isalnum():
            out += ch
    return out


def _encode_doi_path(doi: str) -> str:
    # Percent-encode the characters that would break or
    # change the meaning of a lookup URL. Old DOIs carry
    # characters like <, > and # in their suffixes; sent raw,
    # the lookup would silently fetch something else or
    # nothing at all. The characters Crossref itself keeps
    # raw in DOI paths ( / ( ) : ; and friends ) stay raw.
    out = doi.replace("%", "%25")
    out = out.replace("<", "%3C")
    out = out.replace(">", "%3E")
    out = out.replace("#", "%23")
    out = out.replace("?", "%3F")
    out = out.replace('"', "%22")
    out = out.replace(" ", "%20")
    out = out.replace("[", "%5B")
    out = out.replace("]", "%5D")
    out = out.replace("\\", "%5C")
    out = out.replace("^", "%5E")
    out = out.replace("`", "%60")
    out = out.replace("{", "%7B")
    out = out.replace("|", "%7C")
    out = out.replace("}", "%7D")
    return out


def _encode_query(doi: str) -> str:
    # The same encoding, plus the characters that are safe
    # in a path but structural inside a query string.
    out = _encode_doi_path(doi)
    out = out.replace("&", "%26")
    out = out.replace("=", "%3D")
    out = out.replace("+", "%2B")
    return out


def _year_of(msg: typing.Any) -> int:
    # The record's publication year: print first, then
    # online, then the generic issued/published dates.
    # Returns 0 when the record carries no usable year.
    for key in ("published-print", "published-online", "issued", "published"):
        try:
            node = msg.get(key)
            if isinstance(node, dict):
                parts = node.get("date-parts")
                if isinstance(parts, list) and len(parts) > 0:
                    first = parts[0]
                    if isinstance(first, list) and len(first) > 0:
                        return int(first[0])
        except Exception:
            pass
    return 0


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
      NOT_FOUND   - the DOI does not exist: the DOI registry
                    confirms there is no handle for it, and
                    Crossref's index lists no record for it
      INSUFFICIENT - the record could not be read well enough
                    to compare the pinned fields, or the DOI
                    exists but Crossref holds no record for
                    it (a different registration agency)

    Matching is deliberately tolerant where registries are
    messy and strict where they are not: titles compare
    ignoring case and punctuation, a publisher matches when
    either name contains the other (a registry's full legal
    name against the common short form), and the year and the
    work type must match exactly.

    Resolution is deterministic about everything except the
    fetch itself. Validators fetch the record and extract
    its fields - the DOI it carries, title, publisher, year,
    type - and agree that extraction under strict_eq; the
    comparison against the pin is then plain code, and the
    stored evidence is built from the same extracted fields,
    so the evidence can never disagree with the verdict or
    with the source. No verdict is ever read out of a
    model's free-form answer. The record's own DOI is
    checked against the pinned DOI before anything is
    compared: a lookup that comes back carrying a different
    identifier proves nothing about the pin. And a failed
    fetch is never treated as absence: NOT_FOUND requires
    the registry side to confirm, twice over, that there is
    nothing to find - the DOI handle does not resolve, and
    Crossref's index (which answers even for DOIs it does
    not hold) lists no record for it. A DOI that resolves
    but belongs to another agency, a record that arrives
    truncated, a field the record simply does not carry -
    all of those end INSUFFICIENT, with the evidence saying
    which. Lookup URLs are built with the DOI's special
    characters percent-encoded, so the identifier that is
    checked is the identifier that was pinned. Fees accrue
    to the contract and can be withdrawn by its owner.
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
        assert " " not in doi, "DOI must not contain spaces"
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
        enc_doi = _encode_doi_path(doi)
        record_url = "https://api.crossref.org/works/" + enc_doi

        def fetch_record() -> str:
            # Fetch the DOI's Crossref record and extract the
            # fields the pin is compared against. Returns a
            # small JSON document, or a failure code: THREW
            # when the fetch itself failed, BADJSON when an
            # answer came back that is not a readable record
            # (truncated, malformed, or not a work record).
            try:
                page = gl.nondet.web.render(record_url, mode="text")
            except Exception:
                return "THREW"
            try:
                data = json.loads(page)
            except Exception:
                return "BADJSON"
            if not isinstance(data, dict):
                return "BADJSON"
            msg = data.get("message")
            if not isinstance(msg, dict):
                return "BADJSON"
            rec = {}
            rec["doi"] = str(msg.get("DOI", ""))
            titles = msg.get("title")
            if isinstance(titles, list) and len(titles) > 0:
                rec["title"] = str(titles[0])
            else:
                rec["title"] = ""
            rec["publisher"] = str(msg.get("publisher", ""))
            rec["type"] = str(msg.get("type", ""))
            rec["year"] = _year_of(msg)
            return json.dumps(rec, sort_keys=True)

        record_raw = gl.eq_principle.strict_eq(fetch_record)

        verdict = ""
        note = ""

        if record_raw != "THREW" and record_raw != "BADJSON":
            # The record arrived. Everything from here is
            # deterministic comparison of the agreed fields
            # against the pin - no model output is involved,
            # so there is no verdict wording to misread.
            rec = json.loads(record_raw)
            found_title = rec["title"]
            found_publisher = rec["publisher"]
            found_type = rec["type"]
            found_year = rec["year"]
            found_doi = rec["doi"]
            if found_doi.lower() != doi.lower():
                # The lookup came back carrying a different
                # identifier than the one that was pinned.
                # That record proves nothing about this DOI.
                verdict = self.INSUFFICIENT
                note = (
                    "Crossref answered with a record for DOI '"
                    + found_doi
                    + "', which is not the pinned DOI; the lookup could not be bound to the pin, so nothing was compared."
                )
            elif (
                found_title == ""
                or found_publisher == ""
                or found_type == ""
                or found_year == 0
            ):
                missing = []
                if found_title == "":
                    missing.append("title")
                if found_publisher == "":
                    missing.append("publisher")
                if found_year == 0:
                    missing.append("year")
                if found_type == "":
                    missing.append("type")
                verdict = self.INSUFFICIENT
                note = (
                    "The Crossref record for this DOI is incomplete (missing: "
                    + ", ".join(missing)
                    + "), so the pinned fields cannot all be compared."
                )
            else:
                diffs = []
                if _norm_text(found_title) != _norm_text(expected_title):
                    diffs.append("title")
                pin_pub = _norm_text(expected_publisher)
                rec_pub = _norm_text(found_publisher)
                pub_match = (
                    pin_pub != ""
                    and rec_pub != ""
                    and (pin_pub in rec_pub or rec_pub in pin_pub)
                )
                if not pub_match:
                    diffs.append("publisher")
                if found_year != int(expected_year):
                    diffs.append("year")
                if found_type.strip().lower() != expected_type.strip().lower():
                    diffs.append("type")
                record_desc = (
                    "Crossref record: '"
                    + found_title
                    + "', "
                    + found_publisher
                    + ", "
                    + str(found_year)
                    + ", "
                    + found_type
                    + "."
                )
                if len(diffs) > 0:
                    verdict = self.MISMATCH
                    note = (
                        record_desc
                        + " Differing pinned fields: "
                        + ", ".join(diffs)
                        + "."
                    )
                else:
                    verdict = self.VERIFIED
                    note = record_desc + " Every pinned field matches."
        else:
            # No readable record. Absence has to be confirmed,
            # never assumed from a failed fetch: the DOI
            # handle registry and Crossref's index are asked
            # separately, and both are agreed under strict_eq.
            handle_url = "https://doi.org/api/handles/" + enc_doi

            def fetch_handle() -> str:
                try:
                    page = gl.nondet.web.render(handle_url, mode="text")
                except Exception:
                    return "THREW"
                parts = page.split('"responseCode":')
                if len(parts) < 2:
                    return "OTHER"
                num = ""
                for ch in parts[1].strip()[:4]:
                    if ch.isdigit():
                        num += ch
                    else:
                        break
                if num == "1" or num == "200":
                    return "EXISTS"
                if num == "100":
                    return "ABSENT"
                return "OTHER"

            handle = gl.eq_principle.strict_eq(fetch_handle)

            list_url = (
                "https://api.crossref.org/works?query.bibliographic="
                + _encode_query(doi)
                + "&rows=1"
            )

            def fetch_list() -> str:
                # Crossref's index answers with HTTP 200 even
                # for DOIs it does not hold, so its answer is
                # positive evidence, one way or the other.
                try:
                    page = gl.nondet.web.render(list_url, mode="text")
                except Exception:
                    return "THREW"
                try:
                    data = json.loads(page)
                except Exception:
                    return "THREW"
                if not isinstance(data, dict):
                    return "THREW"
                msg = data.get("message")
                if not isinstance(msg, dict):
                    return "THREW"
                items = msg.get("items")
                if isinstance(items, list) and len(items) > 0:
                    first = items[0]
                    if isinstance(first, dict):
                        if str(first.get("DOI", "")).lower() == doi.lower():
                            return "LIST_HAS"
                return "LIST_EMPTY"

            listing = gl.eq_principle.strict_eq(fetch_list)

            if record_raw == "BADJSON":
                verdict = self.INSUFFICIENT
                note = "Crossref returned a response for this DOI that could not be read as a complete record (truncated or malformed); absence was not assumed."
            elif handle == "EXISTS" and listing == "LIST_EMPTY":
                verdict = self.INSUFFICIENT
                note = "This DOI is registered - the DOI handle resolves - but Crossref holds no record for it; it belongs to a different registration agency, so there is nothing to compare the pin against."
            elif listing == "LIST_EMPTY" and (
                handle == "ABSENT" or handle == "THREW"
            ):
                # Confirmed absence, twice over: Crossref's
                # index (which did answer) lists no record for
                # the DOI, and the handle registry either said
                # so outright or could not resolve the handle
                # at all - its only success mode is proving
                # existence, and it did not.
                verdict = self.NOT_FOUND
                note = "Confirmed absence: Crossref's index lists no record for this DOI, and the DOI registry has no handle for it."
            elif listing == "LIST_HAS":
                verdict = self.INSUFFICIENT
                note = "Crossref's index lists a record for this DOI, but the record itself could not be fetched; this is a read failure, not an absence."
            else:
                verdict = self.INSUFFICIENT
                note = "The registry could not be reached well enough to confirm whether this DOI exists; absence was not assumed."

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
