#!/usr/bin/env python3
"""Cross-platform helper utility for the paper-six-questions skill (macOS / Linux / Windows).

Subcommands:
  locate   Find a local PDF under one or more paper root directories. Supports
           exact size + SHA-256 matching via --match-file (ideal when working from
           an uploaded copy), boundary-checked arXiv versions (v2 != v20, v2 != v1),
           and page-1 verification for title/keyword matches.
  inspect  Print page pixel dimensions and bounding boxes for Figure/Table/heading cues,
           and (optionally) render a full-page PNG whose pixels match crop coordinates.
  crop     Crop figures from a PDF into PNGs using Poppler (pdftoppm) or PyMuPDF (fitz).
  export   Export a portable Markdown note + relative ./<short_name>_assets/ directory
           (universal for Obsidian / Typora / VS Code / Notion; creates no empty folder
           when 0 images are referenced). Uses the same strict image validation as pack.
  pack     Convert a Markdown note + referenced images into a wolai-ready .zip archive
           using relative ./assets/ paths. Strictly restricts images to the note/assets
           directories, ignores code blocks, supports reference-style images and
           parenthesized filenames, and fails loudly if any image is missing or refused.

Dependencies:
  - Python 3.9+ stdlib only.
  - PDF backend: Poppler (`pdftoppm` + `pdftotext`, preferred) OR `pymupdf` (`fitz`) fallback.

locate exit codes: 0 = unique verified match, 2 = nothing found, 3 = only WEAK (unverified) matches, 4 = multiple verified matches (MULTI_MATCH).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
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

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}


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


def get_pdfinfo() -> str | None:
    return find_binary(
        "pdfinfo",
        [
            "/opt/homebrew/bin/pdfinfo",
            "/usr/local/bin/pdfinfo",
            r"%LOCALAPPDATA%\Microsoft\WinGet\Links\pdfinfo.exe",
            r"C:\Program Files\poppler\Library\bin\pdfinfo.exe",
        ],
    )


def get_page_rotation(pdf: pathlib.Path, page: int, pdfinfo_bin: str | None) -> int | None:
    """Return page rotation degrees (0/90/180/270) via pdfinfo without rendering pixels, or None if unavailable."""
    if not pdfinfo_bin:
        return None
    try:
        out = subprocess.check_output(
            [pdfinfo_bin, "-f", str(page), "-l", str(page), str(pdf)],
            text=True,
            errors="ignore",
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        m = re.search(rf"Page\s+{page}\s+rot:\s+(\d+)", out)
        if m:
            return int(m.group(1)) % 360
    except Exception:
        pass
    return None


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
    parts = [t.lower() for t in re.split(r"[\s:_\-,/()\[\]]+", query) if t]
    long_tokens = [t for t in parts if len(t) >= 3]
    if long_tokens:
        return long_tokens
    return [t for t in parts if len(t) >= 2]


def safe_mtime(p: pathlib.Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def safe_size(p: pathlib.Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return -1


def file_sha256(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def normalize_text(s: str) -> str:
    """Lowercase and collapse whitespace/hyphen line breaks for robust title matching."""
    s = s.lower().replace("-\n", "")
    return re.sub(r"\s+", " ", s)


def parse_arxiv(raw: str) -> tuple[str, str]:
    """Return (base_id, version) where version is '' or like 'v2'."""
    raw = raw.strip().lower()
    raw = re.sub(r"^arxiv:", "", raw)
    m = re.match(r"^(.*?)(v\d+)?$", raw)
    return (m.group(1) if m else raw, (m.group(2) or "") if m else "")


def contains_arxiv_exact(text: str, base_id: str, version: str = "") -> bool:
    """Boundary-safe arXiv match: v2 != v20, and 2301.00002 matches 2301.00002.pdf without matching 2301.000021 or 2301.00002.1."""
    if not base_id:
        return False
    if version:
        pat = rf"(?<![0-9a-z]){re.escape(base_id + version)}(?!\d)"
    else:
        pat = rf"(?<![0-9a-z]){re.escape(base_id)}(?!(?:\d|\.\d))"
    return re.search(pat, text, flags=re.IGNORECASE) is not None


def extract_arxiv_versions(text: str, base_id: str) -> set[str]:
    """Extract all explicit version tags (e.g. {'v1', 'v20'}) attached to base_id in text."""
    if not base_id:
        return set()
    pat = rf"(?<![0-9a-z]){re.escape(base_id)}(v\d+)(?!\d)"
    return {m.group(1).lower() for m in re.finditer(pat, text, flags=re.IGNORECASE)}


def token_boundary_match(norm_text: str, token: str) -> bool:
    """Match a single ASCII alphanumeric token on word boundaries so short/single-word titles like AlexNet match cleanly."""
    if re.fullmatch(r"[0-9a-z]+", token):
        return re.search(rf"(?<![0-9a-z]){re.escape(token)}(?![0-9a-z])", norm_text) is not None
    return token in norm_text


def title_tokens_match(norm_text: str, tokens: list[str]) -> bool:
    if not tokens:
        return False
    if len(tokens) == 1:
        return token_boundary_match(norm_text, tokens[0])
    hits = sum(1 for t in tokens if t in norm_text)
    return hits >= min(3, len(tokens)) and hits / len(tokens) >= 0.6


def verify_candidate(
    pdf: pathlib.Path,
    page1_text: str,
    base_id: str,
    version: str,
    tokens: list[str],
) -> str:
    """Classify a candidate PDF as 'exact', 'weak', or 'none'.

    When an explicit arXiv version (e.g. v2) is requested:
      - Only a confirmed exact version match (boundary-safe, v2 != v20) returns 'exact'.
      - A conflicting version (e.g. v1 or v20) or an unverified title-only match returns 'weak'
        and NEVER gets promoted to 'exact' by matching the same title.
    """
    norm = normalize_text(page1_text) if page1_text else ""
    fname = pdf.name.lower()

    if base_id and version:
        found_versions = extract_arxiv_versions(fname, base_id) | extract_arxiv_versions(norm, base_id)
        if version in found_versions:
            return "exact"
        if found_versions:
            return "weak"
        if contains_arxiv_exact(fname, base_id) or contains_arxiv_exact(norm, base_id):
            return "weak"
        if norm and title_tokens_match(norm, tokens):
            return "weak"
        return "none"

    if base_id:
        if contains_arxiv_exact(fname, base_id) or contains_arxiv_exact(norm, base_id):
            return "exact"

    if norm and title_tokens_match(norm, tokens):
        return "exact"

    return "none"


def cmd_locate(args: argparse.Namespace) -> int:
    roots = resolve_roots(args.root)
    if not roots:
        print("ERROR: No existing paper root directories found.", file=sys.stderr)
        return 1

    all_pdfs = iter_pdfs(roots)
    candidates: list[pathlib.Path] = []
    weak: list[pathlib.Path] = []

    # Tier 0: Exact file-size + SHA-256 content match (fast and filename-agnostic).
    if args.match_file:
        target_path = pathlib.Path(args.match_file).expanduser()
        if not target_path.is_file():
            print(f"ERROR: --match-file not found: {target_path}", file=sys.stderr)
            return 1
        try:
            target_size = target_path.stat().st_size
            size_matches = [p for p in all_pdfs if safe_size(p) == target_size]
            if size_matches:
                target_hash = file_sha256(target_path)
                for p in size_matches:
                    try:
                        if file_sha256(p) == target_hash:
                            candidates.append(p)
                    except OSError:
                        pass
        except OSError as e:
            print(f"WARNING: --match-file failed ({e}); falling back to metadata search.", file=sys.stderr)

    base_id, version = parse_arxiv(args.arxiv) if args.arxiv else ("", "")
    tokens = tokenize_query(args.query) if args.query else []
    pdftotext_bin = get_pdftotext()
    have_text_backend = bool(pdftotext_bin) or try_import_fitz() is not None
    page1_cache: dict[pathlib.Path, str] = {}

    def get_page1(p: pathlib.Path) -> str:
        if p not in page1_cache:
            page1_cache[p] = extract_first_page_text(p, pdftotext_bin) if have_text_backend else ""
        return page1_cache[p]

    # Tier 1: arXiv ID in filename (boundary-safe; requested version must match exactly).
    if not candidates and base_id:
        by_id = [p for p in all_pdfs if contains_arxiv_exact(p.name, base_id)]
        if version:
            exact = [p for p in by_id if contains_arxiv_exact(p.name, base_id, version)]
            candidates.extend(exact)
            if not exact and by_id:
                print(
                    f"WARNING: no filename matches exact version {version}; other versions of {base_id} exist.",
                    file=sys.stderr,
                )
                weak.extend(by_id)
        else:
            candidates.extend(by_id)

    # Tier 2: title keywords in filename are weak until verified against page 1.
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
            for p in name_hits:
                status = verify_candidate(p, get_page1(p), base_id, version, tokens)
                if status == "exact":
                    candidates.append(p)
                else:
                    weak.append(p)
            candidates = candidates[:5]
        else:
            weak.extend(name_hits)

    # Tier 3: OS-native fast index search (macOS Spotlight / Windows Everything CLI)
    query_str = (base_id + version) if base_id else (args.query.strip() if args.query else "")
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
            if have_text_backend:
                status = verify_candidate(p, get_page1(p), base_id, version, tokens)
                if status == "exact":
                    candidates.append(p)
                elif status == "weak":
                    weak.append(p)
            elif not version or contains_arxiv_exact(p.name, base_id, version):
                candidates.append(p)
            else:
                weak.append(p)

    # Tier 4: page-1 content scan of recent PDFs (handles renamed PDFs without any OS index)
    if not candidates and (base_id or tokens) and args.max_scan > 0 and have_text_backend:
        recent_pdfs = sorted(all_pdfs, key=safe_mtime, reverse=True)[: args.max_scan]
        if pdftotext_bin:
            to_extract = [p for p in recent_pdfs if p not in page1_cache]
            if len(to_extract) > 1:
                workers = min(4, len(to_extract), os.cpu_count() or 2)
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                    futs = {ex.submit(extract_first_page_text, p, pdftotext_bin): p for p in to_extract}
                    for fut, p in futs.items():
                        page1_cache[p] = fut.result()
        content_hits: list[tuple[int, float, pathlib.Path]] = []
        for p in recent_pdfs:
            text = get_page1(p)
            status = verify_candidate(p, text, base_id, version, tokens)
            if status == "exact":
                norm = normalize_text(text)
                score = (
                    1000
                    if (base_id and contains_arxiv_exact(norm, base_id, version))
                    else sum(1 for t in tokens if t in norm)
                )
                content_hits.append((score, safe_mtime(p), p))
            elif status == "weak":
                weak.append(p)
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
    if len(unique) == 1:
        print(unique[0])
        return 0
    if len(unique) > 1:
        print(
            f"WARNING: multiple ({len(unique)}) verified matches found; confirm with the user which copy/directory to use.",
            file=sys.stderr,
        )
        for p in unique:
            print(f"MULTI_MATCH\t{p}")
        return 4

    weak_unique = dedupe(weak)
    if weak_unique:
        print(
            "WARNING: only WEAK (unverified or different-version) matches; confirm with the user before using them.",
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
            [
                pdftoppm_bin, "-png", "-r", str(dpi), "-f", str(page), "-l", str(page),
                "-singlefile", str(pdf), str(prefix),
            ]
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
    raw_preview_dpi = getattr(args, "preview_dpi", 120)
    eff_preview_dpi = dpi if (not raw_preview_dpi or raw_preview_dpi <= 0) else min(dpi, raw_preview_dpi)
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
            pdfinfo_bin = get_pdfinfo()
            if preview_dir:
                preview_dir.mkdir(parents=True, exist_ok=True)

            def _inspect_poppler_page(page: int) -> tuple[list[str], list[str]]:
                out_lines: list[str] = []
                err_lines: list[str] = []
                xml = subprocess.check_output(
                    [pdftotext_bin, "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
                    text=True,
                    errors="ignore",
                )
                m = re.search(r'<page width="([^"]+)" height="([^"]+)">', xml)
                if not m:
                    return out_lines, err_lines
                pw_pt, ph_pt = float(m.group(1)), float(m.group(2))

                rot90 = False
                prev_size: tuple[int, int] | None = None
                png_path: pathlib.Path | None = None

                if preview_dir:
                    png_path = preview_dir / f"page_{page}_preview.png"
                    if render_page_png(pdf, page, eff_preview_dpi, png_path):
                        prev_w, prev_h = png_size(png_path)
                        prev_size = (prev_w, prev_h)
                        if abs(prev_w / prev_h - pw_pt / ph_pt) > 0.02:
                            rot90 = True
                else:
                    rot_deg = get_page_rotation(pdf, page, pdfinfo_bin)
                    if rot_deg is not None:
                        rot90 = (rot_deg % 180) == 90
                    else:
                        probe_png = tmp_dir / f"page_{page}_probe.png"
                        if render_page_png(pdf, page, 36, probe_png):
                            pr_w, pr_h = png_size(probe_png)
                            if abs(pr_w / pr_h - pw_pt / ph_pt) > 0.02:
                                rot90 = True

                # pdftotext -bbox quirk on /Rotate 90|270 pages: <page> size is UNROTATED,
                # while word boxes are already in the ROTATED frame.
                eff_w_pt = ph_pt if rot90 else pw_pt
                eff_h_pt = pw_pt if rot90 else ph_pt
                if prev_size is not None and eff_preview_dpi == dpi:
                    iw, ih = prev_size
                else:
                    iw = round(eff_w_pt * dpi / 72.0)
                    ih = round(eff_h_pt * dpi / 72.0)
                sx, sy = iw / eff_w_pt, ih / eff_h_pt

                if rot90:
                    err_lines.append(
                        f"NOTE: page {page} is rotated 90/270 deg; coordinates match the "
                        f"rendered page ({iw}x{ih}px)."
                    )

                if prev_size is not None and eff_preview_dpi != dpi:
                    out_lines.append(
                        f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI; "
                        f"preview {prev_size[0]}x{prev_size[1]} px @ {eff_preview_dpi} DPI) ==="
                    )
                else:
                    out_lines.append(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
                if preview_dir and png_path and prev_size is not None:
                    out_lines.append(f"  PREVIEW: {png_path}")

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
                        out_lines.append(f"  {txt:18s} px=({x1},{y1},{x2},{y2})")
                return out_lines, err_lines

            if len(pages) > 1:
                workers = min(4, len(pages), os.cpu_count() or 2)
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                    results = list(ex.map(_inspect_poppler_page, pages))
            else:
                results = [_inspect_poppler_page(p) for p in pages]

            for out_lines, err_lines in results:
                for el in err_lines:
                    print(el, file=sys.stderr)
                for ol in out_lines:
                    print(ol)
            return 0

        fitz = try_import_fitz()
        if fitz is not None:
            scale = dpi / 72.0
            prev_mat = fitz.Matrix(eff_preview_dpi / 72.0, eff_preview_dpi / 72.0)
            with fitz.open(str(pdf)) as doc:
                for page in pages:
                    if page < 1 or page > len(doc):
                        continue
                    pg = doc[page - 1]
                    rect = pg.rect  # rotation-aware visual rectangle
                    iw = round(rect.width * scale)
                    ih = round(rect.height * scale)
                    prev_size: tuple[int, int] | None = None
                    png_path: pathlib.Path | None = None
                    if preview_dir:
                        preview_dir.mkdir(parents=True, exist_ok=True)
                        pix = pg.get_pixmap(matrix=prev_mat, alpha=False)
                        prev_size = (pix.width, pix.height)
                        if eff_preview_dpi == dpi:
                            iw, ih = pix.width, pix.height
                        png_path = preview_dir / f"page_{page}_preview.png"
                        pix.save(str(png_path))
                    sx = iw / rect.width if rect.width else scale
                    sy = ih / rect.height if rect.height else scale
                    rot_mat = pg.rotation_matrix
                    if prev_size is not None and eff_preview_dpi != dpi:
                        print(
                            f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI; "
                            f"preview {prev_size[0]}x{prev_size[1]} px @ {eff_preview_dpi} DPI) ==="
                        )
                    else:
                        print(f"=== Page {page} ({iw}x{ih} px @ {dpi} DPI) ===")
                    if png_path is not None:
                        print(f"  PREVIEW: {png_path}")
                    # PyMuPDF get_text("words") returns unrotated coordinates; multiply by
                    # pg.rotation_matrix to align 1:1 with the rendered visual page pixels.
                    for x0, y0, x1, y1, word, *_ in pg.get_text("words"):
                        ltxt = word.lower()
                        if any(ltxt == k or ltxt.startswith(k) for k in keywords):
                            r = fitz.Rect(x0, y0, x1, y1) * rot_mat
                            print(
                                f"  {word:18s} px=({round(r.x0 * sx)},{round(r.y0 * sy)},"
                                f"{round(r.x1 * sx)},{round(r.y1 * sy)})"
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
        def _crop_one(item: dict) -> pathlib.Path:
            name = item["name"]
            if name.lower().endswith(".png"):
                name = name[:-4]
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
            return out_dir / f"{name}.png"

        if len(spec) > 1:
            workers = min(4, len(spec), os.cpu_count() or 2)
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                out_files = list(ex.map(_crop_one, spec))
        else:
            out_files = [_crop_one(item) for item in spec]

        for out_file in out_files:
            print(f"CROPPED: {out_file} ({out_file.stat().st_size} bytes)")
        return 0

    fitz = try_import_fitz()
    if fitz is not None:
        scale = args.dpi / 72.0
        mat = fitz.Matrix(scale, scale)
        with fitz.open(str(pdf)) as doc:
            page_pix_cache: dict[int, object] = {}
            for item in spec:
                name = item["name"]
                if name.lower().endswith(".png"):
                    name = name[:-4]
                pno = int(item["page"])
                if pno not in page_pix_cache:
                    # Render the full visual page so crop pixel coordinates match inspect's
                    # preview PNG 1:1 on every /Rotate angle (0/90/180/270).
                    page_pix_cache[pno] = doc[pno - 1].get_pixmap(matrix=mat, alpha=False)
                full_pix = page_pix_cache[pno]
                x0 = int(round(float(item["x"])))
                y0 = int(round(float(item["y"])))
                x1 = x0 + int(round(float(item["w"])))
                y1 = y0 + int(round(float(item["h"])))
                sub_rect = fitz.IRect(x0, y0, x1, y1) & full_pix.irect
                if sub_rect.is_empty:
                    print(f"ERROR: Crop rectangle for '{name}' is outside page {pno}.", file=sys.stderr)
                    return 1
                crop_pix = fitz.Pixmap(full_pix.colorspace, sub_rect, full_pix.alpha)
                crop_pix.copy(full_pix, sub_rect)
                out_file = out_dir / f"{name}.png"
                crop_pix.save(str(out_file))
                print(f"CROPPED: {out_file} ({out_file.stat().st_size} bytes)")
        return 0

    print(f"ERROR: No PDF cropping backend found. {backend_install_hint()}", file=sys.stderr)
    return 1


FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})")
REF_DEF_RE = re.compile(r"^[ ]{0,3}\[([^\]]+)\]:[ \t]*(.+?)[ \t]*$")


def normalize_ref_label(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).lower()


def parse_img_target(raw: str) -> str:
    """Extract the path from a Markdown link/image target: <path>, path "title", or bare path."""
    raw = raw.strip()
    if raw.startswith("<"):
        end = raw.find(">")
        if end != -1:
            return raw[1:end].strip()
    raw = re.sub(r"""\s+(?:"[^"]*"|'[^']*')\s*$""", "", raw)
    return raw.strip()


