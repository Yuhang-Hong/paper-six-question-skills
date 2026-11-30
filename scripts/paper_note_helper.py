#!/usr/bin/env python3
"""Cross-platform helper utility for the paper-six-questions skill (macOS / Linux / Windows).

Subcommands:
  locate   Find a local PDF under one or more paper root directories. Weak filename
           matches are verified against the PDF's first page before being trusted.
  inspect  Print page pixel dimensions and bounding boxes for Figure/Table/heading cues,
           and (optionally) render a full-page PNG whose pixels match the crop coordinates.
  crop     Crop figures from a PDF into PNGs using Poppler (pdftoppm) or PyMuPDF (fitz).
  pack     Convert a Markdown note + referenced images into a wolai-ready .zip archive
           using relative ./assets/ paths. Fails loudly if any referenced image is missing.

Dependencies:
  - Python 3.9+ stdlib only.
  - PDF backend: Poppler (`pdftoppm` + `pdftotext`, preferred) OR `pymupdf` (`fitz`) fallback.

locate exit codes: 0 = verified match(es), 2 = nothing found, 3 = only WEAK (unverified) matches.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse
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


def normalize_text(s: str) -> str:
    """Lowercase and collapse whitespace/hyphen line breaks for robust title matching."""
    s = s.lower().replace("-\n", "")
    return re.sub(r"\s+", " ", s)


def page1_matches(text: str, base_id: str, tokens: list[str], version: str = "") -> bool:
    """True if page-1 text contains the arXiv ID (exact version if given) or most title tokens."""
    if not text:
        return False
    norm = normalize_text(text)
    if base_id:
        needle = base_id + version if version else base_id
        if needle in norm:
            return True
    if tokens:
        hits = sum(1 for t in tokens if t in norm)
        return hits >= max(2, min(3, len(tokens))) and hits / len(tokens) >= 0.6
    return False


def parse_arxiv(raw: str) -> tuple[str, str]:
    """Return (base_id, version) where version is '' or like 'v2'."""
    raw = raw.strip().lower()
    m = re.match(r"^(.*?)(v\d+)?$", raw)
    return (m.group(1) if m else raw, (m.group(2) or "") if m else "")


def cmd_locate(args: argparse.Namespace) -> int:
    roots = resolve_roots(args.root)
    if not roots:
        print("ERROR: No existing paper root directories found.", file=sys.stderr)
        return 1

    all_pdfs = iter_pdfs(roots)
    candidates: list[pathlib.Path] = []
    weak: list[pathlib.Path] = []

    base_id, version = parse_arxiv(args.arxiv) if args.arxiv else ("", "")
    tokens = tokenize_query(args.query) if args.query else []
    pdftotext_bin = get_pdftotext()
    have_text_backend = bool(pdftotext_bin) or try_import_fitz() is not None

    # Tier 1: arXiv ID in filename. A requested version must match exactly (v2 != v1).
    if base_id:
        by_id = [p for p in all_pdfs if base_id in p.name.lower()]
        if version:
            exact = [p for p in by_id if (base_id + version) in p.name.lower()]
            candidates.extend(exact)
            if not exact and by_id:
                print(
                    f"WARNING: no file matches version {version}; other versions of {base_id} exist.",
                    file=sys.stderr,
                )
                weak.extend(by_id)
        else:
            candidates.extend(by_id)

    # Tier 2: title keywords in filename are only WEAK evidence; verify against page 1.
    if not candidates and tokens:
        scored: list[tuple[int, float, int, pathlib.Path]] = []
        for p in all_pdfs:
            lname = p.name.lower()
            hits = sum(1 for t in tokens if t in lname)
            if hits > 0:
                scored.append((hits, safe_mtime(p), -len(p.name), p))
        scored.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        name_hits = [p for _, _, _, p in scored[:10]]
        if have_text_backend:
            verified = [
                p for p in name_hits
                if page1_matches(extract_first_page_text(p, pdftotext_bin), base_id, tokens, version)
            ]
            candidates.extend(verified[:5])
            weak.extend(p for p in name_hits if p not in verified)
        else:
            weak.extend(name_hits)

    # Tier 3: OS-native fast index search (macOS Spotlight / Windows Everything CLI)
    query_str = base_id or (args.query.strip() if args.query else "")
    if not candidates and query_str:
        sys_name = platform.system()
        found_idx: list[pathlib.Path] = []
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
                                found_idx.append(p)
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
                                found_idx.append(p)
                    except Exception:
                        pass
        for p in found_idx:
            if not have_text_backend or page1_matches(
                extract_first_page_text(p, pdftotext_bin), base_id, tokens, version
            ):
                candidates.append(p)

    # Tier 4: page-1 content scan of recent PDFs (handles renamed PDFs without any OS index)
    if not candidates and (base_id or tokens) and args.max_scan > 0 and have_text_backend:
        recent_pdfs = sorted(all_pdfs, key=safe_mtime, reverse=True)[: args.max_scan]
        content_hits: list[tuple[int, float, pathlib.Path]] = []
        for p in recent_pdfs:
            text = extract_first_page_text(p, pdftotext_bin)
            if not page1_matches(text, base_id, tokens, version):
                continue
            norm = normalize_text(text)
            needle = base_id + version if version else base_id
            score = 1000 if (base_id and needle in norm) else sum(1 for t in tokens if t in norm)
            content_hits.append((score, safe_mtime(p), p))
        content_hits.sort(key=lambda x: (x[0], x[1]), reverse=True)
        candidates.extend(p for _, _, p in content_hits[:5])

    def dedupe(items: list[pathlib.Path]) -> list[pathlib.Path]:
        seen: set[pathlib.Path] = set()
        out: list[pathlib.Path] = []
        for p in items:
            try:
                rp = p.resolve()
            except OSError:
                rp = p
            if rp not in seen:
                seen.add(rp)
                out.append(rp)
        return out

    unique = dedupe(candidates)
    if unique:
        for p in unique:
            print(p)
        return 0

    weak_unique = dedupe(weak)
    if weak_unique:
        print(
            "WARNING: only WEAK (unverified) matches; confirm with the user before using them.",
            file=sys.stderr,
        )
        for p in weak_unique[:5]:
            print(f"WEAK_MATCH\t{p}")
        return 3

    print("NOT_FOUND")
    return 2


def png_size(path: pathlib.Path) -> tuple[int, int]:
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG: {path}")
    w, h = struct.unpack(">II", head[16:24])
    return w, h


def render_page_png(pdf: pathlib.Path, page: int, dpi: int, out_png: pathlib.Path) -> bool:
    """Render a full page to PNG at the same DPI used by crop. Returns True on success."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    pdftoppm_bin = get_pdftoppm()
    if pdftoppm_bin:
        prefix = out_png.with_suffix("")
        subprocess.check_call(
            [pdftoppm_bin, "-png", "-r", str(dpi), "-f", str(page), "-l", str(page),
             "-singlefile", str(pdf), str(prefix)]
        )
        return out_png.exists()
    fitz = try_import_fitz()
    if fitz is not None:
        scale = dpi / 72.0
        with fitz.open(str(pdf)) as doc:
            pix = doc[page - 1].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
            pix.save(str(out_png))
        return True
    return False


