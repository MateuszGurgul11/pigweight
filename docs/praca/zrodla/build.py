"""Składa pracę inżynierską z plików src/*.md do PDF (weasyprint) i DOCX (python-docx)."""
import html, re, sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
SRC, FIG = HERE / "src", HERE / "fig"
REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])

META = dict(
    uczelnia="[Nazwa uczelni]", wydzial="[Nazwa wydziału]", kierunek="[Kierunek studiów]",
    autor="Mateusz Gurgul", album="[nr albumu]",
    tytul="Przenośne urządzenie do bezdotykowego szacowania masy świń z wykorzystaniem kamery stereowizyjnej i sieci neuronowej",
    tytul_en="Portable device for contactless pig weight estimation using a stereo camera and a neural network",
    promotor="[tytuł, imię i nazwisko promotora]", miejsce="[Miejscowość]", rok="2026",
)

# ───────────────────────── parser ─────────────────────────
def parse():
    """Zwraca listę bloków (typ, dane) z numeracją rozdziałów, rysunków, tabel, listingów."""
    blocks, ch, sec, sub = [], 0, 0, 0
    cnt = dict(fig=0, tab=0, lst=0, eq=0)
    chap_label = ""
    for f in sorted(SRC.glob("*.md")):
        lines = f.read_text(encoding="utf-8").split("\n")
        i = 0
        para = []
        def flush():
            if para:
                blocks.append(("p", " ".join(para))); para.clear()
        while i < len(lines):
            ln = lines[i]
            s = ln.strip()
            if s.startswith("@abstract-"):
                flush(); lang = s.split("-")[1]; body = []
                i += 1
                while lines[i].strip() != "@end":
                    body.append(lines[i]); i += 1
                blocks.append(("abstract", lang, [b for b in "\n".join(body).split("\n\n") if b.strip()]))
            elif s.startswith("# "):
                flush(); title = s[2:]
                numbered = f.name[:2].isdigit() and int(f.name[:2]) < 90
                if numbered:
                    ch += 1; sec = sub = 0; chap_label = str(ch)
                    for k in cnt: cnt[k] = 0
                    blocks.append(("h1", f"{ch}. {title}", title))
                else:
                    m = re.match(r"Załącznik ([A-Z])", title); chap_label = m.group(1) if m else ""
                    for k in cnt: cnt[k] = 0
                    blocks.append(("h1", title, title))
            elif s.startswith("## "):
                flush(); title = s[3:]
                if chap_label.isdigit():
                    sec += 1; sub = 0; blocks.append(("h2", f"{ch}.{sec}. {title}"))
                else:
                    blocks.append(("h2", title))
            elif s.startswith("### "):
                flush(); sub += 1; blocks.append(("h3", f"{ch}.{sec}.{sub}. {s[4:]}"))
            elif s.startswith("@fig "):
                flush(); fn, cap, size = [x.strip() for x in s[5:].split("|")]
                cnt["fig"] += 1; blocks.append(("fig", fn, f"Rys. {chap_label}.{cnt['fig']}. {cap}", size))
            elif s.startswith("@tab "):
                flush(); cap = s[5:]; rows = []
                i += 1
                while i < len(lines) and lines[i].strip().startswith("|"):
                    cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                    if not all(re.fullmatch(r"-+", c) for c in cells): rows.append(cells)
                    i += 1
                cnt["tab"] += 1; blocks.append(("tab", f"Tabela {chap_label}.{cnt['tab']}. {cap}", rows)); continue
            elif s.startswith("@code "):
                flush(); lang, cap = [x.strip() for x in s[6:].split("|")]; body = []
                i += 1
                while lines[i].strip() != "@end":
                    body.append(lines[i]); i += 1
                cnt["lst"] += 1; blocks.append(("code", f"Listing {chap_label}.{cnt['lst']}. {cap}", body))
            elif s.startswith("@include "):
                flush(); spec, cap = [x.strip() for x in s[9:].split("|")]
                fn, a, b = spec.split(); body = (REPO / fn).read_text(encoding="utf-8").split("\n")[int(a) - 1:int(b)]
                while body and not body[-1].strip(): body.pop()
                cnt["lst"] += 1; blocks.append(("code", f"Listing {chap_label}.{cnt['lst']}. {cap} ({fn}, wiersze {a}–{b})", body))
            elif s.startswith("@eq "):
                flush(); cnt["eq"] += 1; blocks.append(("eq", s[4:], f"({chap_label}.{cnt['eq']})"))
            elif s.startswith("@bib"):
                flush(); items = []
                i += 1
                while lines[i].strip() != "@end":
                    if lines[i].strip(): items.append(lines[i].strip())
                    i += 1
                blocks.append(("bib", items))
            elif re.match(r"^- ", s):
                flush(); items = []
                while i < len(lines) and re.match(r"^- ", lines[i].strip()):
                    items.append(lines[i].strip()[2:]); i += 1
                blocks.append(("ul", items)); continue
            elif re.match(r"^\d+\. ", s):
                flush(); items = []
                while i < len(lines) and re.match(r"^\d+\. ", lines[i].strip()):
                    items.append(re.sub(r"^\d+\. ", "", lines[i].strip())); i += 1
                blocks.append(("ol", items)); continue
            elif not s:
                flush()
            else:
                para.append(s)
            i += 1
        flush()
    return blocks

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
def runs(text):
    """Dzieli tekst na (fragment, styl) – styl: '', 'b', 'i', 'c'."""
    out = []
    for part in INLINE.split(text):
        if not part: continue
        if part.startswith("**"): out.append((part[2:-2], "b"))
        elif part.startswith("`"): out.append((part[1:-1], "c"))
        elif part.startswith("*") and len(part) > 2: out.append((part[1:-1], "i"))
        else: out.append((part, ""))
    return out

