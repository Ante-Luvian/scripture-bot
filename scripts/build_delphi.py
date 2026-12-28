"""
Public-domain translations from three Delphi Classics EPUBs the owner bought (Proclus, Iamblichus, Plotinus), the
works the library hadn't: Delphi's own introductions, pictures and Greek texts left out, the translators' notes kept.

    python scripts/build_delphi.py [step ...]

  timaeus      Proclus, Commentary on the Timaeus (Taylor 1820), with Taylor's notes -> classical/proclus_timaeus.json
  proclus      Proclus on the First Alcibiades (Taylor 1804), Apology for the Fables of Homer (Taylor 1804),
               Fragments (Taylor 1825), Taylor's Seventh Book of the Theology of Plato (1816)
                                                                        -> classical/proclus_taylor.json
  iamblichus   Iamblichus' Exhortation to Philosophy (T. M. Johnson 1907), Fragments of the Letters, Taylor's
               Additional Notes on the Mysteries (1821)                 -> classical/iamblichus_more.json
  plotinus     Eunapius' and the Suda's Lives of Plotinus (Guthrie)     -> classical/plotinus_lives.json

The EPUBs are in Projects/StudyOffline (not in git): the files are read straight from them.
"""
import glob
import html
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_religious_more import save  # noqa: E402
from build_world_texts import expect, roman  # noqa: E402

BOOKS = Path(r"C:\Users\chris\OneDrive\Desktop\Projects\StudyOffline")


class Epub:
    FIXES = {"VIOIATION": "VIOLATION", "FABLFS": "FABLES", "HOME R": "HOMER"}     # (Delphi's misprints in the Apology's titles)

    def __init__(self, word: str):
        self.z = zipfile.ZipFile(glob.glob(str(BOOKS / f"Delphi*{word}*.epub"))[0])
        names = self.z.namelist()
        opf = next(n for n in names if n.endswith(".opf"))
        self.base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
        o = self.z.read(opf).decode("utf-8", "replace")
        items = dict(re.findall(r'<item\b[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', o))
        items.update({i: h for h, i in re.findall(r'<item\b[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', o)})
        self.spine = [items[i].rsplit("/", 1)[-1] for i in re.findall(r'<itemref\b[^>]*idref="([^"]+)"', o)]
        self.path = {n.rsplit("/", 1)[-1]: n for n in names}
        css = "".join(self.z.read(n).decode("utf-8", "replace") for n in names if n.endswith(".css"))
        self.italic = set(re.findall(r"\.([\w-]+)\s*\{[^}]*font-style:\s*italic", css))
        self.sup = set(re.findall(r"\.([\w-]+)\s*\{[^}]*vertical-align:\s*super", css))

    def read(self, name: str) -> str:
        return self.z.read(self.path[name]).decode("utf-8", "replace")

    def between(self, first: str, last: str) -> list:
        """The spine's files from first to last, both included."""
        a, b = self.spine.index(first), self.spine.index(last)
        return self.spine[a:b + 1]

    def blocks(self, name: str) -> list:
        """[(tag, text, the a-ids in it)] of a file's headings and paragraphs: note marks, pictures and empty
        paragraphs left out, italics as *...*, a verse's line breaks kept."""
        t = self.read(name)
        t = t[t.find("<body"):]
        sup = "|".join(map(re.escape, self.sup)) or "^$"
        t = re.sub(rf'<a\b[^>]*href="[^"]*"[^>]*>\s*(?:<span class="(?:{sup})">)?\s*\[?\d+\]?\s*(?:</span>)?\s*</a>', "", t)
        t = re.sub(rf'<span class="(?:{sup})">.*?</span>', "", t, flags=re.S)
        t = re.sub(r"<img\b[^>]*>", "", t)
        out = []
        for m in re.finditer(r"<(h\d|p|blockquote)\b[^>]*>(.*?)</\1>", t, re.S):
            ids = re.findall(r'id="([^"]+)"', m.group(0))
            s = self.text(m.group(2))
            if s:
                out.append((m.group(1), s, ids))
        return out

    def text(self, s: str) -> str:
        ital = "|".join(map(re.escape, self.italic)) or "^$"
        for _ in range(3):                         # (nested spans)
            s = re.sub(rf'<span class="(?:{ital})">([^<]*)</span>',
                       lambda m: f"*{m.group(1).strip()}*" + (" " if m.group(1).endswith(" ") else "") if m.group(1).strip() else m.group(1), s)
            s = re.sub(r"<span\b[^>]*>([^<]*)</span>", r"\1", s)
        s = re.sub(r"<br\b[^>]*>", "\n", s)
        s = re.sub(r"<(i|em)\b[^>]*>(.*?)</\1>", lambda m: f"*{m.group(2).strip()}*" if m.group(2).strip() else "", s, flags=re.S)
        s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
        s = "\n".join(re.sub(r"[ \t\r]+", " ", l).strip() for l in s.split("\n")).strip()
        s = re.sub(r"\*\*", "", s)
        s = re.sub(r"\*\s+\*", " ", s)
        return s