def collect_ref_definitions(md_text: str) -> dict[str, str]:
    """Collect Markdown reference definitions [label]: target outside fenced code blocks."""
    defs: dict[str, str] = {}
    fence_char = ""
    fence_len = 0
    for line in md_text.splitlines():
        if fence_char:
            m_close = re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", line)
            if m_close:
                fence_char = ""
                fence_len = 0
            continue
        m_open = FENCE_OPEN_RE.match(line)
        if m_open:
            fence_char = m_open.group(1)[0]
            fence_len = len(m_open.group(1))
            continue
        m_def = REF_DEF_RE.match(line)
        if m_def:
            key = normalize_ref_label(m_def.group(1))
            if key not in defs:
                defs[key] = parse_img_target(m_def.group(2))
    return defs


def scan_bracket_text(text: str, start: int) -> tuple[str, int] | None:
    """Scan balanced [...] starting at '['; returns (inner_text, index_after_closing_bracket)."""
    if start >= len(text) or text[start] != "[":
        return None
    i = start + 1
    depth = 1
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        elif ch == "\n":
            return None
        i += 1
    return None


def scan_paren_target(text: str, start: int) -> tuple[str, int] | None:
    """Scan (...) starting at '(' supporting <angle brackets>, balanced parens, apostrophes in filenames, and optional quoted titles."""
    if start >= len(text) or text[start] != "(":
        return None
    i = start + 1
    while i < len(text) and text[i] in " \t":
        i += 1
    if i < len(text) and text[i] == "<":
        end_angle = text.find(">", i + 1)
        if end_angle == -1 or "\n" in text[i:end_angle]:
            return None
        j = end_angle + 1
        in_q = ""
        while j < len(text):
            c = text[j]
            if c == "\\" and j + 1 < len(text):
                j += 2
                continue
            if c == "\n":
                return None
            if in_q:
                if c == in_q:
                    in_q = ""
            else:
                if c in ('"', "'") and j > end_angle + 1 and text[j - 1] in " \t":
                    in_q = c
                elif c == ")":
                    return text[i + 1 : end_angle].strip(), j + 1
            j += 1
        return None

    def _scan(allow_title_quotes: bool) -> tuple[str, int] | None:
        idx = i
        depth = 1
        in_quote = ""
        while idx < len(text):
            ch = text[idx]
            if ch == "\\" and idx + 1 < len(text):
                idx += 2
                continue
            if ch == "\n":
                return None
            if in_quote:
                if ch == in_quote:
                    in_quote = ""
            else:
                # Only treat quotes as an optional Markdown title delimiter when preceded by whitespace,
                # so filenames containing apostrophes (e.g., author's.png) never swallow the closing ')'.
                if allow_title_quotes and ch in ('"', "'") and idx > start + 1 and text[idx - 1] in " \t":
                    in_quote = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        return parse_img_target(text[start + 1 : idx]), idx + 1
            idx += 1
        return None

    res = _scan(allow_title_quotes=True)
    if res is not None:
        return res
    return _scan(allow_title_quotes=False)


