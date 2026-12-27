"""Pure-Python ATS-friendly multi-page PDF generator for PlacementPath Resume Builder.

Uses standard PDF 1.4 Type1 Helvetica/Helvetica-Bold fonts so every exported PDF
is lightweight, cleanly text-extractable by ATS parsers and pypdf, and requires
zero platform-specific native libraries (works identically on ARM64 & x86_64).
"""

from __future__ import annotations

import textwrap
from typing import Any


PAGE_WIDTH = 612  # US Letter width in pt
PAGE_HEIGHT = 792  # US Letter height in pt
MARGIN_X = 48
MARGIN_TOP = 50
MARGIN_BOTTOM = 46


def _to_pdf_ascii(value: str) -> str:
    """Normalizes common typography to WinAnsi-safe characters and escapes PDF delimiters."""
    replacements = {
        "\u2013": "-",
        "\u2014": " - ",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u00b7": "|",
        "\u2192": "->",
    }
    cleaned = str(value or "")
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)
    cleaned = cleaned.encode("latin-1", errors="ignore").decode("latin-1")
    cleaned = cleaned.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return cleaned


class _PdfCanvas:
    def __init__(self, template_key: str = "classic_ats") -> None:
        self.template_key = template_key
        self.pages: list[list[str]] = [[]]
        self.y = PAGE_HEIGHT - MARGIN_TOP
        self.accent_rgb = (
            "0.28 0.25 0.72"
            if template_key == "modern_clean"
            else "0.14 0.16 0.22"
            if template_key == "compact_tech"
            else "0.10 0.10 0.10"
        )
        self.body_size = 9.5 if template_key == "compact_tech" else 10.0
        self.line_step = 13.0 if template_key == "compact_tech" else 14.0

    def _ensure_space(self, needed: float) -> None:
        if self.y - needed < MARGIN_BOTTOM:
            self.pages.append([])
            self.y = PAGE_HEIGHT - MARGIN_TOP

    def add_line(
        self,
        text: str,
        *,
        font: str = "F1",
        size: float | None = None,
        indent: float = 0.0,
        rgb: str = "0.12 0.13 0.16",
        spacing: float | None = None,
    ) -> None:
        fs = size or self.body_size
        step = spacing or (fs + 3.8)
        self._ensure_space(step + 2)
        safe = _to_pdf_ascii(text)
        x = MARGIN_X + indent
        cmd = f"BT /{font} {fs:.1f} Tf {rgb} rg {x:.1f} {self.y:.1f} Td ({safe}) Tj ET"
        self.pages[-1].append(cmd)
        self.y -= step

    def add_wrapped(
        self,
        text: str,
        *,
        font: str = "F1",
        size: float | None = None,
        indent: float = 0.0,
        bullet: str = "",
        rgb: str = "0.15 0.16 0.20",
    ) -> None:
        raw = str(text or "").strip()
        if not raw:
            return
        fs = size or self.body_size
        usable_width = PAGE_WIDTH - (2 * MARGIN_X) - indent
        max_chars = max(35, int(usable_width / (fs * 0.51)))
        wrapped = textwrap.wrap(raw, width=max_chars) or [raw]
        for idx, line in enumerate(wrapped):
            prefix = bullet if idx == 0 else (" " * len(bullet))
            self.add_line(
                f"{prefix}{line}",
                font=font,
                size=fs,
                indent=indent,
                rgb=rgb,
                spacing=self.line_step,
            )

    def add_rule(self, rgb: str | None = None) -> None:
        self._ensure_space(10)
        color = rgb or self.accent_rgb
        x1 = MARGIN_X
        x2 = PAGE_WIDTH - MARGIN_X
        y_line = self.y + 4
        self.pages[-1].append(f"q 0.8 w {color} RG {x1} {y_line:.1f} m {x2} {y_line:.1f} l S Q")
        self.y -= 6

    def add_section_heading(self, title: str) -> None:
        self.y -= 6
        self._ensure_space(26)
        self.add_line(
            title.upper(),
            font="F2",
            size=11.0,
            rgb=self.accent_rgb,
            spacing=14.0,
        )
        self.add_rule(self.accent_rgb)

    def to_bytes(self) -> bytes:
        objects: list[bytes] = []

        # 1: Catalog, 2: Pages, 3: Helvetica (F1), 4: Helvetica-Bold (F2)
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")

        page_obj_nums: list[int] = []
        content_obj_nums: list[int] = []
        next_id = 5
        for _ in self.pages:
            page_obj_nums.append(next_id)
            content_obj_nums.append(next_id + 1)
            next_id += 2

        kids = " ".join(f"{pid} 0 R" for pid in page_obj_nums)
        objects.append(
            f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_obj_nums)} >>\nendobj\n".encode("latin-1")
        )
        objects.append(
            b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n"
        )
        objects.append(
            b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n"
        )

        for page_cmds, page_id, content_id in zip(self.pages, page_obj_nums, content_obj_nums):
            stream_data = "\n".join(page_cmds).encode("latin-1")
            page_dict = (
                f"{page_id} 0 obj\n"
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_id} 0 R >>\n"
                f"endobj\n"
            ).encode("latin-1")
            content_dict = (
                f"{content_id} 0 obj\n"
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
                + stream_data
                + b"\nendstream\nendobj\n"
            )
            objects.append(page_dict)
            objects.append(content_dict)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

        trailer = (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("latin-1")
        out.extend(trailer)
        return bytes(out)


def build_ats_resume_pdf(
    content: dict[str, Any],
    section_order: list[str] | None = None,
    template_key: str = "classic_ats",
) -> bytes:
    """Generates a clean ATS-friendly PDF from structured Resume Builder content."""
    canvas = _PdfCanvas(template_key=template_key)

    personal = content.get("personal") or {}
    links = content.get("links") or {}

    full_name = str(personal.get("full_name") or "Student Resume").strip()
    headline = str(personal.get("headline") or "").strip()
    canvas.add_line(full_name, font="F2", size=18.0, rgb=canvas.accent_rgb, spacing=21.0)
    if headline:
        canvas.add_line(headline, font="F1", size=10.5, rgb="0.32 0.34 0.42", spacing=14.0)

    contact_parts = [
        str(personal.get("email") or "").strip(),
        str(personal.get("phone") or "").strip(),
        str(personal.get("location") or "").strip(),
    ]
    link_parts = [
        str(links.get("github") or "").strip(),
        str(links.get("linkedin") or "").strip(),
        str(links.get("portfolio") or "").strip(),
    ]
    contact_line = " | ".join(p for p in contact_parts if p)
    links_line = " | ".join(p for p in link_parts if p)
    if contact_line:
        canvas.add_wrapped(contact_line, size=9.2, rgb="0.25 0.27 0.33")
    if links_line:
        canvas.add_wrapped(links_line, size=9.0, rgb="0.25 0.27 0.33")

    order = section_order or [
        "summary",
        "education",
        "skills",
        "projects",
        "experience",
        "certifications",
        "achievements",
    ]

    for section in order:
        if section == "summary":
            summary = str(content.get("summary") or "").strip()
            if summary:
                canvas.add_section_heading("Professional Summary")
                canvas.add_wrapped(summary)

        elif section == "education":
            edu_items = content.get("education") or []
            if edu_items:
                canvas.add_section_heading("Education")
                for edu in edu_items:
                    inst = str(edu.get("institution") or "").strip()
                    deg = str(edu.get("degree") or "").strip()
                    branch = str(edu.get("branch") or "").strip()
                    grad = str(edu.get("graduation_year") or "").strip()
                    cgpa = str(edu.get("cgpa") or "").strip()
                    title_line = " - ".join(p for p in [inst, grad] if p)
                    if title_line:
                        canvas.add_line(title_line, font="F2", spacing=13.5)
                    sub_parts = [p for p in [deg, branch, f"CGPA: {cgpa}" if cgpa else ""] if p]
                    if sub_parts:
                        canvas.add_wrapped(" | ".join(sub_parts), indent=4)
                    canvas.y -= 3

        elif section == "skills":
            skills = [str(s).strip() for s in (content.get("skills") or []) if str(s).strip()]
            if skills:
                canvas.add_section_heading("Technical Skills")
                canvas.add_wrapped(", ".join(skills))

        elif section == "projects":
            projects = content.get("projects") or []
            if projects:
                canvas.add_section_heading("Projects")
                for proj in projects:
                    title = str(proj.get("name") or proj.get("title") or "").strip()
                    stack = proj.get("tech_stack") or []
                    stack_str = ", ".join(str(s).strip() for s in stack if str(s).strip())
                    header = f"{title} ({stack_str})" if (title and stack_str) else title
                    if header:
                        canvas.add_line(header, font="F2", spacing=13.5)
                    desc = str(proj.get("description") or proj.get("detail") or "").strip()
                    if desc:
                        canvas.add_wrapped(desc, indent=8, bullet="- ")
                    for feat in proj.get("highlights") or proj.get("features") or []:
                        if str(feat).strip():
                            canvas.add_wrapped(str(feat).strip(), indent=8, bullet="- ")
                    metrics = str(proj.get("verified_metrics") or "").strip()
                    if metrics:
                        canvas.add_wrapped(f"Impact: {metrics}", indent=8, bullet="- ")
                    repo = str(proj.get("github_url") or "").strip()
                    live = str(proj.get("live_url") or "").strip()
                    if repo or live:
                        canvas.add_wrapped(
                            " | ".join(p for p in [repo, live] if p),
                            indent=8,
                            size=8.8,
                            rgb="0.32 0.34 0.42",
                        )
                    canvas.y -= 4

        elif section == "experience":
            exp_items = content.get("experience") or []
            if exp_items:
                canvas.add_section_heading("Experience & Internships")
                for exp in exp_items:
                    role = str(exp.get("role") or "").strip()
                    org = str(exp.get("organization") or exp.get("company") or "").strip()
                    duration = str(exp.get("duration") or "").strip()
                    header = " | ".join(p for p in [role, org, duration] if p)
                    if header:
                        canvas.add_line(header, font="F2", spacing=13.5)
                    desc = str(exp.get("description") or "").strip()
                    if desc:
                        canvas.add_wrapped(desc, indent=8, bullet="- ")
                    for b in exp.get("bullets") or []:
                        if str(b).strip():
                            canvas.add_wrapped(str(b).strip(), indent=8, bullet="- ")
                    canvas.y -= 4

        elif section == "certifications":
            certs = content.get("certifications") or []
            if certs:
                canvas.add_section_heading("Certifications")
                for cert in certs:
                    name = str(cert.get("name") or "").strip()
                    issuer = str(cert.get("issuer") or "").strip()
                    line = f"{name} - {issuer}" if (name and issuer) else name
                    if line:
                        canvas.add_wrapped(line, indent=6, bullet="- ")

        elif section == "achievements":
            achs = content.get("achievements") or []
            if achs:
                canvas.add_section_heading("Achievements")
                for ach in achs:
                    if isinstance(ach, dict):
                        title = str(ach.get("title") or "").strip()
                        detail = str(ach.get("detail") or "").strip()
                        line = f"{title}: {detail}" if (title and detail) else (title or detail)
                    else:
                        line = str(ach).strip()
                    if line:
                        canvas.add_wrapped(line, indent=6, bullet="- ")

    return canvas.to_bytes()


def resume_content_to_plain_text(content: dict[str, Any]) -> str:
    """Flattens structured Resume Builder JSON into clean plain text for deterministic JD analysis."""
    parts: list[str] = []
    personal = content.get("personal") or {}
    for k in ("full_name", "headline", "location"):
        if personal.get(k):
            parts.append(str(personal[k]))
    if content.get("summary"):
        parts.append("Summary\n" + str(content["summary"]))
    edu = content.get("education") or []
    if edu:
        parts.append(
            "Education\n"
            + "\n".join(
                f"{e.get('degree', '')} {e.get('branch', '')} {e.get('institution', '')} {e.get('graduation_year', '')} CGPA {e.get('cgpa', '')}"
                for e in edu
            )
        )
    skills = content.get("skills") or []
    if skills:
        parts.append("Skills\n" + ", ".join(str(s) for s in skills))
    projects = content.get("projects") or []
    if projects:
        proj_lines = []
        for p in projects:
            proj_lines.append(
                " ".join(
                    [
                        str(p.get("name") or p.get("title") or ""),
                        " ".join(str(t) for t in (p.get("tech_stack") or [])),
                        str(p.get("description") or p.get("detail") or ""),
                        " ".join(str(h) for h in (p.get("highlights") or p.get("features") or [])),
                        str(p.get("verified_metrics") or ""),
                    ]
                )
            )
        parts.append("Projects\n" + "\n".join(proj_lines))
    exp = content.get("experience") or []
    if exp:
        exp_lines = [
            f"{e.get('role', '')} {e.get('organization', '')} {e.get('description', '')} {' '.join(e.get('bullets') or [])}"
            for e in exp
        ]
        parts.append("Experience\n" + "\n".join(exp_lines))
    certs = content.get("certifications") or []
    if certs:
        parts.append(
            "Certifications\n"
            + "\n".join(f"{c.get('name', '')} {c.get('issuer', '')}" for c in certs)
        )
    achs = content.get("achievements") or []
    if achs:
        ach_lines = [
            f"{a.get('title', '')} {a.get('detail', '')}" if isinstance(a, dict) else str(a)
            for a in achs
        ]
        parts.append("Achievements\n" + "\n".join(ach_lines))
    return "\n\n".join(p for p in parts if p.strip())
