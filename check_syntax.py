import ast
import sys

files = [
    "screenshot_tool/region_selector.py",
    "screenshot_tool/main_window.py",
]

ok = True
for f in files:
    try:
        ast.parse(open(f, encoding="utf-8").read())
        print(f"OK: {f}")
    except Exception as e:
        print(f"FAIL: {f} -> {e}")
        ok = False

sys.exit(0 if ok else 1)