def is_within_roots(path: pathlib.Path, allowed_roots: list[pathlib.Path]) -> bool:
    for root in allowed_roots:
        try:
            if path.is_relative_to(root):
                return True
        except ValueError:
            continue
    return False


def resolve_image(
    ref: str,
    md_dir: pathlib.Path,
    assets_dir: pathlib.Path | None,
    allowed_roots: list[pathlib.Path],
) -> tuple[pathlib.Path | None, str | None]:
    """Resolve a local image reference strictly within allowed_roots and ALLOWED_IMAGE_EXTS.

    Returns (resolved_path, error_reason). error_reason is None on success, 'missing', or 'refused'.
    """
    seen_candidates: list[pathlib.Path] = []
    for variant in (ref, urllib.parse.unquote(ref)):
        v = variant
        if v.startswith("file://"):
            v = urllib.parse.unquote(urllib.parse.urlparse(v).path)
            if re.match(r"^/[A-Za-z]:/", v):  # file:///C:/...
                v = v[1:]
        p = pathlib.Path(v.replace("\\", "/")) if os.name == "nt" else pathlib.Path(v)
        if p.is_absolute():
            seen_candidates.append(p)
        else:
            seen_candidates.append(md_dir / p)
        if assets_dir and p.name and not p.is_absolute() and ".." not in p.parts:
            seen_candidates.append(assets_dir / p.name)

    found_outside = False
    for cand in seen_candidates:
        try:
            if not cand.is_file():
                continue
            rp = cand.resolve()
        except OSError:
            continue
        if not is_within_roots(rp, allowed_roots):
            found_outside = True
            continue
        if rp.suffix.lower() not in ALLOWED_IMAGE_EXTS:
            found_outside = True
            continue
        return rp, None

    if found_outside:
        return None, "refused"
    return None, "missing"


