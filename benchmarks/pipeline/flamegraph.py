#!/usr/bin/env python3
"""Turn `perf script` output into folded stacks and a flamegraph. Python standard library only.

    perf script -F comm,tid,time,event,ip,sym,dso | flamegraph.py fold --out x.folded
    flamegraph.py svg  x.folded --out x.svg [--title T]
    flamegraph.py top  x.folded [-n 15]        functions by own time

Folded format (the one of Brendan Gregg's tools): one stack per line, "outer;inner;leaf COUNT".
"""
import argparse
import html
import re
import shutil
import subprocess
import sys
import zlib
from collections import Counter

_FRAME = re.compile(r"^\s*[0-9a-f]+ (.*?)(?:\+0x[0-9a-f]+)? \((.*)\)$")


def demangle(names):
    names = sorted(names)
    if not names or not shutil.which("c++filt"):
        return {n: n for n in names}
    out = subprocess.run(["c++filt"], input="\n".join(names), capture_output=True, text=True, check=True).stdout
    return dict(zip(names, out.splitlines()))


def strip_brackets(text, open_, close):
    """Drop everything between matching brackets, nested ones included."""
    out, depth = [], 0
    for i, ch in enumerate(text):
        if ch == open_:
            depth += 1
        elif ch == close and depth and text[i - 1] != "-":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def shorten(name):
    """Readable function name: no template arguments, parameters or hashes, last two path parts only."""
    n = name.strip()
    n = n.replace("(anonymous namespace)", "anon").replace("{anonymous}", "anon")
    n = n.replace("operator()", "call").replace("operator->", "arrow").replace("operator<<", "print")
    # Rust: <Type as Trait>::method and <Type>::method become Type::method
    while n.startswith("<"):
        depth = 0
        for i, ch in enumerate(n):
            depth += (ch == "<") - (ch == ">" and n[i - 1] != "-")
            if depth == 0:
                break
        inner, rest = n[1:i], n[i + 1:]
        if not rest.startswith("::"):
            break
        depth = 0
        for j, ch in enumerate(inner):
            depth += (ch == "<") - (ch == ">" and inner[j - 1] != "-")
            if depth == 0 and inner.startswith(" as ", j):
                inner = inner[:j]
                break
        n = inner + rest
    for a, b in ("<>", "()", "[]"):
        n = strip_brackets(n, a, b)
    n = re.sub(r"(\s+(const|noexcept)|\s*&+)+\s*$", "", n)
    n = re.sub(r"^.*\s(?=[\w:~{])", "", n)              # return type
    n = re.sub(r"::h[0-9a-f]{16}$", "", n)
    parts = [p for p in n.split("::") if p and not re.fullmatch(r"\{.*\}(#\d+)?", p)]
    return "::".join(parts[-2:]) or name.strip()[:60]


def fold(lines):
    """perf script text -> Counter{(outer, ..., leaf): samples}"""
    raw, frames, in_sample = Counter(), [], False

    def flush():
        if frames:
            raw[tuple(reversed(frames))] += 1
        frames.clear()

    for line in lines:
        if not line.strip():
            flush()
            in_sample = False
        elif not in_sample:
            in_sample = True            # header line of a sample
        else:
            m = _FRAME.match(line.rstrip())
            if m:
                name, dso = m.group(1), m.group(2)
                frames.append(name if name != "[unknown]" else "[" + dso.rsplit("/", 1)[-1].strip("[]") + "]")
    flush()
    names = demangle({f for s in raw for f in s})
    short = {f: shorten(names[f]).replace(";", ":") for f in names}
    out = Counter()
    for stack, n in raw.items():
        clean = []
        for f in stack:
            if not clean or clean[-1] != short[f]:      # one frame for recursion and thin wrappers
                clean.append(short[f])
        out[tuple(clean)] += n
    return out


def write_folded(stacks, path):
    with open(path, "w", encoding="utf-8") as f:
        for stack, n in sorted(stacks.items()):
            f.write(";".join(stack) + f" {n}\n")


def read_folded(path):
    out = Counter()
    with open(path, encoding="utf-8") as f:
        for line in f:
            stack, _, n = line.rstrip("\n").rpartition(" ")
            if stack:
                out[tuple(stack.split(";"))] += int(n)
    return out


def tree(stacks):
    root = {"n": "all", "v": 0, "c": {}}
    for stack, n in stacks.items():
        node = root
        node["v"] += n
        for f in stack:
            node = node["c"].setdefault(f, {"n": f, "v": 0, "c": {}})
            node["v"] += n
    return root


def as_json(node, min_count=0):
    """Nested form for the dashboard, frames below min_count samples left out."""
    kids = [as_json(c, min_count) for c in sorted(node["c"].values(), key=lambda c: c["n"]) if c["v"] >= min_count]
    return {"n": node["n"], "v": node["v"], **({"c": kids} if kids else {})}


def self_time(stacks):
    own = Counter()
    for stack, n in stacks.items():
        own[stack[-1]] += n
    return own


def to_svg(stacks, title, width=1200, row=18, min_px=0.6):
    root, boxes = tree(stacks), []

    def place(node, x, depth):
        w = width * node["v"] / root["v"]
        if w < min_px:
            return
        boxes.append((node, x, depth, w))
        for c in sorted(node["c"].values(), key=lambda c: c["n"]):
            place(c, x, depth + 1)
            x += width * c["v"] / root["v"]

    place(root, 0.0, 0)
    height = (max(b[2] for b in boxes) + 1) * row + 40
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="Verdana,sans-serif" '
           f'font-size="11"><rect width="100%" height="100%" fill="#fff"/><text x="8" y="22" font-size="15">'
           f'{html.escape(title)} ({root["v"]:,} samples)</text>']
    for node, x, depth, w in boxes:
        y = height - (depth + 1) * row
        hue = 18 + zlib.crc32(node["n"].encode()) % 34
        text = node["n"] if len(node["n"]) * 6.6 < w - 6 else node["n"][: max(0, int((w - 12) / 6.6))]
        tip = f'{node["n"]}: {node["v"]:,} samples, {node["v"] / root["v"] * 100:.1f} %'
        out.append(f'<g><title>{html.escape(tip)}</title><rect x="{x:.1f}" y="{y}" width="{max(w - 0.5, 0.3):.1f}" '
                   f'height="{row - 1}" fill="hsl({hue},85%,68%)"/>'
                   + (f'<text x="{x + 3:.1f}" y="{y + 12.5}">{html.escape(text)}</text>' if len(text) > 2 else "") + "</g>")
    return "\n".join(out) + "\n</svg>\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["fold", "svg", "top"])
    ap.add_argument("folded", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--title", default="Flamegraph")
    ap.add_argument("-n", type=int, default=15)
    a = ap.parse_args(argv)
    if a.cmd == "fold":
        stacks = fold(sys.stdin)
        if not stacks:
            print("no samples in the perf output", file=sys.stderr)
            return 2
        write_folded(stacks, a.out)
        print(f"{sum(stacks.values()):,} samples, {len(stacks)} different stacks -> {a.out}")
        return 0
    stacks = read_folded(a.folded)
    if a.cmd == "svg":
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(to_svg(stacks, a.title))
        return 0
    total = sum(stacks.values())
    for name, n in self_time(stacks).most_common(a.n):
        print(f"{n / total * 100:5.1f} %  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
