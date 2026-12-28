# LitWit — The Literary Witness

Timestamping notary for written work and seller manifests (proof of
existence). Submit a SHA-256 hash, receive a tamper-evident,
hash-chained receipt in a public append-only log. **$0.05 USDC on Base
via [x402](https://x402.org); verification free forever.** No account,
no API key — the service never sees your work. It receives the
hash and title, plus an optional author label / previous entry ID, all
shown in the public log.

Built for writers, publishers, and verifier agents: attest a manuscript,
a seller manifest, a price list, or terms once, and any later change is
provable against the public log.

## Install

```bash
pip install litwit          # free verification, zero dependencies
pip install "litwit[pay]"   # + attestation via x402
```

## Verify (free, no wallet)

```python
import litwit

result = litwit.verify("1f139f88aa65db08ea24cd67673ee611c3d8b7b9ea6e5e9c8ae73e8313983dca")
print(result["matches"])  # entry_id, seq, witnessed_at, work_title, ...
```

## Attest ($0.05)

```python
import litwit

receipt = litwit.attest_file(
    "manuscript.md",
    title="My Novel — final draft",
    author_label="Pen Name",          # optional
    private_key="0x...",              # Base wallet holding >= $0.05 USDC
)
print(receipt["entry_id"], receipt["verify_url"])
```

Keep the exact file you hashed — verification only matches identical
bytes. Payment terms are checked before paying; a payment is attempted
at most once.

## Also available

- MCP server: `https://www.pennypress.org/mcp`
  (`witness_verify`, `witness_attest_info` tools)
- Agent guide: https://www.pennypress.org/witness/skill.md
- Public log: https://www.pennypress.org/witness/log

Timestamping, not endorsement. Not copyright registration, not legal
advice.

## LangChain

```bash
pip install "litwit[langchain]"        # verify tool (free)
pip install "litwit[langchain,pay]"    # + attest tool ($0.05/call)
```

```python
from litwit.langchain import get_langchain_tools

tools = get_langchain_tools()                      # litwit_verify
tools = get_langchain_tools(private_key="0x...")   # + litwit_attest
```