def process_markdown_line(
    line: str,
    ref_defs: dict[str, str],
    rewrite_fn,
) -> str:
    """Rewrite inline and reference-style Markdown images on a line while skipping inline code spans."""
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        # Skip inline code spans (`...` or ``...``)
        if ch == "`":
            j = i
            while j < n and line[j] == "`":
                j += 1
            ticks = line[i:j]
            end = line.find(ticks, j)
            if end != -1:
                out.append(line[i : end + len(ticks)])
                i = end + len(ticks)
                continue
            out.append(ticks)
            i = j
            continue

        # Image candidate: ![alt](target) or ![alt][ref] / ![alt][] / ![alt]
        if ch == "!" and i + 1 < n and line[i + 1] == "[":
            alt_res = scan_bracket_text(line, i + 1)
            if alt_res is not None:
                alt, after_alt = alt_res
                if after_alt < n and line[after_alt] == "(":
                    tgt_res = scan_paren_target(line, after_alt)
                    if tgt_res is not None:
                        target, after_tgt = tgt_res
                        out.append(rewrite_fn(alt, target, line[i:after_tgt], None))
                        i = after_tgt
                        continue
                elif after_alt < n and line[after_alt] == "[":
                    lbl_res = scan_bracket_text(line, after_alt)
                    if lbl_res is not None:
                        lbl, after_lbl = lbl_res
                        key = normalize_ref_label(lbl if lbl.strip() else alt)
                        if key in ref_defs:
                            out.append(rewrite_fn(alt, ref_defs[key], line[i:after_lbl], key))
                            i = after_lbl
                            continue
                else:
                    # Shortcut reference image: ![label] when [label]: ... exists
                    key = normalize_ref_label(alt)
                    if key in ref_defs:
                        out.append(rewrite_fn(alt, ref_defs[key], line[i:after_alt], key))
                        i = after_alt
                        continue

        out.append(ch)
        i += 1
    return "".join(out)