def cmd_inspect(args: argparse.Namespace) -> int:
    pdf = pathlib.Path(args.pdf).expanduser()
    dpi = args.dpi
    pages = [int(p.strip()) for p in args.pages.split(",") if p.strip()]
    keywords = (
        [k.lower() for k in args.keywords.split(",")]
        if args.keywords
        else ["figure", "fig.", "table", "abstract", "1.", "2.", "3.", "4.", "5.", "conclusion"]
    )
    preview_dir = pathlib.Path(args.preview_dir).expanduser() if args.preview_dir else None
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="p6q_inspect_"))

    try:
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

                # Pixel size comes from the actually rendered page (handles /Rotate pages).
                png_path = (preview_dir or tmp_dir) / f"page_{page}_preview.png"
                rendered = render_page_png(pdf, page, dpi, png_path)
                if rendered:
                    iw, ih = png_size(png_path)
                else:
                    iw, ih = round(pw_pt * dpi / 72.0), round(ph_pt * dpi / 72.0)
                sx, sy = iw / pw_pt, ih / ph_pt
                # pdftotext -bbox quirk on /Rotate 90|270 pages: the <page> size is the UNROTATED
                # size, but word boxes are already in the ROTATED frame. Detect via aspect ratio
                # and scale with the swapped (rotated) page size.
                if rendered and abs(iw / ih - pw_pt / ph_pt) > 0.02:
                    sx, sy = iw / ph_pt, ih / pw_pt
                    print(
                        f"NOTE: page {page} is rotated 90/270 deg; coordinates match the "
                        f"rendered page ({iw}x{ih}px).",
                        file=sys.stderr,
                    )
                print(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
                if preview_dir and rendered:
                    print(f"  PREVIEW: {png_path}")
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
                    rect = pg.rect  # already rotation-aware
                    iw = round(rect.width * scale)
                    ih = round(rect.height * scale)
                    print(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
                    if preview_dir:
                        png_path = preview_dir / f"page_{page}_preview.png"
                        if render_page_png(pdf, page, dpi, png_path):
                            print(f"  PREVIEW: {png_path}")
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
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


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
                    pdftoppm_bin, "-png", "-r", str(args.dpi),
                    "-f", page, "-l", page,
                    "-x", x, "-y", y, "-W", w, "-H", h,
                    "-singlefile", str(pdf), str(prefix),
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


IMG_REF_RE = re.compile(r"!\[([^\]]*)\]\(([^)\n]*)\)")


def parse_img_target(raw: str) -> str:
    """Extract the path from a Markdown image target: <path with spaces>, path "title", or bare path."""
    raw = raw.strip()
    if raw.startswith("<"):
        end = raw.find(">")
        if end != -1:
            return raw[1:end]
    raw = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw)
    return raw


def resolve_image(
    ref: str, md_dir: pathlib.Path, assets_dir: pathlib.Path | None
) -> pathlib.Path | None:
    candidates: list[pathlib.Path] = []
    for variant in {ref, urllib.parse.unquote(ref)}:
        if variant.startswith("file://"):
            variant = urllib.parse.unquote(urllib.parse.urlparse(variant).path)
            if re.match(r"^/[A-Za-z]:/", variant):  # file:///C:/...
                variant = variant[1:]
        p = pathlib.Path(variant.replace("\\", "/")) if os.name == "nt" else pathlib.Path(variant)
        if p.is_absolute():
            candidates.append(p)
        else:
            candidates.append(md_dir / p)
        if assets_dir:
            candidates.append(assets_dir / p.name)
    for c in candidates:
        try:
            if c.is_file():
                return c.resolve()
        except OSError:
            continue
    return None


def cmd_pack(args: argparse.Namespace) -> int:
    md_path = pathlib.Path(args.md).expanduser()
    assets_dir = pathlib.Path(args.assets_dir).expanduser() if args.assets_dir else None
    out_zip = pathlib.Path(args.out_zip).expanduser()

    md_text = md_path.read_text(encoding="utf-8")
    md_dir = md_path.parent

    files: dict[str, pathlib.Path] = {}  # zip name -> source file
    missing: list[str] = []

    def rewrite(match: re.Match) -> str:
        alt, raw_target = match.group(1), match.group(2)
        ref = parse_img_target(raw_target)
        if re.match(r"^(https?:|data:)", ref, flags=re.IGNORECASE) or not ref:
            return match.group(0)
        src = resolve_image(ref, md_dir, assets_dir)
        if src is None:
            missing.append(ref)
            return match.group(0)
        name = src.name
        if name in files and files[name] != src:
            stem, suffix, i = src.stem, src.suffix, 2
            while f"{stem}_{i}{suffix}" in files:
                i += 1
            name = f"{stem}_{i}{suffix}"
        files[name] = src
        return f"![{alt}](./assets/{urllib.parse.quote(name)})"

    md_wolai = IMG_REF_RE.sub(rewrite, md_text)

    if missing:
        print("ERROR: Referenced image(s) not found; ZIP NOT created:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        return 1

    # Convert GitHub-style alerts to clean standard blockquotes for wolai
    alert_map = {
        "> [!WARNING]\n": "> **⚠️ 注意**\n",
        "> [!IMPORTANT]\n": "> **📌 重点**\n",
        "> [!NOTE]\n": "> **📝 备注**\n",
        "> [!TIP]\n": "> **💡 提示**\n",
        "> [!CAUTION]\n": "> **🚨 警示**\n",
    }
    for src_s, dst_s in alert_map.items():
        md_wolai = md_wolai.replace(src_s, dst_s)

    note_name = args.note_filename or md_path.name
    if not note_name.endswith(".md"):
        note_name += ".md"

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(note_name, md_wolai)
        for name, src in files.items():
            zf.write(src, f"assets/{name}")

    print(f"PACKED: {out_zip} ({out_zip.stat().st_size} bytes, {len(files)} images)")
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
    p_loc.add_argument("--arxiv", default="", help="arXiv ID, e.g. 2301.00001v1 (a version is matched exactly)")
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
    p_ins.add_argument(
        "--preview-dir",
        default="",
        help="If set, save page_<N>_preview.png (full page at --dpi; pixels match crop coordinates)",
    )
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
