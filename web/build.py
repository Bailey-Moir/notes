#!/usr/bin/env python3
"""Turn the vault into a website.

  site build    write the site to _site/
  site serve    build, then rebuild and reload the browser whenever a file is saved

For each note: pull out the tikzcd diagrams and draw them as SVG, run LaTeXML on the
rest, resolve \\ex and \\exref, then pour the result into web/templates/.
"""
import argparse, hashlib, html, os, re, shutil, subprocess, sys, threading, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

WEB = Path(__file__).resolve().parent
VAULT = WEB.parent
CACHE = WEB / ".cache"
OUT = VAULT / "build/site"
DRAWINGS = CACHE / "drawings"
SITE_TITLE = "Bailey's Notes"

SKIP_DIRS = {"build", "web"}
SIZES = {
    "small": 1,
    "normalsize": 1.5,
    "large": 2,
    "Large": 2.5,
    "LARGE": 2.8,
    "huge": 3,
}
TIKZCD = r"\\begin\{tikzcd\}.*?\\end\{tikzcd\}"
# A displayed formula holding nothing but one diagram (and perhaps a full stop).
DISPLAY = re.compile(
    r"(?:\$\$|\\\[)\s*(?:\\(" + "|".join(SIZES) + r")\b)?\s*(" + TIKZCD +
    r")\s*([.,;]?)\s*(?:\$\$|\\\])", re.S)
INLINE = re.compile(TIKZCD, re.S)


class Note:

    def __init__(self, path):
        self.path = path
        self.src = path.read_text()
        self.key = "".join(
            w.capitalize()
            for w in path.stem.split("-"))  # e.g. split-epic-x -> SplitEpicX
        self.url = path.relative_to(VAULT).with_suffix(".html").as_posix()
        self.link = self.url.removesuffix(".html")
        self.crumbs = [
            c.strip()
            for c in re.split(r"\$\s*>\s*\$", self.command("breadcrumb"))
            if c.strip()
        ]
        self.title = self.command("title") or path.stem
        self.diagrams, self.problems = {}, []

    def command(self, name):
        m = re.search(r"\\" + name + r"\}?\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
                      self.src)
        return m.group(1).strip() if m else ""


def digest(*parts):
    return hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()[:16]


def run(cmd, cwd, env=None):
    return subprocess.run(cmd,
                          cwd=cwd,
                          env=env,
                          stdin=subprocess.DEVNULL,
                          capture_output=True,
                          text=True,
                          errors="replace")


# ---------------------------------------------------------------- diagrams


def extract_diagrams(note):

    def keep(code, size, whole):
        ident = digest(code)
        note.diagrams[ident] = (code, SIZES.get(size, 1))
        return ident, "%\n" * whole.count(
            "\n")  # keep line numbers right in error messages

    def display(m):
        ident, pad = keep(m[2], m[1], m[0])
        return r"\begin{center}\atomicdiagram{%s}%s\end{center}" % (ident,
                                                                    m[3]) + pad

    def inline(m):
        ident, pad = keep(m[0], None, m[0])
        return r"\text{\atomicdiagram{%s}}" % ident + pad

    return INLINE.sub(inline, DISPLAY.sub(display, note.src))


def draw(code):
    """Return (svg, error) for one tikzcd."""
    tex = (WEB / "diagram.tex").read_text().replace("%DIAGRAM%",
                                                    "$" + code + "$")
    work = CACHE / "diagrams" / digest(tex,
                                       (VAULT / "notation.tex").read_text())
    svg = work / "d.svg"
    if not svg.exists():
        work.mkdir(parents=True, exist_ok=True)
        (work / "d.tex").write_text(tex)
        shutil.copy(VAULT / "notation.tex", work)
        log = run(
            ["latex", "-interaction=nonstopmode", "-halt-on-error", "d.tex"],
            work)
        if log.returncode:
            return "", next(
                (l for l in log.stdout.splitlines() if l.startswith("!")),
                "latex failed")
        log = run([
            "dvisvgm", "--no-fonts=1", "--exact-bbox", "--currentcolor",
            "--linkmark=none", "--output=d.tmp", "d.dvi"
        ], work)
        if not (work / "d.tmp").exists():
            return "", "dvisvgm failed: " + log.stderr[-300:]
        (work / "d.tmp").rename(svg)
    text = svg.read_text()
    text = text[text.index("<svg"):].replace("xlink:href=", "href=")
    # Double arrows are a thick line with a white one on top: use the page's own colours.
    text = re.sub(r"(['\"])#(?:fff|ffffff)\1", r"\1var(--paper)\1", text)
    text = re.sub(r"(['\"])#(?:000|000000)\1", r"\1currentColor\1", text)
    # dvisvgm numbers its ids from scratch each time; keep them apart on a shared page.
    return re.sub(r"(\bid=['\"]|url\(#|href=['\"]#)",
                  r"\g<1>" + work.name + "-", text), ""