def find_remaining_ref_uses(lines: list[str], candidate_keys: set[str]) -> set[str]:
    """Find any reference labels in candidate_keys still referenced outside fenced/inline code and def lines."""
    used: set[str] = set()
    if not candidate_keys:
        return used
    fence_char = ""
    fence_len = 0
    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if fence_char:
            if re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", line):
                fence_char = ""
                fence_len = 0
            continue
        m_open = FENCE_OPEN_RE.match(line)
        if m_open:
            fence_char = m_open.group(1)[0]
            fence_len = len(m_open.group(1))
            continue
        if REF_DEF_RE.match(line):
            continue
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if ch == "`":
                j = i
                while j < n and line[j] == "`":
                    j += 1
                ticks = line[i:j]
                end = line.find(ticks, j)
                i = (end + len(ticks)) if end != -1 else j
                continue
            if ch == "[":
                res = scan_bracket_text(line, i)
                if res is not None:
                    text_in, after_first = res
                    if after_first < n and line[after_first] == "(":
                        # Inline link [text](url); advance past '[' only so nested constructs are still scanned.
                        i += 1
                        continue
                    if after_first < n and line[after_first] == "[":
                        lbl_res = scan_bracket_text(line, after_first)
                        if lbl_res is not None:
                            lbl, after_lbl = lbl_res
                            key = normalize_ref_label(lbl if lbl.strip() else text_in)
                            if key in candidate_keys:
                                used.add(key)
                            i = after_lbl
                            continue
                    key = normalize_ref_label(text_in)
                    if key in candidate_keys:
                        used.add(key)
                    i = after_first
                    continue
            i += 1
    return used