def img_size(fn):
    with Image.open(FIG / fn) as im: return im.size

# ───────────────────────── HTML / PDF ─────────────────────────
def html_inline(t):
    o = []
    for s, st in runs(t):
        e = html.escape(s)
        o.append({"b": f"<b>{e}</b>", "i": f"<i>{e}</i>", "c": f"<code>{e}</code>"}.get(st, e))
    return "".join(o)

CSS = """
@page { size: A4; margin: 2.5cm 2cm 2.5cm 3cm;
  @bottom-center { content: counter(page); font: 11pt 'Times New Roman'; } }
@page title { @bottom-center { content: none; } }
@page full { margin: 2cm 2cm 2cm 3cm; }
body { font-family: 'Times New Roman', serif; font-size: 12pt; line-height: 1.5; text-align: justify; hyphens: auto; }
p { margin: 0 0 6pt 0; text-indent: 1.25cm; orphans: 2; widows: 2; }
h1 { font-size: 16pt; break-before: page; margin: 0 0 18pt 0; font-weight: bold; text-align: left; }
h2 { font-size: 14pt; margin: 18pt 0 8pt 0; break-after: avoid; text-align: left; }
h3 { font-size: 12pt; margin: 12pt 0 6pt 0; break-after: avoid; font-style: italic; text-align: left; }
ul, ol { margin: 0 0 6pt 0; padding-left: 1.2cm; } li { margin-bottom: 2pt; }
code { font-family: 'Courier New', monospace; font-size: 10.5pt; }
.fig { text-align: center; margin: 10pt 0; break-inside: avoid; }
.fig img { display: block; margin: 0 auto 4pt auto; }
.fig.full { page: full; break-before: page; break-after: page; }
.cap { font-size: 10.5pt; text-align: center; text-indent: 0; line-height: 1.25; margin: 4pt 0 10pt 0; }
.tcap { font-size: 10.5pt; text-indent: 0; text-align: left; margin: 10pt 0 4pt 0; break-after: avoid; line-height: 1.25; }
table { border-collapse: collapse; width: 100%; font-size: 10.5pt; line-height: 1.25; margin-bottom: 10pt; text-align: left; }
th, td { border: 0.6pt solid #444; padding: 3pt 5pt; vertical-align: top; } th { background: #e8e8e8; }
pre { font-family: 'Courier New', monospace; font-size: 8.5pt; line-height: 1.2; background: #f4f4f4; border: 0.5pt solid #ccc; padding: 6pt; white-space: pre-wrap; text-align: left; margin: 0 0 10pt 0; }
.eq { display: flex; justify-content: space-between; margin: 6pt 0 10pt 0; text-indent: 0; }
.eq span.e { flex: 1; text-align: center; font-style: italic; }
.title { page: title; text-align: center; text-indent: 0; }
.title p { text-indent: 0; text-align: center; }
.abs p { text-indent: 1.25cm; }
.toc { text-indent: 0; }
.toc a { color: black; text-decoration: none; }
.toc a::after { content: leader('.') target-counter(attr(href), page); }
.toc .l1 { font-weight: bold; margin-top: 4pt; } .toc .l2 { padding-left: 0.8cm; } .toc .l3 { padding-left: 1.6cm; }
.lof a { color: black; text-decoration: none; } .lof a::after { content: leader('.') target-counter(attr(href), page); }
.lof div { text-indent: -1cm; padding-left: 1cm; font-size: 11pt; }
.bib p.bi { text-indent: -0.9cm; padding-left: 0.9cm; text-align: left; margin-bottom: 4pt; line-height: 1.3; }
"""

