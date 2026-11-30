"""
Transforme un livrable Markdown du pack de soutenance MITRUN en PDF mis en page.

    python docs/soutenance/_outils/build_pdf.py docs/soutenance/01_Rapport_de_projet_MITRUN.md

- Lit l'en-tête (titre, auteur, établissement…) pour composer la page de garde.
- Convertit le Markdown (titres, listes, tableaux, encadrés [!NOTE], code, blocs HTML).
- Imprime avec Google Chrome (ou Microsoft Edge) sans interface, en deux passes :
  la première sert à relever la page de chaque titre pour remplir le sommaire.

Aucune dépendance en dehors de Python et d'un navigateur Chromium installé.
"""
from __future__ import annotations

import base64
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # racine du projet MITRUN
STYLE = HERE / "rapport.css"
LOGO = ROOT / "static" / "img" / "logo-mitrun.png"
COVER_PHOTO = ROOT / "static" / "img" / "photos" / "piste.jpg"

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "chromium-browser", "msedge",
]


# --------------------------------------------------------------------------- Markdown

def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def split_front_matter(text: str) -> tuple[dict, str]:
    meta = {}
    if text.startswith("---\n"):
        head, _, text = text[4:].partition("\n---\n")
        for line in head.splitlines():
            key, _, value = line.partition(":")
            if key.strip():
                meta[key.strip()] = value.strip()
    return meta, text


def inline(text: str) -> str:
    """Mise en forme dans une ligne : code, gras, italique, liens."""
    codes: list[str] = []

    def keep_code(match):
        codes.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


CALLOUTS = {"NOTE": "Note", "TIP": "À retenir", "IMPORTANT": "Important", "WARNING": "Attention"}


IMAGE_LINE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")