def sanitize_rewritten_ref_defs(
    lines: list[str],
    rewritten_ref_assets: dict[str, str],
) -> list[str]:
    """Remove or rewrite local-path reference definitions for packed images so exported ZIPs never leak local paths."""
    if not rewritten_ref_assets:
        return lines
    still_referenced = find_remaining_ref_uses(lines, set(rewritten_ref_assets.keys()))
    cleaned: list[str] = []
    fence_char = ""
    fence_len = 0
    for raw_line in lines:
        stripped = raw_line.rstrip("\r\n")
        ending = raw_line[len(stripped) :]
        if fence_char:
            cleaned.append(raw_line)
            if re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", stripped):
                fence_char = ""
                fence_len = 0
            continue
        m_open = FENCE_OPEN_RE.match(stripped)
        if m_open:
            fence_char = m_open.group(1)[0]
            fence_len = len(m_open.group(1))
            cleaned.append(raw_line)
            continue
        m_def = REF_DEF_RE.match(stripped)
        if m_def:
            orig_label = m_def.group(1)
            key = normalize_ref_label(orig_label)
            if key in rewritten_ref_assets:
                if key in still_referenced:
                    cleaned.append(f"[{orig_label}]: {rewritten_ref_assets[key]}{ending}")
                # Otherwise drop the now-unused local-path reference definition line cleanly.
                continue
        cleaned.append(raw_line)
    return cleaned


def normalize_assets_subdir(raw: str, note_stem: str) -> str:
    """Validate and normalize a relative assets subdirectory name (e.g. 'MemPrompt_assets' or 'assets')."""
    sub = (raw or "").strip().strip("/\\")
    if not sub:
        base = re.sub(r"_paper_note$", "", note_stem) or note_stem
        sub = f"{base}_assets"
    p = pathlib.PurePosixPath(sub.replace("\\", "/"))
    if p.is_absolute() or not p.parts or any(part in ("", ".", "..") for part in p.parts):
        raise ValueError(f"Invalid --assets-subdir: {raw!r}")
    return "/".join(p.parts)


def normalize_note_filename(raw: str, fallback_name: str) -> str:
    """Validate and normalize a single-file Markdown note filename."""
    name = (raw or fallback_name).strip()
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise ValueError(f"Invalid --note-filename: {raw!r}")
    if not name.lower().endswith(".md"):
        name += ".md"
    return name