def diagram_html(note, ident):
    code, scale = note.diagrams[ident]
    svg, error = draw(code)
    if error:
        note.problems.append("diagram: " + error)
        return '<span class="build-error">This diagram did not compile.</span>'

    def em(m):  # 10pt in TeX = 1em on the page
        return '%s="%.3fem"' % (m[1], float(m[2]) / 10 * scale)

    head, rest = svg.split(">", 1)
    head = re.sub(r"\b(width|height)=['\"]([\d.]+)pt['\"]", em, head)
    return '<span class="diagram">' + head + ' role="img" aria-label="Commutative diagram">' + rest + "</span>"


# ---------------------------------------------------------------- LaTeXML & PDFLaTeX


def latexml(note):
    source = extract_diagrams(note)
    note.work = work = CACHE / "notes" / digest(
        note.url, source, (WEB / "atomic.cls.ltxml").read_text(),
        (VAULT / "notation.tex").read_text(), shutil.which("latexml"))
    page, log = work / "note.html", work / "log"
    if not page.exists():
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        (work / note.path.name).write_text(source)
        paths = [
            f"--path={p}" for p in (WEB, VAULT, note.path.parent)
            if p.is_dir()
        ]
        # generate
        a = run(["latexml", *paths, "--dest=note.xml", note.path.name], work)
        # post-processing
        b = run([
            "latexmlpost", "--format=html5", "--pmml", "--novalidate",
            "--nodefaultresources", "--dest=note.html", "note.xml"
        ], work)
        log.write_text(a.stderr + b.stderr)
    lines = [l.strip() for l in log.read_text().splitlines()]
    note.problems += [
        l for l in lines if re.match(r"(Error|Fatal):|Warning:missing_file", l)
    ]
    if not page.exists():
        note.problems.append("LaTeXML produced no page: " +
                             " / ".join(lines[1:3]))
        note.labels, note.body = {}, BeautifulSoup(
            '<p class="build-error">This note did not compile.</p>',
            "html5lib").body
        return

    # \label -> (id on the page, printed number)
    note.labels = {"note": ("", note.title)}
    for el in ElementTree.parse(work / "note.xml").iter():
        ident = el.get("{http://www.w3.org/XML/1998/namespace}id")
        for label in (el.get("labels") or "").split():
            tag = next((t for t in el.iterfind("{*}tags/{*}tag")
                        if t.get("role") == "refnum"), None)
            note.labels[label.removeprefix("LABEL:")] = (ident, "".join(
                tag.itertext()) if tag is not None else "")

    note.body = BeautifulSoup(page.read_text(), "html5lib").find("article")


def pdflatex(note):
    drawings = [
        png.stat().st_mtime for png in sorted(DRAWINGS.glob("*.png"))
        if png.stem in note.src
    ]
    note.pdf_work = work = CACHE / "pdfs" / digest(
        *drawings, note.url, note.src, (VAULT / "atomic.cls").read_text(),
        (VAULT / "notation.tex").read_text(), shutil.which("pdflatex"))
    page, log = work / "note.pdf", work / "note.log"
    if not page.exists():
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        (work / note.path.name).write_text(note.src)
        folders = [str(p) for p in (VAULT, note.path.parent, "")]
        # generate
        for _ in range(2):  # first build, then references
            run([
                "pdflatex", "-interaction=nonstopmode", "-jobname=note",
                note.path.name
            ], work, {
                **os.environ, "TEXINPUTS": ":".join(folders)
            })
    lines = log.read_text(
        errors="replace").splitlines() if log.exists() else []
    note.problems += [
        l for l in lines if re.match(r"(Error|Fatal):|Warning:missing_file", l)
    ]

    if not page.exists():
        note.problems.append("PDFLaTeX produced no page: " +
                             " / ".join(lines[1:3]))


