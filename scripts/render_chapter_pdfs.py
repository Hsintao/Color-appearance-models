#!/usr/bin/env python3
"""Render all MkDocs chapters to PDF with Playwright CLI."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

CHAPTERS = [
    "0-前言",
    "1-人眼彩色视觉",
    "2-心理物理学",
    "3-色度学",
    "4-色貌定义",
    "5-色序系统",
    "6-色貌现象",
    "7-观察条件",
    "8-色适应",
    "9-色适应模型",
    "10-色貌模型",
    "11-The Nayatani model",
    "12-The Hunt model",
    "13-The RLAB model",
    "14-Other models",
    "15-CIECAM97s",
    "16-CIECAM02",
    "17-CAMs的测量",
    "18-传统色度学应用",
    "19-设备无关彩色成像",
    "20-图像色貌模型和未来",
    "21-HDR 色彩空间",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, default=Path("site"))
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tmp/pdfs/rendered-chapters"),
    )
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--playwright-cli", type=Path)
    return parser.parse_args()


def resolve_cli(explicit: Path | None) -> Path:
    if explicit:
        if explicit.is_file():
            return explicit.resolve()
        raise FileNotFoundError(f"Playwright CLI wrapper not found: {explicit}")
    global_cli = shutil.which("playwright-cli")
    if global_cli:
        return Path(global_cli)
    bundled = (
        Path.home()
        / ".codex"
        / "skills"
        / "playwright"
        / "scripts"
        / "playwright_cli.sh"
    )
    if bundled.is_file():
        return bundled
    raise FileNotFoundError(
        "No Playwright CLI found. Pass --playwright-cli or install @playwright/cli."
    )


def wait_for_server(port: int, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(f"Local HTTP server did not start on port {port}")


def render_with_python_playwright(base_url: str, output_dir: Path) -> None:
    from playwright.sync_api import sync_playwright

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            for chapter in CHAPTERS:
                url = f"{base_url}/{quote(chapter)}/"
                last_err: Exception | None = None
                for attempt in range(3):
                    try:
                        response = page.goto(url, wait_until="networkidle", timeout=60000)
                        page.evaluate(
                            """async () => {
                                if (window.MathJax?.startup?.promise) {
                                    await window.MathJax.startup.promise;
                                }
                                await document.fonts.ready;
                            }"""
                        )
                        page.wait_for_function(
                            """() => Array.from(document.images).every(
                                (image) => image.complete && image.naturalWidth > 0,
                            )""",
                            timeout=20000,
                        )
                        last_err = None
                        break
                    except Exception as exc:
                        last_err = exc
                        if attempt < 2:
                            page.goto("about:blank")
                if last_err is not None:
                    raise last_err
                checks = page.evaluate(
                    """() => ({
                        title: document.title,
                        images: document.images.length,
                        brokenImages: Array.from(document.images).filter(
                            (image) => !image.complete || image.naturalWidth === 0,
                        ).length,
                        mathSources: document.querySelectorAll(".arithmatex").length,
                        mathRendered: document.querySelectorAll("mjx-container").length,
                    })"""
                )
                if (
                    response is None
                    or not response.ok
                    or checks["brokenImages"]
                    or (checks["mathSources"] and not checks["mathRendered"])
                ):
                    raise RuntimeError(
                        f"{chapter}: {json.dumps({'status': response.status if response else None, **checks}, ensure_ascii=False)}"
                    )
                pdf_path = output_dir / f"{chapter}.pdf"
                page.pdf(
                    path=str(pdf_path),
                    format="Letter",
                    print_background=True,
                    display_header_footer=False,
                )
                record = {"chapter": chapter, "status": response.status, **checks}
                results.append(record)
                print(
                    f"[rendered] {chapter}.pdf (images={checks['images']}, math={checks['mathRendered']})",
                    flush=True,
                )
        finally:
            browser.close()


def main() -> int:
    args = parse_args()
    site_dir = args.site_dir.resolve()
    output_dir = args.output_dir.resolve()
    if not (site_dir / "index.html").is_file():
        raise FileNotFoundError(
            f"Built site not found at {site_dir}; run scripts/build_site.sh first."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    cli: Path | None = None
    use_python_playwright = False
    try:
        cli = resolve_cli(args.playwright_cli)
    except FileNotFoundError:
        use_python_playwright = True
    js = (Path(__file__).parent / "render_chapter_pdfs.js").resolve()
    base_url = f"http://127.0.0.1:{args.port}"
    env = os.environ.copy()
    env["CAM_PDF_BASE_URL"] = base_url
    env["CAM_PDF_CHAPTERS_DIR"] = str(output_dir)
    log_path = output_dir.parent / "chapter-render-server.log"

    with log_path.open("w", encoding="utf-8") as log:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "http.server",
                str(args.port),
                "--bind",
                "127.0.0.1",
                "--directory",
                str(site_dir),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            wait_for_server(args.port)
            if use_python_playwright:
                render_with_python_playwright(base_url, output_dir)
            else:
                subprocess.run(
                    [
                        str(cli),
                        "--session=cam-book-pdf",
                        "open",
                        f"{base_url}/0-%E5%89%8D%E8%A8%80/",
                    ],
                    check=True,
                    env=env,
                )
                subprocess.run(
                    [
                        str(cli),
                        "--session=cam-book-pdf",
                        "run-code",
                        f"--filename={js}",
                    ],
                    check=True,
                    env=env,
                )
        finally:
            if cli is not None:
                subprocess.run(
                    [str(cli), "--session=cam-book-pdf", "close"],
                    check=False,
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