def prepare_portable_markdown(
    md_path: pathlib.Path,
    assets_dir: pathlib.Path | None,
    assets_subdir: str,
    action_label: str,
    convert_alerts: bool = True,
) -> tuple[str | None, dict[str, pathlib.Path]]:
    """Validate local images, rewrite links to relative ./<assets_subdir>/, and sanitize local ref defs."""
    md_text = md_path.read_text(encoding="utf-8")
    md_dir = md_path.parent.resolve()
    allowed_roots: list[pathlib.Path] = [md_dir]
    if assets_dir and assets_dir.exists():
        resolved_assets = assets_dir.resolve()
        if resolved_assets not in allowed_roots:
            allowed_roots.append(resolved_assets)

    ref_defs = collect_ref_definitions(md_text)
    subdir_url = "/".join(urllib.parse.quote(part) for part in assets_subdir.split("/"))

    files: dict[str, pathlib.Path] = {}  # exported filename -> source file
    rewritten_ref_assets: dict[str, str] = {}  # normalized ref label -> ./<subdir>/<quoted_name>
    missing: list[str] = []
    refused: list[str] = []

    def rewrite_image(alt: str, ref: str, original: str, ref_key: str | None) -> str:
        if not ref or re.match(r"^(https?:|data:)", ref, flags=re.IGNORECASE):
            return original
        src, err = resolve_image(ref, md_dir, assets_dir, allowed_roots)
        if err == "refused":
            refused.append(ref)
            return original
        if err or src is None:
            missing.append(ref)
            return original
        name = src.name
        if name in files and files[name] != src:
            stem, suffix, idx = src.stem, src.suffix, 2
            while f"{stem}_{idx}{suffix}" in files:
                idx += 1
            name = f"{stem}_{idx}{suffix}"
        files[name] = src
        packed_url = f"./{subdir_url}/{urllib.parse.quote(name)}"
        if ref_key is not None:
            rewritten_ref_assets[ref_key] = packed_url
        return f"![{alt}]({packed_url})"

    # Rewrite line by line while preserving fenced code blocks untouched
    rebuilt_lines: list[str] = []
    fence_char = ""
    fence_len = 0
    for line in md_text.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        if fence_char:
            rebuilt_lines.append(line)
            if re.match(rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*$", stripped):
                fence_char = ""
                fence_len = 0
            continue
        m_open = FENCE_OPEN_RE.match(stripped)
        if m_open:
            fence_char = m_open.group(1)[0]
            fence_len = len(m_open.group(1))
            rebuilt_lines.append(line)
            continue
        ending = line[len(stripped) :]
        rebuilt_lines.append(process_markdown_line(stripped, ref_defs, rewrite_image) + ending)

    if refused or missing:
        if refused:
            print(
                f"ERROR: Refused image(s) outside allowed note/assets directories or unsupported type; {action_label}:",
                file=sys.stderr,
            )
            for r in refused:
                print(f"  - {r}", file=sys.stderr)
        if missing:
            print(f"ERROR: Referenced image(s) not found; {action_label}:", file=sys.stderr)
            for m in missing:
                print(f"  - {m}", file=sys.stderr)
        return None, {}

    rebuilt_lines = sanitize_rewritten_ref_defs(rebuilt_lines, rewritten_ref_assets)
    md_portable = "".join(rebuilt_lines)

    if convert_alerts:
        # Convert GitHub-style alerts to universal clean blockquotes (Obsidian / Typora / wolai friendly)
        alert_map = {
            "> [!WARNING]\n": "> **⚠️ 注意**\n",
            "> [!IMPORTANT]\n": "> **📌 重点**\n",
            "> [!NOTE]\n": "> **📝 备注**\n",
            "> [!TIP]\n": "> **💡 提示**\n",
            "> [!CAUTION]\n": "> **🚨 警示**\n",
        }
        for src_s, dst_s in alert_map.items():
            md_portable = md_portable.replace(src_s, dst_s)

    return md_portable, files


def cmd_export(args: argparse.Namespace) -> int:
    md_path = pathlib.Path(args.md).expanduser()
    assets_dir = pathlib.Path(args.assets_dir).expanduser() if args.assets_dir else None
    out_dir = pathlib.Path(args.out_dir).expanduser()

    try:
        note_name = normalize_note_filename(args.note_filename, md_path.name)
        assets_subdir = normalize_assets_subdir(args.assets_subdir, pathlib.Path(note_name).stem)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    md_portable, files = prepare_portable_markdown(
        md_path=md_path,
        assets_dir=assets_dir,
        assets_subdir=assets_subdir,
        action_label="export aborted",
        convert_alerts=not getattr(args, "keep_alerts", False),
    )
    if md_portable is None:
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)
    out_md = out_dir / note_name

    if files:
        target_assets_dir = out_dir.joinpath(*assets_subdir.split("/"))
        target_assets_dir.mkdir(parents=True, exist_ok=True)
        for name, src in files.items():
            dst = target_assets_dir / name
            if not (dst.exists() and dst.resolve() == src.resolve()):
                shutil.copy2(src, dst)
        out_md.write_text(md_portable, encoding="utf-8")
        print(
            f"EXPORTED: {out_md} ({out_md.stat().st_size} bytes, "
            f"{len(files)} images -> {target_assets_dir})"
        )
    else:
        out_md.write_text(md_portable, encoding="utf-8")
        print(f"EXPORTED: {out_md} ({out_md.stat().st_size} bytes, 0 images)")

    return 0


def extract_leading_h1(md_text: str) -> tuple[str | None, str]:
    """Extract the leading ATX H1 heading (# Title) and return (title, body_without_h1).

    Leading blank lines are tolerated; if a leading H1 is found, it and any immediately
    following blank lines are removed so wolai does not render a duplicate title below
    the page title derived from the .md filename.
    """
    lines = md_text.splitlines(keepends=True)
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx >= len(lines):
        return None, md_text
    m = re.match(r"^#[ \t]+(.+?)[ \t]*#*[ \t]*$", lines[idx].rstrip("\r\n"))
    if not m:
        return None, md_text
    title = m.group(1).strip()
    if not title:
        return None, md_text
    after = idx + 1
    while after < len(lines) and not lines[after].strip():
        after += 1
    body = "".join(lines[:idx] + lines[after:])
    return title, body


