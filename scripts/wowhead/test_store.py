from pathlib import Path
import tempfile
from scrapwowhead import load_store, save_store, apply_build

s = {}
assert apply_build(s, "mage/fire", "https://x/a") is True and s == {"mage/fire": "https://x/a"}
assert apply_build(s, "mage/fire", "https://x/a") is False
assert apply_build(s, "mage/fire", None) is False and s["mage/fire"] == "https://x/a"
assert apply_build(s, "mage/fire", "") is False
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "b.json"
    assert load_store(p) == {}
    save_store(p, s)
    assert load_store(p) == s
print("OK")
