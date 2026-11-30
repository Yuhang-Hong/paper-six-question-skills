#!/usr/bin/env python3
"""Cross-platform helper utility for the paper-six-questions skill (macOS / Linux / Windows).

Subcommands:
  locate   Find a local PDF under one or more paper root directories by arXiv ID,
           title keywords, OS index (Spotlight / Everything), or page-1 text scan.
  inspect  Print page pixel dimensions and bounding boxes for Figure/Table/heading cues.
  crop     Crop figures from a PDF into PNGs using Poppler (pdftoppm) or PyMuPDF (fitz).
  pack     Convert a Markdown note (with local asset paths) + PNG assets into a
           wolai-ready .zip archive using relative ./assets/ paths.

Dependencies:
  - Python 3.9+ stdlib only.
  - PDF backend: Poppler (`pdftoppm` + `pdftotext`, preferred) OR `pymupdf` (`fitz`) fallback.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import zipfile


SKIP_DIR_NAMES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".Trash",
    "Library",
    "AppData",
    "$RECYCLE.BIN",
    "System Volume Information",
}

DEFAULT_CANDIDATE_ROOTS = [
    "~/Papers",
    "~/Zotero",
    "~/Downloads",
    "~/Documents",
    "~/Desktop",
]


def find_binary(name: str, extra_candidates: list[str] | None = None) -> str | None:
    """Locate an executable on PATH or common platform install directories."""
    found = shutil.which(name)
    if found:
        return found
    for candidate in extra_candidates or []:
        p = pathlib.Path(os.path.expandvars(candidate)).expanduser()
        if p.is_file():
            return str(p)
    return None


def get_pdftoppm() -> str | None:
    return find_binary(
        "pdftoppm",
        [
            "/opt/homebrew/bin/pdftoppm",
            "/usr/local/bin/pdftoppm",
            r"%LOCALAPPDATA%\Microsoft\WinGet\Links\pdftoppm.exe",
            r"C:\Program Files\poppler\Library\bin\pdftoppm.exe",
        ],
    )


def get_pdftotext() -> str | None:
    return find_binary(
        "pdftotext",
        [
            "/opt/homebrew/bin/pdftotext",
            "/usr/local/bin/pdftotext",
            r"%LOCALAPPDATA%\Microsoft\WinGet\Links\pdftotext.exe",
            r"C:\Program Files\poppler\Library\bin\pdftotext.exe",
        ],
    )


def try_import_fitz():
    """Safely import PyMuPDF (fitz) if available and binary-compatible."""
    try:
        import fitz  # type: ignore

        return fitz
    except Exception:
        return None


def backend_install_hint() -> str:
    sys_name = platform.system()
    if sys_name == "Darwin":
        return "Install Poppler (`brew install poppler`) or PyMuPDF (`pip install pymupdf`)."
    if sys_name == "Windows":
        return (
            "Install Poppler (`winget install oschwartz10612.Poppler` or `scoop install poppler`) "
            "or PyMuPDF (`pip install pymupdf`)."
        )
    return "Install Poppler (`sudo apt install poppler-utils`) or PyMuPDF (`pip install pymupdf`)."


def resolve_roots(cli_roots: list[str] | None) -> list[pathlib.Path]:
    """Resolve search root directories from CLI --root, PAPER_ROOTS env, or OS defaults."""
    raw_entries: list[str] = []
    if cli_roots:
        for item in cli_roots:
            for part in item.split(os.pathsep):
                part = part.strip()
                if part:
                    raw_entries.append(part)
    elif os.environ.get("PAPER_ROOTS"):
        for part in os.environ["PAPER_ROOTS"].split(os.pathsep):
            part = part.strip()
            if part:
                raw_entries.append(part)
    else:
        raw_entries.extend(DEFAULT_CANDIDATE_ROOTS)

    seen: set[pathlib.Path] = set()
    roots: list[pathlib.Path] = []
    for entry in raw_entries:
        p = pathlib.Path(os.path.expandvars(entry)).expanduser()
        if p.is_dir():
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            if rp not in seen:
                seen.add(rp)
                roots.append(rp)
    return roots


def iter_pdfs(roots: list[pathlib.Path]) -> list[pathlib.Path]:
    """Safely collect PDFs under roots, skipping noisy/system directories."""
    pdfs: list[pathlib.Path] = []
    seen: set[pathlib.Path] = set()
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root, onerror=lambda _e: None):
            dirnames[:] = [
                d for d in dirnames if d not in SKIP_DIR_NAMES and not d.startswith(".")
            ]
            for fn in filenames:
                if fn.lower().endswith(".pdf") and not fn.startswith("."):
                    p = pathlib.Path(dirpath) / fn
                    try:
                        rp = p.resolve()
                    except OSError:
                        rp = p
                    if rp not in seen:
                        seen.add(rp)
                        pdfs.append(rp)
    return pdfs


def extract_first_page_text(pdf: pathlib.Path, pdftotext_bin: str | None) -> str:
    """Extract page-1 text of a PDF using pdftotext or PyMuPDF fallback."""
    if pdftotext_bin:
        try:
            return subprocess.check_output(
                [pdftotext_bin, "-f", "1", "-l", "1", str(pdf), "-"],
                text=True,
                errors="ignore",
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except Exception:
            pass
    fitz = try_import_fitz()
    if fitz is not None:
        try:
            with fitz.open(str(pdf)) as doc:
                if len(doc) > 0:
                    return doc[0].get_text("text")
        except Exception:
            pass
    return ""


def tokenize_query(query: str) -> list[str]:
    return [t.lower() for t in re.split(r"[\s:_\-,/()\[\]]+", query) if len(t) >= 3]


def safe_mtime(p: pathlib.Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def cmd_locate(args: argparse.Namespace) -> int:
    roots = resolve_roots(args.root)
    if not roots:
        print("ERROR: No existing paper root directories found.", file=sys.stderr)
        return 1

    all_pdfs = iter_pdfs(roots)
    candidates: list[pathlib.Path] = []

    base_id = ""
    if args.arxiv:
        base_id = re.sub(r"v\d+$", "", args.arxiv.strip(), flags=re.IGNORECASE).lower()

    tokens = tokenize_query(args.query) if args.query else []

    # Tier 1: Exact arXiv ID match in filename (cross-platform)
    if base_id:
        for p in all_pdfs:
            if base_id in p.name.lower():
                candidates.append(p)

    # Tier 2: Title keyword match in filename (cross-platform)
    if not candidates and tokens:
        scored: list[tuple[int, float, int, pathlib.Path]] = []
        for p in all_pdfs:
            lname = p.name.lower()
            hits = sum(1 for t in tokens if t in lname)
            if hits > 0:
                scored.append((hits, safe_mtime(p), -len(p.name), p))
        scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        candidates.extend(p for _, _, _, p in scored[:5])

    # Tier 3: OS-native fast index search (macOS Spotlight / Windows Everything CLI)
    query_str = base_id or (args.query.strip() if args.query else "")
    if not candidates and query_str:
        sys_name = platform.system()
        if sys_name == "Darwin":
            mdfind = find_binary("mdfind", ["/usr/bin/mdfind"])
            if mdfind:
                for root in roots:
                    try:
                        out = subprocess.check_output(
                            [mdfind, "-onlyin", str(root), query_str],
                            text=True,
                            stderr=subprocess.DEVNULL,
                            timeout=10,
                        )
                        for line in out.splitlines():
                            p = pathlib.Path(line.strip())
                            if p.suffix.lower() == ".pdf" and p.is_file():
                                candidates.append(p)
                    except Exception:
                        pass
        elif sys_name == "Windows":
            es_bin = find_binary("es", ["es.exe"])
            if es_bin:
                for root in roots:
                    try:
                        out = subprocess.check_output(
                            [es_bin, "-path", str(root), "ext:pdf", query_str],
                            text=True,
                            stderr=subprocess.DEVNULL,
                            timeout=10,
                        )
                        for line in out.splitlines():
                            p = pathlib.Path(line.strip())
                            if p.suffix.lower() == ".pdf" and p.is_file():
                                candidates.append(p)
                    except Exception:
                        pass

    # Tier 4: Cross-platform page-1 content scan (handles renamed PDFs without OS index)
    if not candidates and (base_id or tokens) and args.max_scan > 0:
        pdftotext_bin = get_pdftotext()
        if pdftotext_bin or try_import_fitz() is not None:
            recent_pdfs = sorted(all_pdfs, key=safe_mtime, reverse=True)[: args.max_scan]
            content_hits: list[tuple[int, float, pathlib.Path]] = []
            min_token_hits = max(1, min(3, len(tokens)))
            for p in recent_pdfs:
                text = extract_first_page_text(p, pdftotext_bin).lower()
                if not text:
                    continue
                if base_id and base_id in text:
                    content_hits.append((1000, safe_mtime(p), p))
                    continue
                if tokens:
                    hits = sum(1 for t in tokens if t in text)
                    if hits >= min_token_hits and (hits / len(tokens)) >= 0.6:
                        content_hits.append((hits, safe_mtime(p), p))
            content_hits.sort(key=lambda x: (x[0], x[1]), reverse=True)
            candidates.extend(p for _, _, p in content_hits[:5])

    # Deduplicate preserving priority order
    seen: set[pathlib.Path] = set()
    unique: list[pathlib.Path] = []
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            rp = p
        if rp not in seen:
            seen.add(rp)
            unique.append(rp)

    if not unique:
        print("NOT_FOUND")
        return 2

    for p in unique:
        print(p)
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    pdf = pathlib.Path(args.pdf).expanduser()
    dpi = args.dpi
    pages = [int(p.strip()) for p in args.pages.split(",") if p.strip()]
    keywords = (
        [k.lower() for k in args.keywords.split(",")]
        if args.keywords
        else ["figure", "fig.", "table", "abstract", "1.", "2.", "3.", "4.", "5.", "conclusion"]
    )

    pdftotext_bin = get_pdftotext()
    if pdftotext_bin:
        for page in pages:
            xml = subprocess.check_output(
                [pdftotext_bin, "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
                text=True,
                errors="ignore",
            )
            m = re.search(r'<page width="([^"]+)" height="([^"]+)">', xml)
            if not m:
                continue
            pw_pt, ph_pt = float(m.group(1)), float(m.group(2))
            iw = round(pw_pt * dpi / 72.0)
            ih = round(ph_pt * dpi / 72.0)
            sx, sy = iw / pw_pt, ih / ph_pt
            print(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
            for line in xml.splitlines():
                wm = re.search(
                    r'xMin="([^"]+)" yMin="([^"]+)" xMax="([^"]+)" yMax="([^"]+)">([^<]+)<',
                    line,
                )
                if not wm:
                    continue
                txt = wm.group(5)
                ltxt = txt.lower()
                if any(ltxt == k or ltxt.startswith(k) for k in keywords):
                    x1 = round(float(wm.group(1)) * sx)
                    y1 = round(float(wm.group(2)) * sy)
                    x2 = round(float(wm.group(3)) * sx)
                    y2 = round(float(wm.group(4)) * sy)
                    print(f"  {txt:18s} px=({x1},{y1},{x2},{y2})")
        return 0

    fitz = try_import_fitz()
    if fitz is not None:
        scale = dpi / 72.0
        with fitz.open(str(pdf)) as doc:
            for page in pages:
                if page < 1 or page > len(doc):
                    continue
                pg = doc[page - 1]
                rect = pg.rect
                iw = round(rect.width * scale)
                ih = round(rect.height * scale)
                print(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
                for x0, y0, x1, y1, word, *_ in pg.get_text("words"):
                    ltxt = word.lower()
                    if any(ltxt == k or ltxt.startswith(k) for k in keywords):
                        print(
                            f"  {word:18s} px=({round(x0 * scale)},{round(y0 * scale)},"
                            f"{round(x1 * scale)},{round(y1 * scale)})"
                        )
        return 0

    print(f"ERROR: No PDF inspection backend found. {backend_install_hint()}", file=sys.stderr)
    return 1


def cmd_crop(args: argparse.Namespace) -> int:
    pdf = pathlib.Path(args.pdf).expanduser()
    out_dir = pathlib.Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    spec = json.loads(pathlib.Path(args.spec).read_text(encoding="utf-8"))
    pdftoppm_bin = get_pdftoppm()

    if pdftoppm_bin:
        for item in spec:
            name = item["name"]
            page = str(item["page"])
            x = str(item["x"])
            y = str(item["y"])
            w = str(item["w"])
            h = str(item["h"])
            prefix = out_dir / name
            subprocess.check_call(
                [
                    pdftoppm_bin,
                    "-png",
                    "-r",
                    str(args.dpi),
                    "-f",
                    page,
                    "-l",
                    page,
                    "-x",
                    x,
                    "-y",
                    y,
                    "-W",
                    w,
                    "-H",
                    h,
                    "-singlefile",
                    str(pdf),
                    str(prefix),
                ]
            )
            out_file = out_dir / f"{name}.png"
            print(f"CROPPED: {out_file} ({out_file.stat().st_size} bytes)")
        return 0

    fitz = try_import_fitz()
    if fitz is not None:
        scale = args.dpi / 72.0
        mat = fitz.Matrix(scale, scale)
        with fitz.open(str(pdf)) as doc:
            for item in spec:
                name = item["name"]
                pg = doc[int(item["page"]) - 1]
                x0 = float(item["x"]) / scale
                y0 = float(item["y"]) / scale
                x1 = x0 + float(item["w"]) / scale
                y1 = y0 + float(item["h"]) / scale
                clip = fitz.Rect(x0, y0, x1, y1) & pg.rect
                pix = pg.get_pixmap(matrix=mat, clip=clip, alpha=False)
                out_file = out_dir / f"{name}.png"
                pix.save(str(out_file))
                print(f"CROPPED: {out_file} ({out_file.stat().st_size} bytes)")
        return 0

    print(f"ERROR: No PDF cropping backend found. {backend_install_hint()}", file=sys.stderr)
    return 1


def cmd_pack(args: argparse.Namespace) -> int:
    md_path = pathlib.Path(args.md).expanduser()
    assets_dir = pathlib.Path(args.assets_dir).expanduser() if args.assets_dir else None
    out_zip = pathlib.Path(args.out_zip).expanduser()
    out_zip.parent.mkdir(parents=True, exist_ok=True)

    md_wolai = md_path.read_text(encoding="utf-8")

    # Rewrite absolute/local asset paths (POSIX, Windows backslash, or file:// URI) to ./assets/
    if assets_dir and assets_dir.exists():
        resolved = assets_dir.resolve()
        prefixes = {
            resolved.as_posix().rstrip("/") + "/",
            str(resolved).rstrip("\\/") + "/",
            str(resolved).rstrip("\\/") + "\\",
            str(assets_dir).rstrip("\\/") + "/",
            str(assets_dir).rstrip("\\/") + "\\",
            resolved.as_uri().rstrip("/") + "/",
        }
        for prefix in sorted(prefixes, key=len, reverse=True):
            md_wolai = md_wolai.replace(prefix, "./assets/")
        md_wolai = re.sub(r"\./assets\\([^\s\)]+)", r"./assets/\1", md_wolai)

    # Convert GitHub-style alerts to clean standard blockquotes for wolai
    alert_map = {
        "> [!WARNING]\n": "> **⚠️ 注意**\n",
        "> [!IMPORTANT]\n": "> **📌 重点**\n",
        "> [!NOTE]\n": "> **📝 备注**\n",
        "> [!TIP]\n": "> **💡 提示**\n",
        "> [!CAUTION]\n": "> **🚨 警示**\n",
    }
    for src, dst in alert_map.items():
        md_wolai = md_wolai.replace(src, dst)

    note_name = args.note_filename or md_path.name
    if not note_name.endswith(".md"):
        note_name += ".md"

    # Only bundle images actually referenced by the note (supports 0-figure notes cleanly)
    referenced = set(re.findall(r"\./assets/([^\s\)]+)", md_wolai))
    pngs: list[pathlib.Path] = []
    if assets_dir and assets_dir.exists() and referenced:
        pngs = [p for p in sorted(assets_dir.glob("*.png")) if p.name in referenced]

    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(note_name, md_wolai)
        for p in pngs:
            zf.write(p, f"assets/{p.name}")

    print(f"PACKED: {out_zip} ({out_zip.stat().st_size} bytes, {len(pngs)} images)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Cross-platform helper for paper-six-questions skill")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_loc = sub.add_parser("locate", help="Locate local PDF under paper root directories")
    p_loc.add_argument(
        "--root",
        action="append",
        default=None,
        help="Paper root directory (repeatable, or OS path-separated; defaults to PAPER_ROOTS env or common folders)",
    )
    p_loc.add_argument("--arxiv", default="", help="arXiv ID, e.g. 2301.00001v1")
    p_loc.add_argument("--query", default="", help="Title keywords")
    p_loc.add_argument(
        "--max-scan",
        type=int,
        default=80,
        help="Max recent PDFs to scan page-1 text when filename/OS index miss (default: 80, 0 to disable)",
    )
    p_loc.set_defaults(func=cmd_locate)

    p_ins = sub.add_parser("inspect", help="Inspect figure/table bounding boxes")
    p_ins.add_argument("--pdf", required=True)
    p_ins.add_argument("--pages", required=True, help="Comma-separated 1-based page numbers")
    p_ins.add_argument("--dpi", type=int, default=250)
    p_ins.add_argument("--keywords", default="")
    p_ins.set_defaults(func=cmd_inspect)

    p_crop = sub.add_parser("crop", help="Crop figures from PDF via Poppler or PyMuPDF")
    p_crop.add_argument("--pdf", required=True)
    p_crop.add_argument("--out-dir", required=True)
    p_crop.add_argument("--spec", required=True, help="Path to JSON crop spec")
    p_crop.add_argument("--dpi", type=int, default=250)
    p_crop.set_defaults(func=cmd_crop)

    p_pack = sub.add_parser("pack", help="Pack wolai-ready ZIP with relative ./assets/")
    p_pack.add_argument("--md", required=True)
    p_pack.add_argument("--assets-dir", default="")
    p_pack.add_argument("--out-zip", required=True)
    p_pack.add_argument("--note-filename", default="")
    p_pack.set_defaults(func=cmd_pack)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