def title_to_zip_md_filename(title: str) -> str:
    """Convert an H1 paper title into a safe single-level .md filename inside a wolai ZIP."""
    cleaned = re.sub(r"[\r\n\x00]+", " ", title)
    # Path separators inside a ZIP create nested folders and break ./assets/ links in wolai.
    cleaned = cleaned.replace("/", "-").replace("\\", "-")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    if not cleaned:
        raise ValueError(f"Cannot derive ZIP filename from H1 title: {title!r}")
    if not cleaned.lower().endswith(".md"):
        cleaned += ".md"
    return cleaned


def cmd_pack(args: argparse.Namespace) -> int:
    md_path = pathlib.Path(args.md).expanduser()
    assets_dir = pathlib.Path(args.assets_dir).expanduser() if args.assets_dir else None
    out_zip = pathlib.Path(args.out_zip).expanduser()

    md_wolai, files = prepare_portable_markdown(
        md_path=md_path,
        assets_dir=assets_dir,
        assets_subdir="assets",
        action_label="ZIP NOT created",
        convert_alerts=True,
    )
    if md_wolai is None:
        return 1

    h1_title, md_without_h1 = extract_leading_h1(md_wolai)
    keep_h1 = getattr(args, "keep_h1", False)

    try:
        if args.note_filename:
            note_name = normalize_note_filename(args.note_filename, md_path.name)
            if h1_title and not keep_h1:
                try:
                    derived_name = title_to_zip_md_filename(h1_title)
                except ValueError:
                    derived_name = ""
                if note_name == derived_name or pathlib.Path(note_name).stem.strip() == h1_title:
                    md_wolai = md_without_h1
        elif h1_title:
            note_name = title_to_zip_md_filename(h1_title)
            if not keep_h1:
                md_wolai = md_without_h1
        else:
            note_name = normalize_note_filename("", md_path.name)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(note_name, md_wolai)
        for name, src in files.items():
            zf.write(src, f"assets/{name}")

    print(f"PACKED: {out_zip} ({out_zip.stat().st_size} bytes, {len(files)} images, entry={note_name!r})")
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
    p_loc.add_argument(
        "--arxiv",
        default="",
        help="arXiv ID, e.g. 2301.00001v1 (explicit versions are boundary-matched strictly)",
    )
    p_loc.add_argument("--query", default="", help="Title keywords")
    p_loc.add_argument(
        "--match-file",
        default="",
        help="Path to an existing/uploaded PDF to match by exact file size + SHA-256 hash before falling back to --arxiv/--query",
    )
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
    p_ins.add_argument("--dpi", type=int, default=200, help="Target crop coordinate DPI (default: 200)")
    p_ins.add_argument("--keywords", default="")
    p_ins.add_argument(
        "--preview-dir",
        default="",
        help="If set, save lightweight page_<N>_preview.png (rendered at --preview-dpi; coordinates always reported at --dpi)",
    )
    p_ins.add_argument(
        "--preview-dpi",
        type=int,
        default=120,
        help="DPI for preview PNGs when --preview-dir is set (default: 120, clamped to <= --dpi; 0 = same as --dpi)",
    )
    p_ins.set_defaults(func=cmd_inspect)

    p_crop = sub.add_parser("crop", help="Crop figures from PDF via Poppler or PyMuPDF")
    p_crop.add_argument("--pdf", required=True)
    p_crop.add_argument("--out-dir", required=True)
    p_crop.add_argument("--spec", required=True, help="Path to JSON crop spec")
    p_crop.add_argument("--dpi", type=int, default=200, help="Crop DPI (default: 200)")
    p_crop.set_defaults(func=cmd_crop)

    p_exp = sub.add_parser(
        "export",
        help="Export portable Markdown + relative ./<short_name>_assets/ directory (universal for Obsidian/Typora/VS Code)",
    )
    p_exp.add_argument("--md", required=True)
    p_exp.add_argument("--assets-dir", default="")
    p_exp.add_argument("--out-dir", required=True, help="Target directory where <note>.md (and assets subdir if needed) are written")
    p_exp.add_argument("--note-filename", default="", help="Output .md filename (defaults to source .md basename)")
    p_exp.add_argument(
        "--assets-subdir",
        default="",
        help="Relative subdirectory name for exported images (defaults to <short_name>_assets to avoid cross-paper collisions)",
    )
    p_exp.add_argument(
        "--keep-alerts",
        action="store_true",
        help="Keep GitHub-style > [!WARNING] alerts as-is instead of converting to universal blockquotes",
    )
    p_exp.set_defaults(func=cmd_export)

    p_pack = sub.add_parser("pack", help="Pack wolai-ready ZIP with relative ./assets/")
    p_pack.add_argument("--md", required=True)
    p_pack.add_argument("--assets-dir", default="")
    p_pack.add_argument("--out-zip", required=True)
    p_pack.add_argument(
        "--note-filename",
        default="",
        help="Optional override for the .md filename inside the ZIP (by default derived from the leading # H1 paper title so wolai uses it as the page title)",
    )
    p_pack.add_argument(
        "--keep-h1",
        action="store_true",
        help="Keep the leading # H1 line in the packed Markdown body instead of removing the duplicate page title",
    )
    p_pack.set_defaults(func=cmd_pack)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
