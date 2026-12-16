"""LangChain tools for LitWit.

Requires the ``langchain`` extra: ``pip install "litwit[langchain]"``
(attestation also needs ``litwit[pay]``).

    >>> from litwit.langchain import get_langchain_tools
    >>> tools = get_langchain_tools()  # verify tool, free
    >>> tools = get_langchain_tools(private_key="0x...")  # + attest tool
"""

from __future__ import annotations

import json
from typing import Optional

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from . import attest, hash_text, verify


class _VerifyInput(BaseModel):
    content_hash: str = Field(
        description="SHA-256 hex digest (64 lowercase hex characters) "
                    "to check against the public LitWit log")


class _AttestInput(BaseModel):
    text: str = Field(description="Exact text to timestamp; only its "
                                  "SHA-256 hash leaves the machine")
    title: str = Field(description="Title of the work being attested")
    author_label: Optional[str] = Field(
        default=None, description="Optional pen name to record")


def get_langchain_tools(private_key: Optional[str] = None) -> list:
    """Return LitWit tools for a LangChain agent.

    Always includes the free ``litwit_verify`` tool. Pass
    ``private_key`` (Base wallet holding USDC) to also include
    ``litwit_attest`` ($0.05 per call via x402).
    """

    def _verify(content_hash: str) -> str:
        return json.dumps(verify(content_hash))

    tools = [StructuredTool.from_function(
        func=_verify, name="litwit_verify",
        description="Check whether a SHA-256 hash has been timestamped "
                    "in the public LitWit log (proof of existence). "
                    "Free, no account.",
        args_schema=_VerifyInput)]

    if private_key:
        def _attest(text: str, title: str,
                    author_label: Optional[str] = None) -> str:
            receipt = attest(hash_text(text), title, private_key,
                             author_label)
            return json.dumps(receipt)

        tools.append(StructuredTool.from_function(
            func=_attest, name="litwit_attest",
            description="Timestamp written work: submit text, receive a "
                        "tamper-evident hash-chained receipt from the "
                        "public LitWit log. Costs $0.05 USDC on Base "
                        "via x402. Only the SHA-256 hash is sent; the "
                        "service never sees the text.",
            args_schema=_AttestInput))
    return tools