def excali(in_file):
    dest = DRAWINGS / f"{in_file.stem}.png"
    if dest.exists() and dest.stat().st_mtime > in_file.stat().st_mtime:
        return
    DRAWINGS.mkdir(parents=True, exist_ok=True)
    dest.unlink(missing_ok=True)

    res = run([
        "excalidraw", "render", "--transparent", "--padding", "0", "--scale",
        "16", in_file, "--out", dest
    ], DRAWINGS)

    if not dest.exists():
        print(f"{in_file.name}: {res.stderr.strip()}")


# ---------------------------------------------------------------- tidy and link


def tidy(note):
    body, soup = note.body, BeautifulSoup("", "html5lib")
    title = body.find("h1")
    if title:
        note.title_html = title.decode_contents().strip()
        title.decompose()
    else:
        note.title_html = html.escape(note.title)

    # The \phantom{} line that proofs opening with an align need on paper.
    for el in body.select(".ltx_phantom"):
        p = el.find_parent("p")
        el.decompose()
        if p and not p.get_text(strip=True) and not p.find(True):
            p.decompose()
    for h in body.select("h6"):
        h.name = "p"
    for li in body.select("ul.ltx_itemize > li, ol.ltx_enumerate > li"):
        li.attrs.pop("style", None)
        if li.find(class_="ltx_tag"):
            li.find(class_="ltx_tag").decompose()

    # Foldable Proofs
    for el in body.select("div.ltx_theorem_proof"):
        title = el.select_one("p.ltx_title_theorem")
        # name := tag name
        title.name = "summary"
        el.name = "details"

    # Footnotes: a numbered mark in the text, the note itself at the foot of the page.
    note.footnotes = []
    seen_marks = set()
    for el in body.select(".ltx_role_footnote"):
        mark = el.find(class_="ltx_note_mark").get_text(strip=True)
        content = el.find(class_="ltx_note_content")
        for junk in content.select(".ltx_note_mark, .ltx_tag_note"):
            junk.decompose()
        if mark not in seen_marks:
            seen_marks.add(mark)
            note.footnotes.append((mark, content))
        content.extract()
        ident = el.get("id")
        el.clear()
        el.name, el.attrs = "sup", {
            "class": "fnmark",
            "id": ident or f"fnref{mark}"
        }
        a = soup.new_tag("a", href=f"#fn{mark}")
        a.string = mark
        el.append(a)
    for a in body.select('a[href^="#"]'):
        a.attrs.pop("title", None)
        if a["href"].startswith("#footnote"):  # \\footref
            a["href"] = a["href"].replace("#footnote", "#fn")
            a.wrap(soup.new_tag("sup", attrs={"class": "fnmark"}))

    # \\overline: a bar that stretches over its argument, not a fixed-width macron.
    for mo in body.select("mover > mo:last-child"):
        if mo.get_text() == "\u00af":
            mo.string, mo["stretchy"] = "\u203e", "true"

    # LaTeXML calls every note's images x1, x2, ...; put the note's name in front.
    for img in body.select("img[src]"):
        if (note.work / img["src"]).is_file():
            img["src"], img["alt"] = f"{note.path.stem}-{img['src']}", ""

    # Displayed maths gets a box of its own, so a wide formula scrolls instead of the page.
    for table in body.select(".ltx_eqn_table"):
        table.wrap(soup.new_tag("div", attrs={"class": "display"}))


