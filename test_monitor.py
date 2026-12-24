import json
import subprocess
import sys
import tempfile
from pathlib import Path

# Tests the exact tutorial files without using a Surfsky account.
root = Path(__file__).resolve().parent
source = (root / "demo-store" / "index.html").read_text(encoding="utf-8")

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    demo = work / "index.html"
    demo.write_text(source, encoding="utf-8")
    state = work / "stock_state.json"
    command = [
        sys.executable, str(root / "monitor.py"), "--local",
        "--url", demo.as_uri(), "--state", str(state),
    ]

    def run():
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        print(result.stdout.strip())
        return result.stdout.strip()

    assert run() == "Baseline saved with 9 variants."
    snapshot = json.loads(state.read_text(encoding="utf-8"))
    assert len(snapshot["variants"]) == 9
    assert snapshot["variants"]["TSJ-BLK-M"]["status"] == "Out of stock"
    assert snapshot["variants"]["TSJ-OLV-M"]["price"] == "$129.00"

    changed = source.replace('["TSJ-BLK-M", 129, false]', '["TSJ-BLK-M", 129, true]')
    changed = changed.replace('["TSJ-OLV-M", 129, true]', '["TSJ-OLV-M", 119, true]')
    demo.write_text(changed, encoding="utf-8")
    result = run()
    assert "STOCK: Black / M (TSJ-BLK-M): Out of stock -> In stock" in result
    assert "PRICE: Olive / M (TSJ-OLV-M): $129.00 -> $119.00" in result
    assert run() == "No stock or price changes detected."

    # A broken page must not replace the valid baseline.
    baseline = state.read_bytes()
    demo.write_text("<h1>Service temporarily unavailable</h1>", encoding="utf-8")
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode != 0
    assert state.read_bytes() == baseline
    print("PASS: failed observation left previous snapshot unchanged.")
