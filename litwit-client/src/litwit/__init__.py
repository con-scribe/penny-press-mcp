"""LitWit — The Literary Witness.

Timestamping notary for written work and seller manifests (proof of
existence). Submit a SHA-256 hash, receive a tamper-evident,
hash-chained receipt in a public append-only log. Verification is free
forever; attestation costs $0.05 USDC on Base via x402. No account, no
API key; the service never sees your work. It receives the hash
and title, plus an optional author label / previous entry ID, all shown
in the public log.

Quick start (free verification, no wallet needed):

    >>> import litwit
    >>> litwit.verify("1f139f88aa65db08ea24cd67673ee611c3d8b7b9ea6e5e9c8ae73e8313983dca")

Attestation (requires the ``pay`` extra and a Base wallet holding USDC):

    >>> receipt = litwit.attest_file("manuscript.md", title="My Novel",
    ...                              private_key="0x...")
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional, Union

__version__ = "0.2.1"
__all__ = [
    "attest",
    "attest_file",
    "attest_text",
    "hash_bytes",
    "hash_file",
    "hash_text",
    "log",
    "verify",
    "LitWitError",
    "PaymentTermsError",
    "BASE_URL",
    "ATTEST_PRICE_USD",
]

BASE_URL = "https://www.pennypress.org"
ATTEST_PRICE_USD = 0.05
_USDC_BASE = "0x833589fCD6eDb6e08f4c7C32D4f71b54bdA02913"
_NETWORK = "eip155:8453"
_AMOUNT = "50000"  # $0.05 in USDC base units (6 decimals)
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


class LitWitError(Exception):
    """Base error for LitWit client failures."""


class PaymentTermsError(LitWitError):
    """The 402 payment terms did not match the expected LitWit terms.

    Raised before any payment is made; no funds move.
    """


def _request(method: str, path: str, body: Optional[dict] = None,
             headers: Optional[dict] = None) -> tuple[int, dict, bytes]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE_URL + path, data=data, method=method,
        headers={"Accept": "application/json",
                 "User-Agent": f"litwit-python/{__version__}",
                 **(headers or {})})
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def hash_bytes(data: bytes) -> str:
    """SHA-256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def hash_text(text: str) -> str:
    """SHA-256 hex digest of text encoded as UTF-8, exactly as given."""
    return hash_bytes(text.encode("utf-8"))


def hash_file(path: Union[str, Path]) -> str:
    """SHA-256 hex digest of a file's exact bytes."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(content_hash: str) -> dict[str, Any]:
    """Check whether a SHA-256 hash has been witnessed. Free, no wallet.

    Returns the service response: ``{"matches": [...], ...}`` where each
    match carries entry_id, seq, witnessed_at, work_title, author_label.
    """
    content_hash = content_hash.lower()
    if not _HASH_RE.match(content_hash):
        raise LitWitError("content_hash must be 64 lowercase hex characters")
    status, _, body = _request("GET", f"/witness/verify?hash={content_hash}")
    if status != 200:
        raise LitWitError(f"verify failed: HTTP {status}: {body[:200]!r}")
    return json.loads(body)


def log() -> dict[str, Any]:
    """Fetch the full public attestation log. Free, no wallet."""
    status, _, body = _request("GET", "/witness/log")
    if status != 200:
        raise LitWitError(f"log failed: HTTP {status}: {body[:200]!r}")
    return json.loads(body)


def attest(content_hash: str, title: str, private_key: str,
           author_label: Optional[str] = None,
           prev_entry_id: Optional[str] = None) -> dict[str, Any]:
    """Attest a SHA-256 hash for $0.05 USDC on Base via x402.

    Requires the ``pay`` extra: ``pip install "litwit[pay]"``.
    ``private_key`` is the hex private key of a Base wallet holding at
    least $0.05 USDC. Payment terms are verified against the expected
    LitWit terms before paying; on mismatch nothing is paid. A payment
    is attempted at most once.

    Returns the receipt dict (entry_id, seq, entry_hash, witnessed_at,
    verify_url, ...). Keep the exact bytes you hashed — verification
    only matches identical content.
    """
    content_hash = content_hash.lower()
    if not _HASH_RE.match(content_hash):
        raise LitWitError("content_hash must be 64 lowercase hex characters")
    body: dict[str, Any] = {"work_title": title, "content_hash": content_hash}
    if author_label:
        body["author_label"] = author_label
    if prev_entry_id:
        body["prev_entry_id"] = prev_entry_id

    status, headers, _ = _request("POST", "/witness/attest", body)
    if status != 402:
        raise LitWitError(f"expected HTTP 402, got {status}")
    hdr = next((v for k, v in headers.items()
                if k.lower() == "payment-required"), None)
    if not hdr:
        raise PaymentTermsError("402 without a payment-required header")
    terms = json.loads(base64.b64decode(hdr))
    accepts = (terms.get("accepts") or [{}])[0]
    checks = {
        "scheme": accepts.get("scheme") == "exact",
        "network": accepts.get("network") == _NETWORK,
        "amount": str(accepts.get("amount")) == _AMOUNT,
        "asset": (accepts.get("asset") or "").lower() == _USDC_BASE.lower(),
    }
    if not all(checks.values()):
        raise PaymentTermsError(
            f"402 terms do not match expected LitWit terms: {checks}")

    try:
        from eth_account import Account as EthAccount
        from x402.client import x402ClientSync
        from x402.mechanisms.evm.exact.client import ExactEvmScheme
        from x402.schemas.payments import PaymentRequired
    except ImportError as e:
        raise LitWitError(
            'attestation requires the pay extra: pip install "litwit[pay]"'
        ) from e

    required = PaymentRequired.model_validate(terms)
    client = x402ClientSync()
    client.register(_NETWORK, ExactEvmScheme(EthAccount.from_key(private_key)))
    payload = client.create_payment_payload(
        required,
        resource=required.resource,
        extensions=dict(required.extensions) if required.extensions else None,
    )
    try:
        payload_dict = payload.to_dict()
    except AttributeError:
        payload_dict = payload.model_dump(by_alias=True, mode="json")
    pay_header = base64.b64encode(json.dumps(payload_dict).encode()).decode()

    status, _, resp = _request("POST", "/witness/attest", body,
                               {"Payment-Signature": pay_header})
    if status != 200:
        raise LitWitError(
            f"attestation failed: HTTP {status}: {resp[:300]!r} "
            "(payment not retried)")
    return json.loads(resp)


def attest_text(text: str, title: str, private_key: str,
                author_label: Optional[str] = None) -> dict[str, Any]:
    """Hash text (UTF-8, exactly as given) and attest it. See attest()."""
    return attest(hash_text(text), title, private_key, author_label)


def attest_file(path: Union[str, Path], title: str, private_key: str,
                author_label: Optional[str] = None) -> dict[str, Any]:
    """Hash a file's exact bytes and attest it. See attest()."""
    return attest(hash_file(path), title, private_key, author_label)