class Renderer:
    def __init__(self, base: Path | None = None, build: Path | None = None, label: str = "Chapitre"):
        self.base, self.build, self.label = base, build, label
        self.figures = 0
        self.headings: list[tuple[int, str, str, str]] = []  # niveau, numéro, titre, id
        self.chapter = 0
        self.section = 0
        self.in_annex = False

    def heading(self, level: int, raw: str) -> str:
        unnumbered = "{.unnumbered}" in raw
        title = raw.replace("{.unnumbered}", "").strip()
        number = ""
        if level == 1:
            self.in_annex = title.lower().startswith("annexe")
            if self.in_annex:
                unnumbered = True
            if not unnumbered:
                self.chapter += 1
                number = str(self.chapter)
            self.section = 0
        elif level == 2 and not unnumbered and self.chapter and not self.in_annex:
            self.section += 1
            number = f"{self.chapter}.{self.section}"
        anchor = f"h-{len(self.headings) + 1}"
        if level <= 2:
            self.headings.append((level, number, title, anchor))
        if level == 1:
            label = f"{self.label} {int(number):02d}" if number else "Compléments"
            return (
                f'<header class="chapter" id="{anchor}"><span class="chapter__label">{label}</span>'
                f'<h1>{inline(title)}</h1></header>'
            )
        num = f'<span class="num">{number}</span>' if number else ""
        cls = ' class="unnumbered"' if unnumbered else ""
        return f'<h{level} id="{anchor}"{cls}>{num}{inline(title)}</h{level}>'

    def image(self, caption: str, src: str) -> str:
        """Capture d'écran : copie allégée (JPEG 1600 px) et légende numérotée."""
        path = (self.base / src).resolve()
        url = path.as_uri()
        if self.build is not None and path.exists():
            from PIL import Image

            target = self.build / "img" / path.name
            target.parent.mkdir(exist_ok=True)
            if not target.exists() or target.stat().st_mtime < path.stat().st_mtime:
                image = Image.open(path).convert("RGB")
                if image.width > 1600:
                    image = image.resize((1600, round(image.height * 1600 / image.width)), Image.LANCZOS)
                image.save(target, "JPEG", quality=82, optimize=True)
            url = target.as_uri()
        self.figures += 1
        mobile = " shot--mobile" if "mobile" in path.name else ""
        return (
            f'<figure class="shot{mobile}"><img src="{url}" alt="{html.escape(caption)}">'
            f'<figcaption><b>Figure {self.figures}</b> {inline(caption)}</figcaption></figure>'
        )

    def table(self, rows: list[str]) -> str:
        def cells(row):
            row = row.strip()
            if row.startswith("|"):
                row = row[1:]
            if row.endswith("|"):
                row = row[:-1]
            # « \| » est une barre verticale écrite dans une cellule, pas un séparateur.
            return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", row)]

        head, spec, *body = rows
        aligns = []
        for c in cells(spec):
            aligns.append("center" if c.startswith(":") and c.endswith(":") else "right" if c.endswith(":") else "")
        def td(tag, value, i):
            a = f' class="a-{aligns[i]}"' if i < len(aligns) and aligns[i] else ""
            return f"<{tag}{a}>{inline(value)}</{tag}>"
        out = ["<table>"]
        head_cells = cells(head)
        if any(head_cells):
            out.append("<thead><tr>" + "".join(td("th", c, i) for i, c in enumerate(head_cells)) + "</tr></thead>")
        out.append("<tbody>")
        for row in body:
            values = cells(row)
            total = ' class="total"' if values and values[0].strip("* ").lower() == "total" else ""
            out.append(f"<tr{total}>" + "".join(td("td", c, i) for i, c in enumerate(values)) + "</tr>")
        out.append("</tbody></table>")
        return "".join(out)

    def render(self, text: str) -> str:
        lines = text.splitlines()
        out: list[str] = []
        para: list[str] = []
        i = 0

        def flush():
            if para:
                out.append(f"<p>{inline(' '.join(para))}</p>")
                para.clear()

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            if not stripped:
                flush(); i += 1; continue
            if "page-break-after" in stripped:
                flush(); out.append('<div class="page-break"></div>'); i += 1; continue
            if stripped == "<!-- toc -->":
                flush(); out.append("<!--TOC-->"); i += 1; continue
            if stripped.startswith("<!--"):
                flush(); i += 1; continue
            if stripped.startswith("```mermaid"):
                flush()
                block = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    block.append(lines[i]); i += 1
                code = chr(10).join(block)
                out.append(f'<figure class="diagram"><pre class="mermaid">{html.escape(code)}</pre></figure>')
                i += 1; continue
            if stripped.startswith("```"):
                flush()
                block = []
                i += 1
                while i < len(lines) and not lines[i].strip().startswith("```"):
                    block.append(lines[i]); i += 1
                out.append(f"<pre><code>{html.escape(chr(10).join(block))}</code></pre>")
                i += 1; continue
            m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
            if m:
                flush(); out.append(self.heading(len(m.group(1)), m.group(2))); i += 1; continue
            if IMAGE_LINE.match(stripped):
                flush()
                figures = []
                while i < len(lines) and IMAGE_LINE.match(lines[i].strip()):
                    m = IMAGE_LINE.match(lines[i].strip())
                    figures.append(self.image(m.group(1), m.group(2))); i += 1
                if len(figures) > 1:
                    out.append(f'<div class="shots shots--{len(figures)}">' + "".join(figures) + "</div>")
                else:
                    out.append(figures[0])
                continue
            if stripped.startswith("<"):
                flush()
                block = []
                while i < len(lines) and lines[i].strip():
                    block.append(lines[i]); i += 1
                out.append("\n".join(block)); continue
            if stripped.startswith("|"):
                flush()
                rows = []
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(lines[i]); i += 1
                out.append(self.table(rows)); continue
            if stripped.startswith(">"):
                flush()
                quote = []
                while i < len(lines) and lines[i].strip().startswith(">"):
                    quote.append(lines[i].strip()[1:].strip()); i += 1
                kind = None
                km = re.match(r"^\[!(\w+)\]$", quote[0]) if quote else None
                if km:
                    kind = km.group(1).upper(); quote = quote[1:]
                body = inline(" ".join(quote))
                if kind:
                    out.append(
                        f'<aside class="callout callout--{kind.lower()}"><span class="callout__label">'
                        f'{CALLOUTS.get(kind, kind.title())}</span><p>{body}</p></aside>'
                    )
                else:
                    out.append(f"<blockquote><p>{body}</p></blockquote>")
                continue
            if re.match(r"^(-|\d+\.)\s+", stripped):
                flush()
                ordered = bool(re.match(r"^\d+\.", stripped))
                items = []
                while i < len(lines) and re.match(r"^(-|\d+\.)\s+", lines[i].strip()):
                    items.append(re.sub(r"^(-|\d+\.)\s+", "", lines[i].strip())); i += 1
                tag = "ol" if ordered else "ul"
                out.append(f"<{tag}>" + "".join(f"<li>{inline(it)}</li>" for it in items) + f"</{tag}>")
                continue
            para.append(stripped); i += 1
        flush()
        return "\n".join(out)


# --------------------------------------------------------------------------- Page de garde