def link(site, note, root):
    """Fill in \\ex, \\exref and diagrams; root is the way back up to the site root."""
    root_url = "../" * note.url.count("/")
    for a in root.find_all("a", href=re.compile("^diagram:")):
        svg = BeautifulSoup(diagram_html(note, a["href"].split(":")[1]),
                            "html5lib").body
        formula = a.find_parent("mtext")
        a.replace_with(*list(svg.contents))
        if formula and formula.find(
                "svg"):  # inside a formula: centre it on the maths axis
            height = float(formula.find("svg")["height"].removesuffix("em"))
            formula.wrap(
                BeautifulSoup("", "html5lib").new_tag(
                    "mpadded",
                    attrs={
                        "height": f"{height / 2 + .25:.3f}em",
                        "depth": f"{height / 2 - .25:.3f}em",
                        "voffset": f"{.25 - height / 2:.3f}em"
                    }))

    for a in root.find_all("a", href=re.compile("^drawing:")):
        name = unquote(a["href"]).removeprefix("drawing:")
        png = DRAWINGS / f"{name}.png"
        if not png.exists():
            note.problems.append(f"no drawing called '{name}'")
            continue
        width = int.from_bytes(
            png.read_bytes()[16:20])  # from the PNG's header
        a.name, a.string = "img", ""
        a.attrs = {
            "class": "drawing",
            "src": f"{root_url}drawings/{quote(name)}.png",
            "width": width // 8,  # exported at 4 times its size
            "alt": name.replace("-", " ")
        }

    for a in root.find_all("a", href=re.compile("^note(ref)?:")):
        kind, _, target = unquote(a["href"]).partition(":")
        name, _, label = target.partition("/")
        name = re.sub(r"\s", "", name)
        a.attrs.pop("title", None)
        other = site.by_key.get(name)
        if not other:
            site.missing[name].add(note)
            a.name, a.attrs = ("g" if a.find_parent("svg") else "span"), {
                "class": "unwritten"
            }
            continue
        ident, number = other.labels.get(label, ("", "?"))
        if label not in other.labels and other.labels:
            note.problems.append(f"no label '{label}' in {other.path.name}")
        if other is not note:
            other.backlinks.add(note)
        a["href"] = root_url + other.link + (f"#{ident}" if ident else "")
        a["class"] = "note"
        if kind == "noteref":
            a.string = number


# ---------------------------------------------------------------- the site


class Site:

    def __init__(self):
        files = sorted(
            p for p in VAULT.rglob("*.tex")
            if not any(ancestors in SKIP_DIRS or ancestors.startswith(".")
                       for ancestors in p.relative_to(VAULT).parts[:-1]))
        self.excalidraw_files = sorted(
            (VAULT / "resources").rglob("*.excalidraw"))
        self.notes = [
            n for n in map(Note, files) if r"\documentclass{atomic}" in n.src
        ]
        self.by_key, self.missing = {}, defaultdict(set)
        for n in self.notes:
            if n.key in self.by_key:
                n.problems.append(
                    f"same file name as {self.by_key[n.key].path.relative_to(VAULT)}"
                )
            self.by_key[n.key] = n
            n.backlinks = set()

    def tree(self):
        """ Build file tree. Nested {"notes": [...], "groups": {name: tree}} following each note's \\breadcrumb."""
        root = {"notes": [], "groups": {}}
        for n in self.notes:
            node = root
            for c in n.crumbs:
                node = node["groups"].setdefault(c, {
                    "notes": [],
                    "groups": {}
                })
            node["notes"].append(n)
        return root

    def build(self, live=False):
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            list(pool.map(excali, self.excalidraw_files))
            list(pool.map(latexml, self.notes))
            self.write_pdf_links()
            list(pool.map(pdflatex, self.notes))
            codes = {
                code
                for n in self.notes
                for code, _ in n.diagrams.values()
            }
            list(pool.map(draw, codes))
        for n in self.notes:
            tidy(n)
            link(self, n, n.body)
            for _, content in n.footnotes:
                link(self, n, content)

        env = Environment(loader=FileSystemLoader(WEB / "templates"),
                          autoescape=True,
                          trim_blocks=True,
                          lstrip_blocks=True)
        shared = dict(site_title=SITE_TITLE,
                      tree=self.tree(),
                      notes=self.notes,
                      live=live,
                      missing=sorted(self.missing.items(),
                                     key=lambda kv: (-len(kv[1]), kv[0])))
        written = set()

        def write(url, template, **data):
            dest = OUT / url
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                env.get_template(template).render(root="../" * url.count("/"),
                                                  url=url,
                                                  **shared,
                                                  **data))
            written.add(dest)

        def copy(src, dest):
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            written.add(dest)

        for n in self.notes:
            write(n.url,
                  "note.html",
                  note=n,
                  body=n.body.decode_contents(),
                  footnotes=[(m, c.decode_contents().strip())
                             for m, c in n.footnotes],
                  backlinks=sorted(n.backlinks, key=lambda b: b.title))

            pdf = n.pdf_work / "note.pdf"
            if pdf.exists():
                copy(pdf, (OUT / n.url).parent / f"{n.path.stem}.pdf")

            for image in n.work.glob("*"):
                if image.suffix in {".png", ".jpg", ".jpeg", ".gif", ".svg"}:
                    copy(image,
                         (OUT / n.url).parent / f"{n.path.stem}-{image.name}")

        write("index.html", "index.html")

        for drawing in self.excalidraw_files:
            png = DRAWINGS / f"{drawing.stem}.png"
            if png.exists():
                copy(png, OUT / "drawings" / png.name)

        for f in (WEB / "static").rglob("*"):
            if not f.is_file():
                continue

            if f.suffix == ".scss":
                dest = OUT / "static" / f.relative_to(
                    WEB / "static").with_suffix(".css")
                dest.parent.mkdir(parents=True, exist_ok=True)
                run([
                    "sass", "--no-source-map", "--style=expanded",
                    str(f),
                    str(dest)
                ], WEB / ".cache")
                written.add(dest)
                continue

            copy(f, OUT / "static" / f.relative_to(WEB / "static"))

        fonts = Path(os.environ.get("SITE_FONTS", "/nonexistent"))
        for name in ("NewCMMath-Regular.otf", "InterVariable.ttf",
                     "InterVariable-Italic.ttf"):
            for f in fonts.rglob(name.replace("[", "[[]")):
                copy(f, OUT / "static/fonts" / name.replace("[wght]", ""))
        for old in OUT.rglob("*"):  # pages whose note was renamed or removed
            if old.is_file() and old not in written:
                old.unlink()

    def write_pdf_links(self):
        """Tell atomic.cls the web address and printed number of every label."""
        lines = ["% Written by the site build. Changes here are overwritten."]
        for note in self.notes:
            for label, (html_id, number) in note.labels.items():
                address = quote(note.link)
                if html_id:
                    address = address + "#" + html_id
                # A bare % or # would confuse TeX.
                address = address.replace("%", r"\%").replace("#", r"\#")
                if label == "note":
                    number = ""
                lines.append(r"\notelink{%s}{%s}{%s}{%s}" %
                             (note.key, label, address, number))
        (WEB / "note-links.sty").write_text("\n".join(lines) + "\n")

    def report(self):
        for n in self.notes:
            for p in dict.fromkeys(n.problems):
                print(f"  {n.path.relative_to(VAULT)}: {p}")
        bad = sum(bool(n.problems) for n in self.notes)
        print(
            f"{len(self.notes)} notes, {bad} with errors, {len(self.missing)} linked but not written yet"
        )
        return bad


