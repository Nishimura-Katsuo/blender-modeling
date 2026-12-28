"""Print one complete, bounded portion of this skill. Run with regular Python."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

GUIDE = Path(__file__).resolve().parents[1] / "SKILL.md"
END = re.compile(rb"\*\*End of Blender modeling guide / ([0-9a-f]{16})\*\*")


def page_ranges(lines, limit):
    """Prefer breaks between paragraphs, keeping tables and fenced examples together."""
    breaks = set()
    fence = None
    for n, line in enumerate(lines, 1):
        mark = line.lstrip()[:3]
        if mark in (b"```", b"~~~"):
            if fence is None:
                fence = mark
            elif line.strip() == fence:
                fence = None
        # Keep a heading together with its first paragraph.
        if not fence and not line.strip() and (n == 1 or not lines[n - 2].startswith(b"#")):
            breaks.add(n)

    start = 0
    while start < len(lines):
        size = 0
        cut = start
        for i in range(start, len(lines)):
            size += len(lines[i])
            if size > limit:
                if i == start:
                    raise ValueError(f"Line {i + 1} exceeds the page size. Read it in smaller spans.")
                stop = cut if cut > start else i
                break
            if i + 1 in breaks:
                cut = i + 1
        else:
            stop = len(lines)
        yield start, stop
        start = stop


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--after", help="Continuation from the previous page footer")
    parser.add_argument("--small", action="store_true", help="Restart with smaller pages")
    args = parser.parse_args()
    data = GUIDE.read_bytes()
    lines = data.splitlines(keepends=True)
    last = data.rstrip().splitlines()[-1:]
    closing = END.fullmatch(last[0]) if last else None
    if not closing or data.count(closing[1]) != 1:
        parser.error("The guide needs a unique closing code on its final line. Check the installed file.")

    limit = 4096 if args.small else 11264
    try:
        pages = list(page_ranges(lines, limit))
    except ValueError as exc:
        parser.error(str(exc))
    revision = sha256(data).hexdigest()[:16]

    def cursor(stop):
        # Bind the continuation to the exact guide and paging mode. No shared state.
        return sha256(f"{revision}/{limit}/{stop}".encode()).hexdigest()[:16]

    index = 0
    if args.after is not None:
        for index, (_, stop) in enumerate(pages[:-1], 1):
            if args.after == cursor(stop):
                break
        else:
            parser.error("Invalid continuation, different page size or changed guide. Restart at page 1.")

    start, stop = pages[index]
    label = f"page {index + 1}/{len(pages)} | lines {start + 1}-{stop}/{len(lines)}"
    header = f"BLENDER GUIDE {revision} | {label}\n"
    if stop == len(lines):
        tail = f"END OF GUIDE {revision}"
    else:
        mode = " --small" if args.small else ""
        tail = f"NEXT python -B scripts/read_guide.py{mode} --after {cursor(stop)}"
    footer = f"\nEND {label} | {tail}\n"
    sys.stdout.buffer.write(header.encode() + b"".join(lines[start:stop]) + footer.encode())


if __name__ == "__main__":
    main()
