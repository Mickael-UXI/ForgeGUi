#!/usr/bin/env python3
"""Put the ids of uploaded images and sounds into luau/shared/Assets.luau.
  python3 scripts/set_ids.py studs=123456 Cash=234567 ...
  python3 scripts/set_ids.py --file ids.txt          one name=id per line
  python3 scripts/set_ids.py --missing               what still has no id"""
import argparse, os, re, sys
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "luau", "shared", "Assets.luau")


def blocks(text):
    """(name, start, end) of every quoted id in the tables that hold ids; the emoji table is left alone."""
    out = []
    for table in ("textures", "icons", "sounds"):
        m = re.search(r"^\tsounds = \{[^}]*\}" if table == "sounds" else rf"^local {table}\b.*?^\}}", text, re.M | re.S)
        if m:
            pattern = r'(\w+) = \{ id = "([^"]*)"' if table == "textures" else r'(\w+) = "([^"]*)"'
            out += [(k.group(1), m.start() + k.start(2), m.start() + k.end(2)) for k in re.finditer(pattern, m.group(0))]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pairs", nargs="*"); ap.add_argument("--file"); ap.add_argument("--missing", action="store_true"); ap.add_argument("--assets", default=PATH)
    a = ap.parse_args()
    text = open(a.assets, encoding="utf8").read()
    pairs = a.pairs + ([x.strip() for x in open(a.file, encoding="utf8") if x.strip()] if a.file else [])
    ids = {}
    for p in pairs:
        m = re.fullmatch(r"(\w+)\s*=\s*(?:rbxassetid://)?(\d+)", p) or sys.exit(f"not a name=id pair: {p}")
        ids[m.group(1)] = f"rbxassetid://{m.group(2)}"
    known = {k for k, _, _ in blocks(text)}
    if set(ids) - known:
        sys.exit("unknown names: " + ", ".join(sorted(set(ids) - known)))
    for name, start, end in reversed(blocks(text)):
        if name in ids:
            text = text[:start] + ids[name] + text[end:]
    if ids:
        open(a.assets, "w", encoding="utf8").write(text)
        print(len(ids), "ids written")
    empty = [k for k, start, end in blocks(text) if start == end]
    if a.missing or ids:
        print("without id:", ", ".join(empty) or "none")


main()