def snapshot():
    files = [
        *(VAULT / "resources").rglob("*.excalidraw"), *VAULT.rglob("*.tex"),
        WEB / "atomic.cls.ltxml", VAULT / "atomic.cls",
        *(WEB / "templates").rglob("*"), *(WEB / "static").rglob("*")
    ]
    state = {}
    for f in files:
        if CACHE in f.parents:
            continue
        try:
            state[f] = f.stat().st_mtime_ns
        except FileNotFoundError:  # an editor swapping the file in
            pass
    return state


def serve(port):
    version = [str(time.time())]

    class Handler(SimpleHTTPRequestHandler):

        def do_GET(self):
            if self.path != "/__version":
                return super().do_GET()
            data = version[0].encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def translate_path(self, path):
            """Find the file for an address: /topology/interiors is interiors.html."""
            file = super().translate_path(path)
            if not os.path.exists(file) and os.path.exists(file + ".html"):
                return file + ".html"
            return file

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port),
                                 partial(Handler, directory=str(OUT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen = None
    while True:
        now = snapshot()
        if now != seen:
            seen, start = now, time.time()
            try:
                site = Site()
                site.build(live=True)
                site.report()
                print(
                    f"built in {time.time() - start:.1f}s, http://localhost:{port}",
                    flush=True)
                version[0] = str(time.time())
            except Exception as e:  # e.g. a template typo: say so and keep watching
                print(f"build failed: {type(e).__name__}: {e}", flush=True)
        time.sleep(.4)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="site",
                                 description="Build the notes as a website.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="write the site to _site/")
    s = sub.add_parser("serve",
                       help="build, watch for saves, reload the browser")
    s.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    if args.cmd == "serve":
        try:
            serve(args.port)
        except KeyboardInterrupt:
            pass
    else:
        site = Site()
        site.build()
        sys.exit(1 if site.report() else 0)
