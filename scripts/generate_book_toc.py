#!/usr/bin/env python3
"""Generate site/assets/book-toc.json mapping each built page path to its H2 headings."""

from __future__ import annotations

import json
import sys
from html.parser import HTMLParser
from pathlib import Path


class H2Extractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_article = False
        self.in_h2 = False
        self.current_id = ""
        self.buf: list[str] = []
        self.items: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "article":
            self.in_article = True
        elif self.in_article and tag == "h2":
            self.in_h2 = True
            self.current_id = attr_map.get("id") or ""
            self.buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "article":
            self.in_article = False
        elif self.in_article and tag == "h2" and self.in_h2:
            title = "".join(self.buf).replace("¶", "").strip()
            if self.current_id and title:
                self.items.append({"id": self.current_id, "title": title})
            self.in_h2 = False
            self.current_id = ""

    def handle_data(self, data: str) -> None:
        if self.in_h2:
            self.buf.append(data)


def main() -> int:
    site_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "site").resolve()
    toc_map: dict[str, list[dict[str, str]]] = {}

    for html_file in sorted(site_dir.rglob("index.html")):
        rel_dir = html_file.parent.relative_to(site_dir)
        key = "" if rel_dir == Path(".") else f"{rel_dir.as_posix()}/"
        parser = H2Extractor()
        parser.feed(html_file.read_text(encoding="utf-8"))
        if parser.items:
            toc_map[key] = parser.items

    out_path = site_dir / "assets" / "book-toc.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(toc_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {out_path} ({len(toc_map)} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