def build_html(blocks):
    h, toc, lof, lot = [], [], [], []
    hid = 0
    def anchor():
        nonlocal hid; hid += 1; return f"a{hid}"
    for b in blocks:
        t = b[0]
        if t == "abstract":
            lang, paras = b[1], b[2]
            h.append(f"<h1 style='font-size:14pt'>{'Streszczenie' if lang=='pl' else 'Abstract'}</h1><div class='abs'>")
            if lang == "pl": h.append(f"<p style='text-indent:0'><b>{html.escape(META['tytul'])}</b></p>")
            else: h.append(f"<p style='text-indent:0'><b>{html.escape(META['tytul_en'])}</b></p>")
            h += [f"<p>{html_inline(p.strip())}</p>" for p in paras]; h.append("</div>")
            if lang == "en": h.append("<h1>Spis treści</h1><div class='toc'>@@TOC@@</div>")
        elif t in ("h1", "h2", "h3"):
            a = anchor(); lvl = t[1]; h.append(f"<{t} id='{a}'>{html.escape(b[1])}</{t}>")
            toc.append(f"<div class='l{lvl}'><a href='#{a}'>{html.escape(b[1])}</a></div>")
            if t == "h1" and b[1] == "Bibliografia": pass
        elif t == "p":
            h.append(f"<p>{html_inline(b[1])}</p>")
        elif t in ("ul", "ol"):
            h.append(f"<{t}>" + "".join(f"<li>{html_inline(x)}</li>" for x in b[1]) + f"</{t}>")
        elif t == "fig":
            fn, cap, size = b[1], b[2], b[3]; a = anchor(); w, hh = img_size(fn)
            if size == "full": maxw, maxh = 16.0, 21.5
            elif size == "wide": maxw, maxh = 16.0, 11.5
            else: maxw, maxh = 9.0, 9.0
            sc = min(maxw / w, maxh / hh); cw, chh = w * sc, hh * sc
            h.append(f"<div class='fig {size}' id='{a}'><img src='{(FIG/fn).as_uri()}' style='width:{cw:.2f}cm;height:{chh:.2f}cm'><p class='cap'>{html_inline(cap)}</p></div>")
            lof.append(f"<div><a href='#{a}'>{html.escape(cap)}</a></div>")
        elif t == "tab":
            cap, rows = b[1], b[2]; a = anchor()
            h.append(f"<p class='tcap' id='{a}'>{html_inline(cap)}</p><table><tr>" + "".join(f"<th>{html_inline(c)}</th>" for c in rows[0]) + "</tr>")
            h += ["<tr>" + "".join(f"<td>{html_inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:]]; h.append("</table>")
            lot.append(f"<div><a href='#{a}'>{html.escape(cap)}</a></div>")
        elif t == "code":
            h.append(f"<p class='tcap'>{html_inline(b[1])}</p><pre>{html.escape(chr(10).join(b[2]))}</pre>")
        elif t == "eq":
            h.append(f"<div class='eq'><span class='e'>{html.escape(b[1])}</span><span>{b[2]}</span></div>")
        elif t == "bib":
            h.append("<div class='bib'>" + "".join(f"<p class='bi'>[{k}]&nbsp;{html_inline(x)}</p>" for k, x in enumerate(b[1], 1)) + "</div>")
            h.append("<h1>Spis rysunków</h1><div class='lof'>@@LOF@@</div><h1>Spis tabel</h1><div class='lof'>@@LOT@@</div>")
    body = "\n".join(h).replace("@@TOC@@", "\n".join(toc)).replace("@@LOF@@", "\n".join(lof)).replace("@@LOT@@", "\n".join(lot))
    m = META
    title = f"""<div class='title'>
<p style='font-size:14pt;margin-top:0'><b>{m['uczelnia']}</b></p><p style='font-size:12pt'>{m['wydzial']}</p><p>Kierunek: {m['kierunek']}</p>
<p style='margin-top:3.5cm;font-size:14pt'>{m['autor']}</p><p>Nr albumu: {m['album']}</p>
<p style='margin-top:1.5cm;font-size:18pt;line-height:1.3'><b>{m['tytul']}</b></p>
<p style='font-size:12pt;font-style:italic;line-height:1.3'>{m['tytul_en']}</p>
<p style='margin-top:1.5cm;font-size:13pt'>Praca inżynierska</p>
<p style='margin-top:2cm;margin-left:8cm;text-align:left'>Praca wykonana pod kierunkiem:<br>{m['promotor']}</p>
<p style='margin-top:3cm'>{m['miejsce']}, {m['rok']}</p></div>"""
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{title}{body}</body></html>"

# ───────────────────────── DOCX ─────────────────────────
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

def set_font(style, name, size, bold=None, italic=None):
    style.font.name = name; style.font.size = Pt(size)
    rpr = style.element.get_or_add_rPr(); rf = rpr.find(qn("w:rFonts"))
    if rf is None: rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"): rf.set(qn(k), name)
    if bold is not None: style.font.bold = bold
    if italic is not None: style.font.italic = italic
    style.font.color.rgb = RGBColor(0, 0, 0)

def add_field(par, instr):
    r = par.add_run(); f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin"); r._r.append(f1)
    r2 = par.add_run(); it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r2._r.append(it)
    r3 = par.add_run(); f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate"); r3._r.append(f2)
    par.add_run("[kliknij prawym przyciskiem i wybierz „Aktualizuj pole”]" if "TOC" in instr else "1")
    r5 = par.add_run(); f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end"); r5._r.append(f3)

def shade(par, color="F4F4F4"):
    ppr = par._p.get_or_add_pPr(); shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color); ppr.append(shd)

def add_runs(par, text, size=None):
    for s, st in runs(text):
        r = par.add_run(s)
        if st == "b": r.bold = True
        elif st == "i": r.italic = True
        elif st == "c": r.font.name = "Courier New"; r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Courier New"); r.font.size = Pt(10.5)
        if size: r.font.size = Pt(size)

def build_docx(blocks, path):
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = Cm(3), Cm(2), Cm(2.5), Cm(2.5)
    st = d.styles
    set_font(st["Normal"], "Times New Roman", 12)
    pf = st["Normal"].paragraph_format; pf.line_spacing = 1.5; pf.space_after = Pt(6); pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size, bef, aft, ital in (("Heading 1", 16, 0, 18, False), ("Heading 2", 14, 18, 8, False), ("Heading 3", 12, 12, 6, True)):
        set_font(st[name], "Times New Roman", size, bold=True, italic=ital)
        p = st[name].paragraph_format; p.space_before = Pt(bef); p.space_after = Pt(aft); p.keep_with_next = True
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT; p.line_spacing = 1.15
    from docx.enum.style import WD_STYLE_TYPE
    cap = st.add_style("Podpis rysunku", WD_STYLE_TYPE.PARAGRAPH); cap.base_style = st["Normal"]
    set_font(cap, "Times New Roman", 10.5); cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER; cap.paragraph_format.line_spacing = 1.15; cap.paragraph_format.space_after = Pt(10)
    tcap = st.add_style("Podpis tabeli", WD_STYLE_TYPE.PARAGRAPH); tcap.base_style = st["Normal"]
    set_font(tcap, "Times New Roman", 10.5); tcap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT; tcap.paragraph_format.line_spacing = 1.15; tcap.paragraph_format.keep_with_next = True; tcap.paragraph_format.space_before = Pt(10); tcap.paragraph_format.space_after = Pt(4)
    lcap = st.add_style("Podpis listingu", WD_STYLE_TYPE.PARAGRAPH); lcap.base_style = tcap
    code = st.add_style("Kod", WD_STYLE_TYPE.PARAGRAPH); code.base_style = st["Normal"]
    set_font(code, "Courier New", 8.5); code.paragraph_format.line_spacing = 1.0; code.paragraph_format.space_after = Pt(0); code.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    # stopka z numerem strony
    fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER; add_field(fp, "PAGE")
    sec.different_first_page_header_footer = True

    m = META
    def tp(text, size=12, bold=False, italic=False, before=0, align=WD_ALIGN_PARAGRAPH.CENTER):
        p = d.add_paragraph(); p.alignment = align; p.paragraph_format.space_before = Pt(before); p.paragraph_format.line_spacing = 1.3
        r = p.add_run(text); r.font.size = Pt(size); r.bold = bold; r.italic = italic; return p
    tp(m["uczelnia"], 14, True); tp(m["wydzial"]); tp("Kierunek: " + m["kierunek"])
    tp(m["autor"], 14, before=90); tp("Nr albumu: " + m["album"])
    tp(m["tytul"], 18, True, before=40); tp(m["tytul_en"], 12, italic=True)
    tp("Praca inżynierska", 13, before=40)
    p = tp("Praca wykonana pod kierunkiem:", before=55, align=WD_ALIGN_PARAGRAPH.LEFT); p.paragraph_format.left_indent = Cm(8)
    p = tp(m["promotor"], align=WD_ALIGN_PARAGRAPH.LEFT); p.paragraph_format.left_indent = Cm(8)
    tp(f"{m['miejsce']}, {m['rok']}", before=80)

    lof_done = False
    for b in blocks:
        t = b[0]
        if t == "abstract":
            lang, paras = b[1], b[2]
            hp = d.add_heading("Streszczenie" if lang == "pl" else "Abstract", 1); hp.paragraph_format.page_break_before = True
            p = d.add_paragraph(); r = p.add_run(m["tytul"] if lang == "pl" else m["tytul_en"]); r.bold = True
            for x in paras:
                p = d.add_paragraph(); p.paragraph_format.first_line_indent = Cm(1.25); add_runs(p, x.strip())
            if lang == "en":
                hp = d.add_paragraph("Spis treści", style="Heading 1"); hp.paragraph_format.page_break_before = True
                add_field(d.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u')
        elif t in ("h1", "h2", "h3"):
            hp = d.add_heading(b[1], int(t[1]))
            if t == "h1": hp.paragraph_format.page_break_before = True
        elif t == "p":
            p = d.add_paragraph(); p.paragraph_format.first_line_indent = Cm(1.25); add_runs(p, b[1])
        elif t in ("ul", "ol"):
            for k, x in enumerate(b[1], 1):
                p = d.add_paragraph(); p.paragraph_format.left_indent = Cm(1.2); p.paragraph_format.first_line_indent = Cm(-0.6)
                p.paragraph_format.space_after = Pt(2); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.add_run(("–" if t == "ul" else f"{k}.") + "\t"); p.paragraph_format.tab_stops.add_tab_stop(Cm(1.2)); add_runs(p, x)
        elif t == "fig":
            fn, capt, size = b[1], b[2], b[3]; w, hh = img_size(fn)
            maxw, maxh = {"full": (16.0, 20.5), "wide": (16.0, 11.5)}.get(size, (9.0, 9.0))
            sc = min(maxw / w, maxh / hh)
            p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True; p.paragraph_format.line_spacing = 1.0
            if size == "full": p.paragraph_format.page_break_before = True
            p.add_run().add_picture(str(FIG / fn), width=Cm(w * sc))
            cp = d.add_paragraph(style="Podpis rysunku"); add_runs(cp, capt)
            if size == "full": cp.add_run().add_break(WD_BREAK.PAGE)
        elif t == "tab":
            capt, rows = b[1], b[2]
            cp = d.add_paragraph(style="Podpis tabeli"); add_runs(cp, capt)
            ncol = len(rows[0]); tb = d.add_table(rows=len(rows), cols=ncol); tb.style = "Table Grid"; tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ri, row in enumerate(rows):
                for ci in range(ncol):
                    cell = tb.cell(ri, ci); cell.text = ""; p = cell.paragraphs[0]
                    p.paragraph_format.line_spacing = 1.15; p.paragraph_format.space_after = Pt(0); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    add_runs(p, row[ci] if ci < len(row) else "", size=10.5)
                    if ri == 0:
                        for r in p.runs: r.bold = True
                        tcpr = cell._tc.get_or_add_tcPr(); shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), "E8E8E8"); tcpr.append(shd)
            d.add_paragraph().paragraph_format.space_after = Pt(4)
        elif t == "code":
            cp = d.add_paragraph(style="Podpis listingu"); add_runs(cp, b[1])
            for ln in b[2]:
                p = d.add_paragraph(style="Kod"); p.add_run(ln.replace("\t", "    ") or " "); shade(p)
            d.add_paragraph().paragraph_format.space_after = Pt(2)
        elif t == "eq":
            p = d.add_paragraph(); p.paragraph_format.first_line_indent = Cm(0)
            ts = p.paragraph_format.tab_stops; ts.add_tab_stop(Cm(8), WD_TAB_ALIGNMENT.CENTER); ts.add_tab_stop(Cm(16), WD_TAB_ALIGNMENT.RIGHT)
            p.add_run("\t"); r = p.add_run(b[1]); r.italic = True; p.add_run("\t" + b[2])
        elif t == "bib":
            for k, x in enumerate(b[1], 1):
                p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT; p.paragraph_format.left_indent = Cm(1); p.paragraph_format.first_line_indent = Cm(-1)
                p.paragraph_format.tab_stops.add_tab_stop(Cm(1)); p.add_run(f"[{k}]\t"); add_runs(p, x)
            for title, sty in (("Spis rysunków", "Podpis rysunku"), ("Spis tabel", "Podpis tabeli")):
                hp = d.add_paragraph(title, style="Heading 1"); hp.paragraph_format.page_break_before = True
                add_field(d.add_paragraph(), f'TOC \\h \\z \\t "{sty},1"')
    # Word odświeży spisy przy otwarciu
    se = d.settings.element
    upd = OxmlElement("w:updateFields"); upd.set(qn("w:val"), "true")
    after = [qn("w:" + n) for n in ("hdrShapeDefaults", "footnotePr", "endnotePr", "compat", "docVars", "rsids", "mathPr",
                                    "attachedSchema", "themeFontLang", "clrSchemeMapping", "doNotIncludeSubdocsInStats",
                                    "doNotAutoCompressPictures", "forceUpgrade", "captions", "readModeInkLockDown",
                                    "smartTagType", "schemaLibrary", "shapeDefaults", "doNotEmbedSmartTags", "decimalSymbol", "listSeparator")]
    nxt = next((c for c in se if c.tag in after), None)
    (nxt.addprevious(upd) if nxt is not None else se.append(upd))
    zoom = se.find(qn("w:zoom"))
    if zoom is not None and zoom.get(qn("w:percent")) is None: zoom.set(qn("w:percent"), "100")
    d.save(path)

if __name__ == "__main__":
    blocks = parse()
    OUT.mkdir(parents=True, exist_ok=True)
    html_doc = build_html(blocks)
    (HERE / "thesis.html").write_text(html_doc, encoding="utf-8")
    from weasyprint import HTML
    pdf = HTML(string=html_doc, base_url=str(HERE)).write_pdf(OUT / "praca_inzynierska.pdf")
    from pypdf import PdfReader
    print("strony PDF:", len(PdfReader(OUT / "praca_inzynierska.pdf").pages))
    build_docx(blocks, OUT / "praca_inzynierska.docx")
    print("docx ok")