def cover_photo(name: str = "") -> str:
    """
    Photo de couverture préparée d'avance : noir et blanc, assombrie, fondue vers le noir en bas.
    Tout est « cuit » dans l'image (aucune transparence ni filtre CSS) : certains lecteurs PDF
    et imprimantes rendent mal les filtres et dégradés transparents (teinte rose).
    """
    source = COVER_PHOTO.with_name(name) if name else COVER_PHOTO
    if not source.exists():
        return ""
    import io

    from PIL import Image, ImageEnhance, ImageOps

    width, height = 1240, 1754  # A4 à 150 points par pouce
    photo = ImageOps.fit(Image.open(source).convert("L"), (width, height), centering=(0.5, 0.35))
    photo = ImageEnhance.Contrast(photo).enhance(1.05)
    photo = ImageEnhance.Brightness(photo).enhance(0.5).convert("RGB")
    stops = [(0.0, 0.55), (0.28, 0.15), (0.58, 0.82), (0.76, 1.0), (1.0, 1.0)]

    def shade(t: float) -> int:
        for (t0, a0), (t1, a1) in zip(stops, stops[1:]):
            if t <= t1:
                return round(255 * (a0 + (a1 - a0) * (t - t0) / (t1 - t0)))
        return 255

    mask = Image.new("L", (1, height))
    mask.putdata([shade(y / (height - 1)) for y in range(height)])
    black = Image.new("RGB", (width, height), (5, 5, 5))
    final = Image.composite(black, photo, mask.resize((width, height)))
    buffer = io.BytesIO()
    final.save(buffer, "JPEG", quality=86, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def cover(meta: dict) -> str:
    photo = cover_photo(meta.get("photo", ""))
    logo = data_uri(LOGO, "image/png") if LOGO.exists() else ""
    rows = [
        ("Présenté par", meta.get("auteur", "")),
        ("Établissement", meta.get("etablissement", "")),
        ("Formation", meta.get("formation", "")),
        ("Promotion", meta.get("promotion", "")),
        ("Encadreur", meta.get("encadreur", "")),
        ("Soutenance", meta.get("date", "")),
    ]
    infos = "".join(
        f'<div class="cover__info"><span>{html.escape(k)}</span><strong>{html.escape(v)}</strong></div>'
        for k, v in rows if v
    )
    return f"""
<section class="cover">
  <img class="cover__photo" src="{photo}" alt="">
  <div class="cover__top">
    <div class="cover__brand"><img src="{logo}" alt=""><span>MITRUN<i>.</i></span></div>
    <span class="cover__tag">[ {html.escape(meta.get('document', 'Document'))} ]</span>
  </div>
  <div class="cover__title">
    <h1 class="cover__h1"><span>Creative</span><span>Sport</span><span class="cover__outline">Ecosystem<i>.</i></span></h1>
    <p class="cover__doc">{html.escape(meta.get('document', ''))}</p>
    <p class="cover__sub">{html.escape(meta.get('sous_titre', ''))}</p>
  </div>
  <div class="cover__infos">{infos}</div>
  <div class="cover__foot"><span>{html.escape(meta.get('mention', 'Rapport présenté en vue de la soutenance de fin de formation'))}</span><span>{html.escape(meta.get('date', ''))}</span></div>
</section>
"""


def toc(headings, pages: dict[str, int] | None) -> str:
    rows = []
    for level, number, title, anchor in headings:
        if title.lower().startswith("sommaire"):
            continue
        page = str(pages.get(anchor, "")) if pages else "00"
        num = f'<span class="toc__num">{number}</span>' if number else '<span class="toc__num"></span>'
        rows.append(
            f'<a class="toc__row toc__row--{level}" href="#{anchor}">{num}'
            f'<span class="toc__title">{inline(title)}</span><span class="toc__dots"></span>'
            f'<span class="toc__page">{page}</span></a>'
        )
    return f'<nav class="toc">{"".join(rows)}</nav>'


MERMAID = """
<script src="https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"></script>
<script>
  mermaid.initialize({
    startOnLoad: false, theme: "base", securityLevel: "strict",
    fontFamily: "Archivo, Segoe UI, Arial, sans-serif",
    themeVariables: {
      fontSize: "13px", primaryColor: "#f2ffde", primaryBorderColor: "#3f6000", primaryTextColor: "#15170f",
      secondaryColor: "#f5f6f1", tertiaryColor: "#ffffff", lineColor: "#3a3d36", textColor: "#15170f",
      actorBkg: "#f2ffde", actorTextColor: "#15170f", actorBorder: "#3f6000", actorLineColor: "#8a8f84", signalColor: "#15170f",
      noteBkgColor: "#fff5e0", noteBorderColor: "#c27c00", activationBkgColor: "#b8ff4f",
      clusterBkg: "#fafbf7", clusterBorder: "#c9cdc2"
    },
    er: { useMaxWidth: true, layoutDirection: "LR" },
    flowchart: { useMaxWidth: true, curve: "basis" },
    sequence: { useMaxWidth: true, mirrorActors: false, showSequenceNumbers: true }
  });
  window.addEventListener("load", () => mermaid.run().then(() => document.body.dataset.diagrams = "ok"));
</script>"""


def document(meta: dict, body_html: str, toc_html: str) -> str:
    css = STYLE.read_text(encoding="utf-8").replace("__FOOTER__", meta.get("pied", "MITRUN").replace('"', "'"))
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<title>{html.escape(meta.get('document', 'MITRUN'))} · MITRUN</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:ital,wdth,wght@0,62..125,100..900;1,62..125,100..900&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{css}</style>{MERMAID if 'class="mermaid"' in body_html else ""}</head>
<body>{cover(meta)}<main class="content">{body_html.replace('<!--TOC-->', toc_html)}</main></body></html>"""


# --------------------------------------------------------------------------- Impression

def find_browser() -> str:
    for candidate in BROWSERS:
        if Path(candidate).exists() or shutil.which(candidate):
            return candidate
    sys.exit("Aucun navigateur Chrome / Edge trouvé pour imprimer le PDF.")


def print_pdf(browser: str, html_path: Path, pdf_path: Path) -> None:
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run(
            [
                browser, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                f"--user-data-dir={profile}", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                "--run-all-compositor-stages-before-draw", "--virtual-time-budget=15000",
                f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri(),
            ],
            check=True, capture_output=True, timeout=180,
        )


def heading_pages(pdf: bytes) -> dict[str, int]:
    """Page de chaque titre, lue dans les destinations nommées du PDF produit par Chrome."""
    objects = {int(m.group(1)): m.group(2) for m in re.finditer(rb"(\d+) 0 obj(.*?)endobj", pdf, re.S)}
    root_ref = re.search(rb"/Root (\d+) 0 R", pdf)
    if not root_ref:
        return {}
    catalog = objects.get(int(root_ref.group(1)), b"")
    pages_ref = re.search(rb"/Pages (\d+) 0 R", catalog)
    order: list[int] = []

    def walk(num: int):
        obj = objects.get(num, b"")
        kids = re.search(rb"/Kids\s*\[([^\]]*)\]", obj)
        if b"/Type /Pages" in obj and kids:
            for ref in re.findall(rb"(\d+) 0 R", kids.group(1)):
                walk(int(ref))
        else:
            order.append(num)

    if pages_ref:
        walk(int(pages_ref.group(1)))
    index = {num: i + 1 for i, num in enumerate(order)}
    dests_obj = b""
    dests_ref = re.search(rb"/Dests (\d+) 0 R", catalog)
    if dests_ref:
        dests_obj = objects.get(int(dests_ref.group(1)), b"")
    else:
        inline_dests = re.search(rb"/Dests\s*<<(.*?)>>", catalog, re.S)
        dests_obj = inline_dests.group(1) if inline_dests else b""
    found = {}
    for name, page in re.findall(rb"/(h-\d+)\s*\[\s*(\d+) 0 R", dests_obj):
        if int(page) in index:
            found[name.decode()] = index[int(page)]
    return found


def main(source: str) -> None:
    md_path = Path(source).resolve()
    meta, text = split_front_matter(md_path.read_text(encoding="utf-8"))
    text = re.sub(r"<!-- cover:start -->.*?<!-- cover:end -->\s*(<div[^>]*page-break[^>]*></div>)?", "", text, flags=re.S)
    build = md_path.parent / "_build"
    build.mkdir(exist_ok=True)
    renderer = Renderer(md_path.parent, build, meta.get("chapitre", "Chapitre"))
    body = renderer.render(text)
    html_path = build / f"{md_path.stem}.html"
    pdf_path = md_path.with_suffix(".pdf")
    browser = find_browser()

    html_path.write_text(document(meta, body, toc(renderer.headings, None)), encoding="utf-8")
    print_pdf(browser, html_path, pdf_path)
    pages = heading_pages(pdf_path.read_bytes())
    if not pages:
        print("Attention : numéros de page du sommaire introuvables ; sommaire sans numéros.")
    html_path.write_text(document(meta, body, toc(renderer.headings, pages)), encoding="utf-8")
    print_pdf(browser, html_path, pdf_path)
    print(f"PDF : {pdf_path}  ({len(pages)} titres repérés)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
