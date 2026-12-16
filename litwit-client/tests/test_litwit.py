import litwit

def test_hash_text():
    assert litwit.hash_text("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

def test_verify_rejects_bad_hash():
    try:
        litwit.verify("xyz")
        assert False
    except litwit.LitWitError:
        pass

def test_verify_live_seed():
    r = litwit.verify(
        "1f139f88aa65db08ea24cd67673ee611c3d8b7b9ea6e5e9c8ae73e8313983dca")
    assert r["matches"][0]["entry_id"] == "lw-000030"