def opening(s: str) -> str:
    """A drop capital's capitals at a paragraph's start in sentence case: "THAT THE DESIGN of" -> "That the design of"."""
    m = re.match(r"((?:[A-Z][A-Z'’]*[ ,]+){1,6})(?=[a-z])", s)
    if not m or not re.search(r"[A-Z]{2}", m.group(1)):
        return s
    words = m.group(1).split(" ")
    fixed = [w if w in ("I", "") else w.capitalize() if i == 0 else w.lower() for i, w in enumerate(words)]
    return " ".join(fixed) + s[m.end():]


def paras_of(ep: Epub, files: list, skip_heads=True) -> list:
    out = []
    for f in files:
        for tag, s, _ in ep.blocks(f):
            if tag.startswith("h") and skip_heads:
                continue
            if re.match(r"(?i)^(translated by|contents$)", s.strip("*")):
                continue
            out.append(opening(s))
    return out


def case_title(title: str, corpus: str) -> str:
    """An all-capitals title in sentence case, a word kept capitalised where the work's own text capitalises it
    mid-sentence more often than not ("Hector", "Timæus")."""
    words = title.lower().split(" ")
    out = []
    for i, w in enumerate(words):
        core = re.sub(r"^\W+|\W+$", "", w)
        cap = core[:1].upper() + core[1:]
        if core and (i == 0 or len(re.findall(rf"(?<=[a-z,;] ){re.escape(cap)}\b", corpus))
                     > len(re.findall(rf"(?<=[a-z,;] ){re.escape(core)}\b", corpus))):
            w = w.replace(core, cap, 1)
        out.append(w)
    s = " ".join(out)
    return re.sub(r"([.?!] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)


def numbered(paras: list) -> dict:    return {str(i): p for i, p in enumerate(paras, 1)}


# ── Proclus on the Timaeus ──────────────────────────────────────────────────────

def timaeus() -> None:
    """Taylor's translation (1820): chapter = Proclus' book (1-5), Taylor's introduction chapter 0; verse = a
    paragraph. His Additional Notes and his endnotes are a second book: chapter 1 the Additional Notes by
    paragraph, chapter 2 the endnotes by their numbers (1-9 to the introduction, then on through the five books).
    Left out: the list of philosophers Proclus quotes."""
    ep = Epub("Proclus")
    files = ep.between("010.html", "029.html")
    out, chap, where = {"0": []}, "0", {}
    for f in files:
        for tag, s, _ in ep.blocks(f):
            m = re.match(r"BOOK ([IVX]+)\.?$", s)
            if tag.startswith("h") and m:
                chap = str(roman(m.group(1)))
                out[chap] = []
                continue
            if tag.startswith("h") or f == "011.html" or re.match(r"(?i)^\*?translated by", s):
                continue
            out[chap].append(opening(s))
        where[f] = chap
    expect(list(out) == ["0", "1", "2", "3", "4", "5"], f"Timaeus: {list(out)}")
    additional = paras_of(ep, ["030.html"])
    notes = {}
    for f in [x for x in ep.spine if x.startswith("031")]:
        notes.update(_endnotes(ep, f, into=notes))
    nums = [int(k) for k in notes]
    expect(nums == list(range(1, len(nums) + 1)) and len(nums) > 1000, f"Timaeus notes: {nums[:5]}...{nums[-5:]} ({len(nums)})")
    save("classical/proclus_timaeus.json", "trans. Thomas Taylor (1820)", {
        "Proclus on the Timaeus": {c: numbered(v) for c, v in out.items()},
        "Proclus on the Timaeus: Taylor's Notes": {"1": numbered(additional), "2": notes}})

# ── More of Proclus, in Taylor ──────────────────────────────────────────────────

def proclus() -> None:
    """Chapter and verse:
    - On the First Alcibiades (Taylor's extracts from the manuscript commentary, 1804): one chapter, a paragraph
      a verse (the dialogue's words commented on in italics).
    - Apology for the Fables of Homer (from the Commentary on the Republic, 1804): chapter = Taylor's section (I-
      XVII), chapter 0 his preface, verse = a paragraph, each section's title first in italics.
    - Fragments (1825): chapter = a fragment as Taylor sets them out, chapter 0 his preface.
    - Taylor's own Seventh Book of the Theology of Plato (1816), written to supply the lost book: chapter = his
      chapter (51), with his endnotes as chapter 52 by their numbers."""
    ep = Epub("Proclus")
    books = {}
    books["Proclus on the First Alcibiades"] = {"1": numbered([p for p in paras_of(ep, ["032.html"])
                                                              if not p.startswith("THE FOLLOWING ADDITIONAL NOTES")])}
    corpus = " ".join(paras_of(ep, ep.between("034.html", "051.html") + ep.between("552.html", "560.html")))
    apology = {"0": numbered(paras_of(ep, ["034.html"]))}
    for f in ep.between("035.html", "051.html"):
        bl = ep.blocks(f)
        head = next(s for tag, s, _ in bl if tag.startswith("h"))
        for bad, good in Epub.FIXES.items():
            head = head.replace(bad, good)
        m = re.match(r"([IVXL]+)\.\s*(.*)", head)
        expect(m is not None, f"Apology: {head!r}")
        paras = paras_of(ep, [f])
        title = m.group(2).strip().rstrip(".")
        title = case_title(title, corpus) if title.isupper() else title
        apology[str(roman(m.group(1)))] = numbered([f"*{title}*\n{paras[0]}"] + paras[1:])
    expect(len(apology) == 18, f"Apology: {list(apology)}")
    books["Proclus: Apology for the Fables of Homer"] = apology
    frags = {"0": numbered(paras_of(ep, ["552.html"]))}
    for n, f in enumerate(ep.between("553.html", "560.html"), 1):
        head = next(s for tag, s, _ in ep.blocks(f) if tag.startswith("h"))
        head = case_title(head, corpus) if head.isupper() else head
        paras = paras_of(ep, [f])
        frags[str(n)] = numbered([f"*{head.rstrip('.')}*\n{paras[0]}"] + paras[1:])
    books["Proclus: Fragments"] = frags
    seventh = {}
    for f in ep.between("482.html", "532.html"):
        head = next(s for tag, s, _ in ep.blocks(f) if tag.startswith("h"))
        m = re.match(r"CHAPTER ([IVXL]+)\.?", head)
        expect(m is not None, f"Seventh Book: {head!r}")
        seventh[str(roman(m.group(1)))] = numbered(paras_of(ep, [f]))
    expect(list(seventh) == [str(i) for i in range(1, 52)], f"Seventh Book: {list(seventh)}")
    seventh["52"] = _endnotes(ep, "533.html")
    books["Taylor: Theology of Plato, Seventh Book"] = seventh
    save("classical/proclus_taylor.json", "trans. Thomas Taylor (1804-1825)", books,
         book_sources={"Taylor: Theology of Plato, Seventh Book": "Thomas Taylor (1816)"})


def _endnotes(ep: Epub, f: str, into: dict = None) -> dict:
    out = {}
    for m in re.finditer(r'<p\b[^>]*>(.*?)</p>', ep.read(f), re.S):
        sup = "|".join(map(re.escape, ep.sup))
        back = (re.match(rf'\s*(?:<a id="[^"]*"[^>]*/>\s*)*(?:<a href="[^"]*"[^>]*>\s*)?<span class="(?:{sup})">\s*(\d+)\s*</span>\s*(?:</a>)?', m.group(1))
                or re.match(r'\s*(?:<a id="[^"]*"[^>]*/>\s*)*<a href="[^"]*#[^"]*"[^>]*>\s*(?:<span[^>]*>)?\s*(\d+)\s*(?:</span>)?\s*</a>', m.group(1)))
        if back:
            body = ep.text(m.group(1)[back.end():]).lstrip(". ")
            if body:
                out[back.group(1)] = body
    return dict(sorted(out.items(), key=lambda kv: int(kv[0])))


# ── Iamblichus ──────────────────────────────────────────────────────────────────

def iamblichus() -> None:
    """- The Exhortation to Philosophy (Protrepticus), trans. Thomas M. Johnson (1907): chapter = Iamblichus' (I-
      XXI), verse = a paragraph; the numbered sayings in II and symbols in XXI keep their numbers in the text, and
      each symbol explained in XXI has its "Symbol N" before it in italics.
    - Fragments of his Letters (from Stobaeus): chapter = a letter, verse = a paragraph.
    - Taylor's Additional Notes to his On the Mysteries (1821): one chapter, a paragraph a verse."""
    ep = Epub("Iamblichus")
    ex, chap = {}, None
    label = None
    for tag, s, _ in ep.blocks("091.html") + ep.blocks("092.html"):
        if tag.startswith("h"):
            continue
        if re.fullmatch(r"Symbol \d+", s):          # (XXI: each symbol explained under its number)
            label = s
            continue
        if label:
            s, label = f"*{label}*\n{s}", None
        m = re.match(r"([IVXL]+)\.\s+(.*)", s, re.S)
        if m and roman(m.group(1)) == (int(chap) + 1 if chap else 1):
            chap = str(roman(m.group(1)))
            ex[chap] = [m.group(2)]
        elif chap:
            ex[chap].append(s)
    expect(list(ex) == [str(i) for i in range(1, 22)], f"Exhortation: {list(ex)}")
    letters = {}
    for n, f in enumerate(ep.between("249.html", "252.html"), 1):
        head = next(s for tag, s, _ in ep.blocks(f) if tag.startswith("h"))
        paras = paras_of(ep, [f])
        letters[str(n)] = numbered([f"*{head.strip()}*\n{paras[0]}"] + paras[1:])
    save("classical/iamblichus_more.json", "trans. Thomas M. Johnson (1907)", {
        "Iamblichus: Exhortation to Philosophy": {c: numbered(v) for c, v in ex.items()},
        "Iamblichus: Fragments of the Letters": letters,
        "On the Mysteries: Taylor's Additional Notes": {"1": numbered(paras_of(ep, ["247.html"]))},
    }, book_sources={"Iamblichus: Fragments of the Letters": "trans. Thomas M. Johnson (1909)",
                     "On the Mysteries: Taylor's Additional Notes": "Thomas Taylor (1821)"})


# ── Plotinus ────────────────────────────────────────────────────────────────────

def plotinus() -> None:
    """The short Lives of Plotinus by Eunapius (chapter 1) and from the Suda (chapter 2), trans. K. S. Guthrie
    (1918), a paragraph a verse."""
    ep = Epub("Plotinus")
    out = {}
    for n, f in enumerate(["index_split_198.html", "index_split_199.html"], 1):
        out[str(n)] = numbered(paras_of(ep, [f]))
    expect(all(out.values()), f"Lives of Plotinus: {out}")
    save("classical/plotinus_lives.json", "trans. Kenneth Sylvan Guthrie (1918)", {"Lives of Plotinus": out})


STEPS = {"timaeus": timaeus, "proclus": proclus, "iamblichus": iamblichus, "plotinus": plotinus}

if __name__ == "__main__":
    for step in sys.argv[1:] or STEPS:
        print(step)
        STEPS[step]()
