"""
Works cited in the notes of Soφia's local collections (Charlesworth's OTP, Elliott, Holmes; listed in
Projects\\Pseudepigrapha\\missing_texts.md) that the library lacked, where a public-domain English exists:

  zachariah   The Syriac Chronicle of Zachariah of Mitylene (Hamilton and Brooks, 1899), from tertullian.org: Books
              1-10 and 12 (Book 11 is lost; Book 1 chapters 2-8 the translators left out), "book.chapter" with each
              book's list of chapters as its chapter 0; Book 10's fragments under the first chapter they cover
                                                                  -> data/patristics/zachariah_chronicle.json
  onomasticon  Eusebius' Onomasticon (Wolf, 1971), tertullian.org             -> data/patristics/onomasticon.json
  praeparatio  Eusebius' Praeparatio Evangelica (Gifford, 1903), tertullian.org -> data/patristics/praeparatio_evangelica.json
  egeria      The Pilgrimage of Etheria (McClure and Feltoe, 1919), CCEL      -> data/patristics/egeria.json
  cory        Cory's Ancient Fragments (1832), sacred-texts' archive          -> data/classical/cory_ancient_fragments.json
  callimachus Callimachus' Hymns (Mair, 1921), theoi.com, line-chunked        -> data/classical/callimachus.json
  cicero, theocritus, aristophanes, romances, ptahhotep: Gutenberg (see each step)

Afterwards: python scripts/clean_corpora.py.

    python scripts/build_cited.py [step ...]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_religious_more import _blocks, _tertullian, heading_case, save  # noqa: E402
from build_world_texts import expect, roman  # noqa: E402


def _tert_clean(t: str) -> str:
    """A tertullian.org page without its footnote marks, page marks or editorial notes."""
    t = re.sub(r"(?is)<a href=\"#\d+\">\s*<sup>\s*\d+\s*</sup>\s*</a>", "", t)
    t = re.sub(r"(?is)<sup>\s*\d*\s*</sup>", "", t)
    t = re.sub(r"(?is)<a name=\"p\d+\">\s*<span class=\"?pb\"?>\|\d+</span>\s*</a>", " ", t)
    t = re.sub(r"(?is)<p class=\"?editorial\"?>.*?</p>", "", t)
    return t


def _caps(s: str) -> bool:
    letters = re.findall(r"[A-Za-z]", s)
    return bool(letters) and sum(c.isupper() for c in letters) >= 0.8 * len(letters)


# ── Zachariah of Mitylene, Syriac Chronicle ───────────────────────────────

_ORD = {w: i for i, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}


def zachariah() -> None:
    chapters = {}
    for b in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12]:
        blocks = _blocks(_tert_clean(_tertullian(f"zachariah{b:02d}.htm")))
        start = next(i for i, (k, s) in enumerate(blocks) if k == "h" and re.fullmatch(r"BOOK [IVX]+", s))
        end = next(i for i, (k, s) in enumerate(blocks) if i > start and re.match(r"1\.\s", s))
        cur, pending, done = "0", [], set()
        for kind, s in blocks[start + 1:end]:
            s = s.strip()
            if re.fullmatch(r"THE (TENTH|TWELFTH) BOOK", s):
                continue
            m = (re.fullmatch(r"CHAPTER\s+([IVXL]+)\.?", s) or (b == 1 and re.fullmatch(r"THE (FIRST) CHAPTER", s))
                 or re.fullmatch(r"THE BEGINNING OF THE (SECOND) BOOK", s)
                 or re.match(r"FRAGMENTS? OF CHS?\. (\d+)", s))
            if m:
                g = m.group(1)
                n = int(g) if g.isdigit() else _ORD.get(g.lower(), 1) if g.isalpha() and g.lower() in _ORD else roman(g)
                if g == "SECOND":
                    n = 1
                cur = str(n)
                expect(cur not in done, f"Zachariah {b}.{cur} twice")
                done.add(cur)
                chapters[f"{b}.{cur}"] = []
                if s.startswith("FRAGMENT"):
                    pending.append(f"*{s.strip(' .')}*")
                continue
            if _caps(s) and len(s) < 700:                  # (a chapter's summary, a letter's title: in italics)
                pending.append(f"*{s.strip(' .')}*")
                continue
            chapters.setdefault(f"{b}.{cur}", []).append("\n".join(pending + [s]))
            pending = []
        if pending:
            chapters[f"{b}.{cur}"].append("\n".join(pending))
    for k in list(chapters):
        if not chapters[k]:
            del chapters[k]
    words = sum(len(v.split()) for vs in chapters.values() for v in vs)
    expect(words > 90_000, f"Zachariah: {words} words")
    save("patristics/zachariah_chronicle.json", "trans. F. J. Hamilton and E. W. Brooks (1899)",
         {"Syriac Chronicle (Zachariah of Mitylene)": {c: {str(i): v for i, v in enumerate(vs, 1)}
                                                       for c, vs in chapters.items()}})


# ── Eusebius, Onomasticon ──────────────────────────────────────────────────

_GREEK = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota", "Kappa", "Lambda", "Mu", "Nu",
          "Xi", "Omicron", "Pi", "Rho", "Sigma", "Tau", "Phi", "Chi", "Omega"]


def onomasticon() -> None:
    import html as _html
    t = _tertullian("eusebius_onomasticon_02_trans.htm")
    t = t[t.find('name="Eusebius_preface"') - 200:t.rfind("<hr>")]
    t = re.sub(r"(?is)<a href=\"eusebius_onomasticon_03_notes\.htm#\d+\">\s*<sup>\d+</sup>\s*</a>", "", t)
    chapters, cur, head = {"0": []}, "0", None
    for m in re.finditer(r"(?is)<(h3|p)\b([^>]*)>(.*?)</\1>", t):
        tag, attrs, body = m.group(1).lower(), m.group(2), m.group(3)
        s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\xa0", " ")).strip()
        if not s:
            continue
        if tag == "h3":
            if s.startswith("SECTION"):
                cur = str(len(chapters))
                chapters[cur] = []
            elif cur == "0" and "Jerome" in s:
                chapters["0"].append(f"*{s}*")
            continue
        if re.search(r"align=\"?center", attrs, re.I):     # (the book of Scripture the entries come from)
            head = s.title().replace("Joshue", "Joshua").replace("Josue", "Joshua").replace(" And ", " and ")
            continue
        if cur == "0" or "indent" in attrs or not chapters[cur]:
            text = s
            if head and cur != "0":
                text, head = f"*{_GREEK[int(cur) - 1]}: {head}*\n{s}", None
            if chapters[cur] and chapters[cur][-1].startswith("*") and "\n" not in chapters[cur][-1]:
                text = chapters[cur].pop() + "\n" + text
            chapters[cur].append(text)
        else:                                              # (a quotation inside the entry before it)
            chapters[cur][-1] += "\n" + s
    expect(len(chapters) == 23, f"Onomasticon: {len(chapters) - 1} letters")
    n = sum(len(v) for c, v in chapters.items() if c != "0")
    expect(980 <= n <= 990, f"Onomasticon: {n} entries")
    save("patristics/onomasticon.json", "trans. C. Umhau Wolf (1971)",
         {"Onomasticon": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}})


# ── Gutenberg texts ────────────────────────────────────────────────────────

def _gparas(block: str) -> list:
    """Gutenberg paragraphs without footnote marks, "_italic_" underscores, page marks or asterisk rules."""
    block = re.sub(r"(?m)^\[Footnote \d+:(?:.|\n)*?\]\s*$", "", block)
    block = re.sub(r"\[\d+\]|\{\d+\}", "", block)
    out = []
    for p in re.split(r"\n\s*\n", block):
        p = " ".join(line.strip() for line in p.strip().splitlines())
        p = re.sub(r"\s+", " ", p).strip()
        p = re.sub(r"_([^_]+)_", r"*\1*", p)
        p = re.sub(r"\*([.,;:]) \*", r"\1 ", p)
        if p and not re.fullmatch(r"[*\s]+", p):
            out.append(p)
    return out


def _books_chapters(block: str, book_re=r"(?m)^BOOK ([IVX]+)\.\s*$", chap_re=r"([IVXLC]+)\.\s+") -> dict:
    """{"book.chapter": [paragraphs]} for a text in books whose chapters open with a roman numeral ("IV. ...")."""
    out = {}
    parts = re.split(book_re, block)
    for bnum, body in zip(parts[1::2], parts[2::2]):
        b, cur, lead = roman(bnum), None, []
        for p in _gparas(body):
            m = re.match(chap_re, p)
            if m and (cur is None or cur < roman(m.group(1)) <= cur + 2):      # (Yonge's Tusc. 2 has no IX)
                cur = roman(m.group(1))
                out[f"{b}.{cur}"] = ["\n".join(lead + [p[m.end():]])]
                lead = []
            elif cur is None:
                lead.append(f"*{p.strip('*. ').title()}*" if p.upper() == p else p)
            else:
                out[f"{b}.{cur}"].append(p)
    return out


def cicero() -> None:
    """Yonge's translation (1877, Gutenberg 14988) of the Tusculan Disputations and On the Nature of the Gods: book.chapter
    by the translation's chapter numbers. Yonge's introduction and notes and the On the Commonwealth in the same
    volume are left out."""
    from build_world_texts import gutenberg
    t = gutenberg(14988)
    t = t[:t.rfind("FOOTNOTES:")]
    tus = t.find("BOOK I.", t.find("INTRODUCTION."))
    nd = t.find("THE NATURE OF THE GODS.", tus)
    com = t.find("ON THE COMMONWEALTH.", nd)
    tusc = _books_chapters(t[t.find("BOOK I.", tus):nd])
    natd = _books_chapters(t[nd:com])
    expect(len({k.split(".")[0] for k in tusc}) == 5 and len({k.split(".")[0] for k in natd}) == 3,
           "Cicero: books")
    expect(len(tusc) > 180 and len(natd) > 140, f"Cicero: {len(tusc)} and {len(natd)} chapters")
    to = lambda ch: {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in ch.items()}
    save("classical/cicero_philosophy.json", "trans. C. D. Yonge (1877)",
         {"Tusculan Disputations": to(tusc), "On the Nature of the Gods": to(natd)})


def cicero_finibus() -> None:
    """Yonge's translation (1875, Gutenberg 29247) of On the Chief Good and Evil (De finibus) and the Academic Questions
    (the surviving first book of the second edition and the second book of the first, "Lucullus"): book.chapter by the
    translation's chapter numbers. The introductions and notes are left out (the Tusculans in the same volume are in
    already, from Gutenberg 14988)."""
    from build_world_texts import gutenberg
    t = gutenberg(29247)
    t = re.sub(r"\(\d+\)", "", t[:t.find("THE TUSCULAN DISPUTATIONS.", t.find("A TREATISE ON THE CHIEF GOOD"))])
    for w, r in zip(["First", "Second", "Third", "Fourth", "Fifth"], ["I", "II", "III", "IV", "V"]):
        t = t.replace(f"{w} Book Of The Treatise On The Chief Good And Evil.", f"BOOK {r}.")
        t = t.replace(f"{w.upper()} BOOK OF THE ACADEMIC QUESTIONS.", f"BOOK {r}.")
    fin_at = t.find("A TREATISE ON THE CHIEF GOOD AND EVIL.")
    acad = _books_chapters(t[t.find("BOOK I.", t.find("INTRODUCTION.")):fin_at])
    fin = _books_chapters(t[t.find("BOOK I.", fin_at):])
    for k in acad:                                   # (the first book breaks off: Yonge's note says so)
        acad[k] = [p for p in acad[k] if p != "*The rest of this Book is lost.*"]
    expect(len({k.split(".")[0] for k in acad}) == 2 and len({k.split(".")[0] for k in fin}) == 5, "Cicero: books")
    counts = [sum(k.startswith(f"{b}.") for k in fin) for b in range(1, 6)]
    expect(counts == [21, 35, 22, 28, 32], f"De finibus: {counts} chapters")         # (the Latin's chapters)
    to = lambda ch: {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in ch.items()}
    save("classical/cicero_finibus.json", "trans. C. D. Yonge (1875)",
         {"On the Chief Good and Evil": to(fin), "Academic Questions": to(acad)})


def records_of_the_past() -> None:
    """Records of the Past, 2nd series, ed. A. H. Sayce (1888-1890), vols. I-IV (sacred-texts' transcription):
    Assyrian, Babylonian, Sumerian and Egyptian texts in translation (the Babylonian chronicles, Uru-Kagina, the Tell
    el-Amarna letters, Ptah-hotep...), with the translators' introductions. One book a volume, chapter = the printed page
    (as the volumes are cited, "RP² iii 61"), a paragraph a verse, headings in italics; the footnotes and front matter
    are left out."""
    import html as _html
    books = {}
    for vol in (1, 2, 3, 4):
        base = f"https://archive.sacred-texts.com/ane/rp/rp20{vol}/"
        idx = _get(base + "index.htm", f"rp{vol}")
        pages = sorted(set(re.findall(rf'href="(rp20{vol}(\d\d)\.htm)"', idx)), key=lambda x: int(x[1]))
        chapters, page, pending = {}, None, []
        for fname, num in pages:
            t = _get(base + fname, f"rp{vol}")
            body = re.sub(r"^\s*<hr\s*/?>", "", t[t.find("</p>", t.find("tease.jpg")) + 4:])
            body = re.split(r'(?i)<hr\s*/?>|<h3[^>]*>\s*Footnotes', body)[0]
            if re.search(r"(?i)<title>[^<]*(Title Page|Preface|Contents|Transliteration|Calendar|Equivalents|"
                         r"Advertisements|Errata|Kings of|List of Kings|Table of the)", t):
                continue
            body = re.sub(r'(?is)<a href="#fn_\d+">.*?</a>', "", body)
            body = re.sub(r"(?is)<tr\b.*?</tr>", lambda m: "<p>" + " ".join(                 # (a table row: a line)
                re.sub(r"(?is)</?p\b[^>]*>", " ", c) for c in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", m.group())) + "</p>", body)
            for m in re.finditer(r'(?is)<a name="page_(\d+)">|<(h\d|p)\b[^>]*>(.*?)</\2>', body):
                if m.group(1):
                    page = m.group(1)
                    continue
                inner = re.sub(r'(?is)<a name="page_(\d+)">.*?</a>', "", m.group(3))
                pm = re.search(r'<a name="page_(\d+)">', m.group(3))
                s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", inner))).strip()
                s = re.sub(r"^p\. \d+\s*", "", s)
                if pm:
                    page = pm.group(1)
                if not s or re.fullmatch(r"[_\-—\s*.]+", s) or page is None:
                    continue
                if m.group(2).lower().startswith("h"):
                    letters = re.findall(r"[A-Za-z]", s)
                    if letters and sum(c.isupper() for c in letters) > 0.7 * len(letters):
                        s = re.sub(r"\b(Of|The|And|In|To|From|At|On|By|For|A|An)\b", lambda w: w.group().lower(),
                                   s.title()).replace("’S ", "’s ").replace("'S ", "'s ")
                        s = re.sub(r"\b[IVXLivxl]{2,}\b", lambda w: w.group().upper(), s[:1].upper() + s[1:])
                    pending.append(f"*{s.strip(' .')}*")
                    continue
                if s.startswith("[paragraph continues]"):
                    s = s[len("[paragraph continues]"):].strip()
                    prev = chapters.get(page) or chapters.get(str(int(page) - 1)) or []
                    if prev and not pending:
                        prev[-1] += " " + s
                        continue
                chapters.setdefault(page, []).append("\n".join(pending + [s]))
                pending = []
        books[f"Records of the Past {roman_out(vol)}"] = {
            c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in sorted(chapters.items(), key=lambda x: int(x[0]))}
    for name, ch in books.items():
        expect(len(ch) > 100, f"{name}: {len(ch)} pages")
    save("ancient_near_east/records_of_the_past.json", "ed. A. H. Sayce, Records of the Past, 2nd series (1888-1890)",
         books)


def stobaean_hermetica() -> None:
    """The Hermetic excerpts preserved by Stobaeus, trans. G. R. S. Mead, Thrice-Greatest Hermes vol. III (1906;
    sacred-texts' transcription): Mead's twenty-seven excerpts (Of Piety, ..., the Virgin of the World, the Sermon of
    Isis to Horus), chapter = excerpt, verse = Mead's numbered section. Mead's titles kept in italics; his source notes,
    comments and footnotes left out."""
    import html as _html
    base = "https://archive.sacred-texts.com/gno/th3/"
    idx = _get(base + "index.htm", "th3")
    out = {}
    for fname, title in re.findall(r'(?i)href="(th3\d\d\.htm)"[^>]*>\s*(Excerpt [IVXL]+\.[^<]*)<', idx):
        n = str(roman_to_int(re.match(r"Excerpt ([IVXL]+)", title).group(1)))
        t = _get(base + fname, "th3")
        body = t[t.find("</P>", t.find("tease.jpg")) + 4:]
        body = re.split(r'(?i)<h4[^>]*>\s*COMMENT|<h3[^>]*>\s*Footnotes|<hr>\s*<center>|<script|'
                        r'<p[^>]*>\s*<font[^>]*>\s*<a href="index', body)[0]
        body = re.sub(r'(?is)<a href="#fn_\d+">.*?</a>|<small>.*?</small>', "", body)
        verses, cur, head = {}, "1", None
        for m in re.finditer(r"(?is)<(h3)[^>]*>(.*?)</h3>|<p\b[^>]*>(.*?)(?=<p\b|</?h\d|$)", body):
            s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", m.group(2) or m.group(3) or ""))).strip()
            s = re.sub(r"^p\. \d+\s*", "", s).replace("\xa0", " ").strip()
            if not s or re.fullmatch(r"EXCERPT [IVXL]+\.?|[_\-—\s*.]+", s):
                continue
            if m.group(1):
                s = s.strip(" .")
                if s.startswith("[") and s.endswith("]") and s.count("[") == 1:
                    s = s[1:-1]
                s = re.sub(r"\b(Of|The|And|In|To|From)\b", lambda w: w.group().lower(), s.title())
                s = re.sub(r"\b[IVXivx]{1,4}\b", lambda w: w.group().upper(), s[:1].upper() + s[1:])
                head = "*" + s.replace("’S ", "’s ") + "*"
                continue
            k = re.match(r"(\d+)\.\s+", s)
            if k:
                cur, s = k.group(1), s[k.end():]
            if head:
                s, head = head + "\n" + s, None
            if cur in verses:                       # (a paragraph, or the rest of one cut by a page break)
                verses[cur] += ("\n" if re.search(r"[.!?:;’”\"\]—)]$", verses[cur]) else " ") + s
            else:
                verses[cur] = s
        out[n] = verses
    expect(sorted(map(int, out)) == list(range(1, 28)), f"Stobaean excerpts: {sorted(out)}")
    save("classical/stobaean_hermetica.json", "trans. G. R. S. Mead (1906)",
         {"Hermetic Excerpts from Stobaeus": {k: out[k] for k in sorted(out, key=int)}})


def _st_paged(base: str, folder: str, files: list) -> dict:
    """A sacred-texts book by its printed pages: {page: [paragraphs]}, headings (h1-h6) in italics before the
    paragraph they head, a paragraph cut by a page break ("[paragraph continues]") kept whole on the page it starts on,
    the footnotes, note marks and site furniture left out."""
    import html as _html
    chapters, page, pending = {}, None, []
    for fname in files:
        t = _get(base + fname, folder)
        body = re.sub(r"(?i)^\s*<hr\s*/?>\s*(</p>)?", "", t[re.search(r"(?i)</p>", t[t.find("tease.jpg"):]).end()
                                                         + t.find("tease.jpg"):])
        body = re.split(r'(?i)<h3[^>]*>\s*Footnotes|<script|<hr>\s*<center>', body)[0]
        body = re.sub(r'(?is)<a href="#fn_\d+">.*?</a>', "", body)
        body = re.sub(r"(?is)<tr\b.*?</tr>", lambda m: "<p>" + " ".join(
            re.sub(r"(?is)</?p\b[^>]*>", " ", c) for c in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", m.group())) + "</p>",
            body)
        for m in re.finditer(r'(?is)<a name="page_(\d+)">|<(h\d)\b[^>]*>(.*?)</h\d>|<p\b[^>]*>(.*?)(?=<p\b|</?h\d|$)',
                             body):
            if m.group(1):
                page = m.group(1)
                continue
            inner = m.group(3) if m.group(2) else m.group(4)
            pm = re.search(r'<a name="page_(\d+)">', inner)
            if pm:
                page = pm.group(1)
                inner = re.sub(r'(?is)<a name="page_\d+">.*?</a>', "", inner)
            s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", inner))).replace("\xa0", " ").strip()
            s = re.sub(r"^p\. [\divxlc]+\s*", "", s)
            if not s or re.fullmatch(r"[_\-—\s*.]+", s) or page is None:
                continue
            if m.group(2):
                letters = re.findall(r"[A-Za-z]", s)
                if letters and sum(c.isupper() for c in letters) > 0.7 * len(letters):
                    s = re.sub(r"\b(Of|The|And|In|To|From|At|On|By|For|A|An)\b", lambda w: w.group().lower(),
                               s.title()).replace("’S ", "’s ").replace("'S ", "'s ")
                    s = re.sub(r"\b[IVXLivxl]{2,}\b", lambda w: w.group().upper(), s[:1].upper() + s[1:])
                pending.append(f"*{s.strip(' .')}*")
                continue
            if s.startswith("[paragraph continues]"):
                s = s[len("[paragraph continues]"):].strip()
                prev = chapters.get(page) or chapters.get(str(int(page) - 1)) or []
                if prev and not pending:
                    prev[-1] += " " + s
                    continue
            chapters.setdefault(page, []).append("\n".join(pending + [s]))
            pending = []
    return {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in sorted(chapters.items(), key=lambda x: int(x[0]))}


def singer() -> None:
    """The Standard Prayer Book, trans. Simeon Singer (American edition, 1915; sacred-texts' transcription): the
    Ashkenazi daily, Sabbath, festival and occasional services in English (the Amidah, Shema, Kaddish, Grace after
    Meals, the Ethics of the Fathers...). Chapter = the printed page, as the book is cited ("Singer, p. 44"), a
    paragraph a verse; the front matter and footnotes left out."""
    base = "https://archive.sacred-texts.com/jud/spb/"
    idx = _get(base + "index.htm", "spb")
    files = sorted({f for f in re.findall(r'(?i)href="(spb\d\d\.htm)"', idx)} - {"spb00.htm", "spb01.htm", "spb02.htm"})
    pages = _st_paged(base, "spb", files)
    expect(len(pages) > 250, f"Singer: {len(pages)} pages")
    save("jewish/singer_prayer_book.json", "trans. Simeon Singer, The Standard Prayer Book (1915)",
         {"Standard Prayer Book": pages})


def roman_to_int(s: str) -> int:
    vals, total = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}, 0
    for i, c in enumerate(s):
        v = vals[c]
        total += -v if i + 1 < len(s) and vals[s[i + 1]] > v else v
    return total


def roman_out(n: int) -> str:
    return ["", "I", "II", "III", "IV", "V", "VI"][n]


def edessa() -> None:
    """Two Syriac works from tertullian.org (Roger Pearse's transcriptions): the Doctrine of Addai (Phillips, 1876), a
    paragraph a verse, Phillips's pages of the Syriac left out; and the Chronicle of Edessa (B. H. Cowper, Journal of
    Sacred Literature 1864), verse = the chronicle's numbered entry, with any paragraphs that follow an entry kept in it.
    Notes left out."""
    blocks = [(k, s.strip()) for k, s in _blocks(_tert_clean(_tertullian("addai_2_text.htm")))]
    start = next(i for i, (k, s) in enumerate(blocks) if s.startswith("THE letter of king Abgar"))
    end = next(i for i, (k, s) in enumerate(blocks) if i > start and re.match(r"1\.\s", s))
    addai = []
    for k, s in blocks[start:end]:
        s = re.sub(r"\s?\|\d+\s?", " ", s)
        s = re.sub(r"(?<=[A-Za-z.,;:!?\"'’)])\d+\b", "", s)                # (note numbers)
        s = re.sub(r"\s+", " ", s).strip()
        if s and not re.fullmatch(r"[-\s]+", s) and not s.startswith("[Footnotes"):
            addai.append(s)
    blocks = [(k, s.strip()) for k, s in _blocks(_tert_clean(_tertullian("chronicle_of_edessa.htm")))]
    start = next(i for i, (k, s) in enumerate(blocks) if s == "[Translation.]") + 1
    chron, n = {}, 0
    for k, s in blocks[start:]:
        s = re.sub(r"\s?\|\d+\s?", " ", s)
        m = re.match(r"(\d+)\.\s+", s)
        if m and int(m.group(1)) == n + 1:
            n += 1
            s = s[m.end():]
            chron[str(n)] = []
        elif m:                                                          # (the notes: numbering starts again)
            break
        s = re.sub(r"(?<=[A-Za-z.,;:!?\"'’)])\d+\b", "", s).strip()
        if n and s:
            chron[str(n)].append(s)
    expect(n > 100, f"Chronicle of Edessa: {n} entries")
    expect(len(addai) > 60, f"Doctrine of Addai: {len(addai)} paragraphs")
    save("patristics/edessa.json", "trans. George Phillips (1876); B. H. Cowper (1864)",
         {"Doctrine of Addai": {"1": {str(i): v for i, v in enumerate(addai, 1)}},
          "Chronicle of Edessa": {"1": {k: "\n".join(v) for k, v in chron.items()}}},
         {"Doctrine of Addai": "trans. George Phillips (1876)", "Chronicle of Edessa": "trans. B. H. Cowper (1864)"})


def theocritus() -> None:
    """Andrew Lang's prose translation (1880, Gutenberg 4775): Idylls I-XXX, a speech or paragraph a verse, each led by
    Lang's italic summary. Bion, Moschus and the epigrams in the same volume are left out."""
    from build_world_texts import gutenberg
    t = gutenberg(4775)
    t = t[t.find("IDYL I\n", t.find("THEOCRITUS AND HIS AGE")):t.find("\nEPIGRAMS\n", t.find("IDYL XXX\n"))]
    parts = re.split(r"(?m)^IDYL ([IVXL]+)\s*$", t)
    idylls = {}
    for num, body in zip(parts[1::2], parts[2::2]):
        paras = [p for p in _gparas(body) if p.upper() != p or len(p) > 80]
        idylls[str(roman(num))] = {str(i): v for i, v in enumerate(paras, 1)}
    expect(list(idylls) == [str(i) for i in range(1, 31)], f"Theocritus: {list(idylls)}")
    save("classical/theocritus.json", "trans. Andrew Lang (1880)", {"Idylls (Theocritus)": idylls})


_PLAYS = {8688: [("THE ACHARNIANS", "Acharnians"), ("THE KNIGHTS", "Knights"), ("PEACE", "Peace (Aristophanes)"),
                 ("LYSISTRATA", "Lysistrata")],
          8689: [("THE WASPS", "Wasps"), ("THE FROGS", "Frogs"), ("THE THESMOPHORIAZUSAE", "Thesmophoriazusae"),
                 ("THE ECCLESIAZUSAE", "Ecclesiazusae"), ("PLUTUS", "Plutus")]}


def aristophanes() -> None:
    """The Eleven Comedies (anonymous translation, Athenian Society 1912; Gutenberg 8688-8689): the nine plays the library
    lacked (it has Clouds and Birds from Perseus), one chapter each, a speech a verse. The translator's introductions,
    casts and notes are left out."""
    from build_world_texts import gutenberg
    books = {}
    for n, plays in _PLAYS.items():
        t = gutenberg(n)
        for head, name in plays:
            end = t.find(f'FINIS OF "{head}"')
            if end < 0:
                end = t.find(f'FINIS OF "{head.title()}"')
            expect(end > 0, f"Aristophanes: no end for {head}")
            start = t.find("*       *       *       *       *", t.rfind("DRAMATIS PERSONAE", 0, end))
            body = t[start:end]
            paras = _gparas(body)
            while paras and (paras[0].upper() == paras[0] or paras[0] in ("or",) or len(paras[0]) < 40
                             and not re.match(r"[A-Z][A-Z .']+\.", paras[0])):
                paras.pop(0)
            expect(len(paras) > 150, f"Aristophanes: {name}: {len(paras)} speeches")
            books[name] = {"1": {str(i): v for i, v in enumerate(paras, 1)}}
    save("classical/aristophanes_more.json", "trans. anonymous (Athenian Society, 1912)", books)


def romances() -> None:
    """The Greek Romances (Bohn, 1855; Gutenberg 55406): Heliodorus's Ethiopics and Longus's Daphnis and Chloe (older
    translations Rowland Smith revised) and Achilles Tatius's Clitophon and Leucippe (his own), a chapter a book, a paragraph a verse. Notes and prefaces left out."""
    from build_world_texts import gutenberg
    t = gutenberg(55406)
    a = t.find("THE ADVENTURES OF THEAGENES AND CHARICLEA.", t.find("SUMMARY.[1]", t.find("ACHILLES TATIUS.", t.find("SUMMARY."))))
    b = t.find("THE LOVES OF DAPHNIS AND CHLOE.", t.find("PREFACE.", a))
    c = t.find("ACHILLES TATIUS.", b)
    end = t.find("THE END.", t.find("BOOK VIII.", c))
    books, sources = {}, {}
    for name, block, trans in (("Ethiopics", t[a:t.rfind("THE END.", a, b)], "older translation revised by Rowland Smith (1855)"),
                               ("Daphnis and Chloe", t[b:t.rfind("THE END.", b, c)], "older translation revised by Rowland Smith (1855)"),
                               ("Clitophon and Leucippe", t[c:end], "trans. Rowland Smith (1855)")):
        parts = re.split(r"(?m)^BOOK ([IVX]+)\.\s*$", block)
        chapters = {"1": _gparas(parts[0])[1:]} if len(_gparas(parts[0])) > 1 else {}
        for num, body in zip(parts[1::2], parts[2::2]):
            chapters[str(roman(num))] = _gparas(body)
        chapters = {k: v for k, v in chapters.items() if v}
        books[name] = {k: {str(i): p for i, p in enumerate(v, 1)} for k, v in chapters.items()}
        sources[name] = trans
    expect([len(books[k]) for k in books] == [10, 4, 8], f"Romances: {[len(books[k]) for k in books]}")
    save("classical/greek_romances.json", "Bohn's Greek Romances (1855)", books, sources)


def ptahhotep() -> None:
    """Battiscombe Gunn's translation (1906, Gutenberg 30508) of the Instruction of Ptah-hotep, with the Instruction of
    Ke'gemni and, from his appendix, of Amenemhe'et. Ptah-hotep by Gunn's sections: verse 0 his opening paragraphs A and
    B, verses 1-43 the maxims, his closing paragraphs C and D kept in italics after 37 and 43."""
    from build_world_texts import gutenberg
    t = gutenberg(30508)
    i = t.find("THE INSTRUCTION OF PTAH-HOTEP", t.find("CROYDON"))
    j = t.find("THE INSTRUCTION OF KE'GEMNI", i)
    k = t.find("THE INSTRUCTION OF AMENEMHE'ET", j)
    out = {}
    for name, block in (("The Instruction of Ptah-hotep", t[i:j]), ("The Instruction of Ke'gemni", t[j:t.find("APPENDIX", j)]),
                        ("The Instruction of Amenemhe'et", t[k:t.find("AN EXPLANATION OF NAMES", k)])):
        block = block[:block.find("IT IS FINISHED")]
        verses, cur = {}, None
        for p in _gparas(block)[2 if name.endswith("Ptah-hotep") else 1:]:   # (title; Gunn's summary of topics)
            m = re.match(r"([A-D]|\d+)\.\s+", p)
            if m and m.group(1).isdigit():
                cur = m.group(1)
                verses[cur] = p[m.end():]
            elif m:
                label = f"*{m.group(1)}.* {p[m.end():]}"
                if cur is None:
                    verses["0"] = (verses["0"] + "\n" if "0" in verses else "") + label
                else:
                    verses[cur] += "\n" + label
            elif cur is None and name.endswith("Ptah-hotep"):
                verses["0"] = (verses["0"] + "\n" if "0" in verses else "") + p
            elif cur is None:
                cur = "1"
                verses[cur] = p
            else:
                verses[cur] += "\n" + p
        out[name] = {"1": verses}
    expect(len(out["The Instruction of Ptah-hotep"]["1"]) == 44, "Ptah-hotep: 43 maxims")
    save("ancient_near_east/ptahhotep.json", "trans. Battiscombe G. Gunn (1906)", out)


# ── Cory, Ancient Fragments ────────────────────────────────────────────────

def _get(url: str, folder: str) -> str:
    import urllib.request
    path = ROOT / "scripts" / ".cache" / folder / url.rstrip("/").split("/")[-1]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            url, headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=60).read())
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


_CORY = ["The Theology of the Phoenicians, from Sanchoniatho", "Berossus, from Alexander Polyhistor",
         "Berossus, from Apollodorus", "Berossus, from Abydenus", "Berossus, from Josephus etc.",
         "Megasthenes, from Abydenus", "Supplemental Fragments and Extracts", "The Chaldaean Oracles of Zoroaster",
         "Hermetic Fragments", "Orphic Fragments", "Pythagorean Fragments", "The Theogonies"]


def cory() -> None:
    """I. P. Cory's Ancient Fragments (1832; sacred-texts' archive, transcribed by Christopher M. Weimer): its twelve
    sections as chapters (1 Sanchoniatho, 2-5 Berossus, 6 Megasthenes, 7 the supplemental fragments, 8 the Chaldaean
    Oracles, 9 Hermetic, 10 Orphic, 11 Pythagorean, 12 the Theogonies), a fragment a verse under Cory's italic
    heading. Cory's introductory dissertation and notes, and the Greek beside his verse translations, are left out."""
    import html as _html
    chapters = {}
    for n in range(1, 13):
        t = _get(f"https://archive.sacred-texts.com/cla/af/af{n:02d}.htm", "cory")
        t = t[t.find("<HR", t.upper().find("<BODY")):]
        cut = t.find("footnotes=")
        t = t[:cut if cut > 0 else len(t)]
        t = t[:t.rfind("<HR")]
        t = re.sub(r"(?is)<a name=\"fr_\d+\"></a>\s*<a href=\"#note_\d+\">.*?</a>", "", t)
        t = re.sub(r"(?is)<small>(.*?)</small>", lambda m: m.group(1).lower(), t)
        t = re.sub(r"(?is)<td[^>]*>(.*?)</td>",                       # (the Greek column beside a verse translation)
                   lambda m: "" if len(re.findall(r"&#9[0-9]{2};|&#8[0-9]{3};", m.group(1))) > 20 else m.group(0), t)
        t = re.sub(r"(?is)<p>(?:&nbsp;|\s)*(<h3)", r"\1", t)
        verses, cur, numbered = [], None, False
        for piece in re.split(r"(?i)(?=<(?:h2|h3|p|tr)\b)", t):
            m = re.match(r"(?i)<(h2|h3|p|tr)\b", piece)
            if not m:
                continue
            kind = m.group(1).lower()
            cells = re.findall(r"(?is)<td[^>]*>(.*?)(?=<td|</tr|$)", piece) if kind == "tr" else [piece]
            text = []
            for c in cells:
                c = re.sub(r"(?i)<br\s*/?>", "\x00" if kind == "h3" else "\n", c)
                c = re.sub(r"\x00\s*", ": ", re.sub(r"(?<=[:.,;])\s*\x00", " ", c)) if kind == "h3" else c
                c = _html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ")
                c = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in c.splitlines() if line.strip())
                if c:
                    text.append(c)
            if kind == "h2" or not text:
                continue                                        # (h2: the page title, the chapter's name)
            if kind == "h3":
                head = re.sub(r"\b(Of|The|And|From|In|To|A|By|On)\b", lambda w: w.group(1).lower(),
                              " ".join(text[0].split()).title()).replace("'S", "'s")
                cur, numbered = [f"*{head[0].upper() + head[1:]}*"], False
                verses.append(cur)
                continue
            if kind == "tr" and re.fullmatch(r"\d+\.", text[0]):     # (a numbered oracle or fragment: its own verse,
                if numbered or cur is None:                         #  the first under a heading keeping the heading)
                    cur = []
                    verses.append(cur)
                numbered = True
                cur.append(text[0] + " " + "\n".join(text[1:]))
                continue
            if cur is None or kind == "p" and not numbered and not (len(cur) == 1 and cur[0].startswith("*")):
                cur = []                                        # (prose: a paragraph a verse, the heading on the first)
                verses.append(cur)
            cur.append(" ".join(text) if kind == "tr" else text[0])
        verses = ["\n".join(v) for v in verses if v and not (len(v) == 1 and v[0].startswith("*"))]
        expect(verses, f"Cory {n}: empty")
        chapters[str(n)] = {str(i): v for i, v in enumerate(verses, 1)}
    save("classical/cory_ancient_fragments.json", "ed. and trans. I. P. Cory (1832)",
         {"Ancient Fragments (Cory)": chapters})


# ── Callimachus ────────────────────────────────────────────────────────────

def callimachus() -> None:
    """Callimachus's six Hymns in A. W. Mair's Loeb (1921), from theoi.com: line-chunked like the library's Aratus (Mair's
    same volume), a paragraph keyed hymn.first-Greek-line ("Hymns (Callimachus) 1.4"). Mair's notes left out."""
    import html as _html
    import json as _json
    chapters = {}
    for page in ("CallimachusHymns1.html", "CallimachusHymns2.html"):
        t = _get(f"https://www.theoi.com/Text/{page}", "theoi")
        t = t[t.find("TRANSLATED BY A. W. MAIR"):]
        t = re.sub(r"(?is)<sup>.*?</sup>", "", t)
        hymn = None
        for m in re.finditer(r"(?is)<(h3|p)\b[^>]*>(.*?)</\1>", t):
            tag, body = m.group(1).lower(), m.group(2)
            body = re.sub(r"(?is)<(i|em)>(.*?)</\1>", r"*\2*", body)
            s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", body))).strip()
            if tag == "h3":
                h = re.match(r"HYMN ([IVX]+)\.", s)
                if not h:
                    break                                   # (the notes)
                hymn = roman(h.group(1))
                continue
            line = re.match(r"\[(\d+)\]\s*", s)
            if hymn and line:
                chapters[f"{hymn}.{line.group(1)}"] = {"1": s[line.end():]}
    expect(len({c.split(".")[0] for c in chapters}) == 6, "Callimachus: not six hymns")
    path = ROOT / "data" / "classical" / "callimachus.json"
    path.write_text(_json.dumps({"source": "trans. A. W. Mair (1921)", "line_chunked": ["Hymns (Callimachus)"],
                                 "books": {"Hymns (Callimachus)": chapters}}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    print(f"  classical/callimachus.json: Hymns (Callimachus): {len(chapters)} passages")


def apollonius() -> None:
    """Apollonius of Rhodes' Argonautica in R. C. Seaton's Loeb (1912), from theoi.com, whose paragraphs carry the Greek
    line each begins at: line-chunked like Callimachus, a paragraph keyed book.first-line ("Argonautica of Apollonius
    1.493" finds the paragraph holding that line). Seaton's notes left out. Three of theoi's line numbers are misprinted
    (3.383 after 3.471, 3.388 after 3.828, 4.204 after 4.253): those paragraphs are kept with the one before rather than
    given a guessed number."""
    import html as _html
    import json as _json
    chapters = {}
    for book in range(1, 5):
        t = _get(f"https://www.theoi.com/Text/ApolloniusRhodius{book}.html", "theoi")
        t = t[t.find("TRANSLATED BY R. C. SEATON"):]
        t = re.sub(r"(?is)<sup>.*?</sup>", "", t)
        for m in re.finditer(r"(?is)<p\b[^>]*>(.*?)</p>", t):
            body = re.sub(r"(?is)<(i|em)>(.*?)</\1>", r"*\2*", m.group(1))
            s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", body))).strip()
            line = re.match(r"\[(\d+)\]\s*", s)
            if not line:
                if chapters and re.search(r"(?i)footnotes|notes|bibliography", s[:40]):
                    break
                continue
            n, last = int(line.group(1)), max((int(c.split(".")[1]) for c in chapters if c.startswith(f"{book}.")),
                                              default=0)
            if n <= last:                             # (a misprinted line number: kept with the paragraph before)
                chapters[f"{book}.{last}"]["1"] += " " + s[line.end():]
                continue
            chapters[f"{book}.{n}"] = {"1": s[line.end():]}
    expect(len({c.split(".")[0] for c in chapters}) == 4 and len(chapters) > 300,
           f"Apollonius: {len(chapters)} passages")
    path = ROOT / "data" / "classical" / "apollonius_argonautica.json"
    path.write_text(_json.dumps({"source": "trans. R. C. Seaton (1912)", "line_chunked": ["Argonautica of Apollonius"],
                                 "books": {"Argonautica of Apollonius": chapters}}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    print(f"  classical/apollonius_argonautica.json: {len(chapters)} passages")


# ── Egeria ─────────────────────────────────────────────────────────────────

def egeria() -> None:
    """The Pilgrimage of Etheria (Egeria), trans. M. L. McClure and C. L. Feltoe (1919; CCEL, transcribed by A. K. M.
    Adam): the translators' thirty section headings as chapters, a paragraph a verse. Their edition has no chapter
    numbers of the Latin text, so citations by Geyer's chapters can't be matched here. The footnotes (Scripture
    references, mostly) are left out."""
    import html as _html
    t = _get("https://www.ccel.org/m/mcclure/etheria/etheria.htm", "egeria")
    t = t.replace("\r\n", "\n")
    t = t[t.find('<P CLASS="MH">THE PILGRIMAGE OF ETHERIA'):t.rfind('<P CLASS="TH">')]
    pages = re.split(r"(?i)<hr>\s*<\d+>", t)
    body = []
    for pg in pages:
        m = re.search(r"(?im)^[\s\x1b]*(?:<sup>\d+</sup>|\{footnote continu)", pg)   # (the page's notes)
        body.append(re.sub(r"(?i)(?:\s|<p>|<br>)+$", "", pg[:m.start()] if m else pg))
    t = body[0]
    for pg in body[1:]:                                     # (a sentence running over the page joined up again)
        pg = re.sub(r"(?i)^(?:\s|<p>)+", "", pg)
        end = re.sub(r"<[^>]+>", "", t).rstrip()
        t += "\n\n" + pg if re.search(r"[.!?:\"'\u201d\u2019)\]]$", end) or pg[:1].isupper() and end.endswith(".") else " " + pg
    t = re.sub(r"(?i)<sup>\d+</sup>", "", t).replace("\x1b", "")
    t = re.sub(r"(?<=[A-Za-z,;])[1-9](?=[\s,.;:])", "", t)      # (note numbers the transcription left unmarked: "Faran,4")
    t = re.sub(r'(?is)<p class="MH">.*?</p>', "", t)
    t = re.sub(r"(?is)<font[^>]*>\s*<i>\(Much is wanting\.\)</i>\s*</font>", "\n\n(*Much is wanting.*)\n\n", t)
    t = re.sub(r"(?i)<br>\s*\n\s*\n", "\n\n", t)           # (a paragraph's end)
    t = re.sub(r"(?i)<p>\s*\n\s*\n", "\n\n", t)
    t = re.sub(r"(?i)</?i>", "*", t)
    t = _html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    chapters, cur, part = {}, None, ""
    for p in re.split(r"\n\s*\n", t):
        p = re.sub(r"\s+", " ", p).strip()
        p = re.sub(r"\*\s+([^*]+?)\s+\*", r"*\1*", p).replace("**", "")
        if not p or re.fullmatch(r"[IVX]+", p):           # (Part II's section numerals: its sections are chapters)
            continue
        if p == "JERUSALEM":
            part = "*Part II: Jerusalem*\n"                 # (the second part's title, over its first section)
            continue
        if re.fullmatch(r"[A-Z][A-Z ,.'()-]{4,90}", p) and not p.startswith(". ."):
            head = re.sub(r"\b(Of|The|To|And|At|Into|In)\b", lambda w: w.group(1).lower(),
                          re.sub(r"^[IVX]+\s+", "", p).title()).replace("'S ", "'s ")
            head = re.sub(r"(^|\. )([a-z])", lambda w: w.group(1) + w.group(2).upper(), head)
            cur = str(len(chapters) + 1)
            chapters[cur] = [f"{part}*{head}*"]
            part = ""
            continue
        if cur is None:
            continue                                        # ("Much is wanting": the translators' note before the text)
        if len(chapters[cur]) == 1 and chapters[cur][0].endswith("*"):
            chapters[cur][0] += "\n" + p
        else:
            chapters[cur].append(p)
    expect(len(chapters) == 32, f"Egeria: {len(chapters)} sections")
    save("patristics/egeria.json", "trans. M. L. McClure and C. L. Feltoe (1919)",
         {"Pilgrimage of Egeria": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}})


# ── Eusebius, Praeparatio Evangelica ───────────────────────────────────────

def praeparatio() -> None:
    """Gifford's translation (1903; tertullian.org, transcribed by Roger Pearse) of all fifteen books, keyed book.chapter
    by Gifford's chapters, a paragraph a verse; chapter b.0 is the opening of a book before its first chapter (Book 13's
    preface). Gifford's contents lists, page references and notes are left out; his bracketed marginal names of the
    authors quoted ("[PORPHYRY]") are kept, in italics. Book 13 has no chapter 20 heading in the transcription (the
    Phaedrus passage is cut there), so that text stays in 13.19. Replaces the two-chapter scrape that was in
    eusebius_of_caesarea.json."""
    chapters = {}
    for n in range(1, 16):
        t = _tertullian(f"eusebius_pe_{n:02d}_book{n}.htm")
        m = re.search(r'(?i)<a name="?#?1"?>', t)
        expect(m is not None, f"Praeparatio {n}: no notes")
        t = _tert_clean(t[:t.rfind("<", 0, m.start())])
        listed, cur, lead = 0, 0, []
        started = False
        for kind, p in _blocks(t):
            p = p.replace("\xa0", " ").strip()
            c = re.match(r"CHAPTER[,\s]+([IVXLC]+)\b[.\s]*(?:-+\s*[^a-z]*$)?", p)    # (Book 15: "CHAPTER XXIV ---- OF ...")
            if not started:
                if re.match(r"BOOK [IVX]+$", p):
                    started = True
                continue
            if c and cur == 0 and roman(c.group(1)) == 2 and lead:     # (Book 8: its chapter I is headed "PREFACE")
                chapters[f"{n}.1"], lead, cur = lead, [], 1
            if c and (roman(c.group(1)) == cur + 1 or (n, cur) == (13, 19) and roman(c.group(1)) == 21):
                cur = roman(c.group(1))             # (13.20 has no heading in the transcription: its text runs on in 13.19)
                chapters[f"{n}.{cur}"] = []
                rest = p[c.end():].strip()
                if rest:
                    chapters[f"{n}.{cur}"].append(rest)
                continue
            if cur == 0:
                r = re.match(r"([IVXLC]+)\.?\s", p)
                if r:
                    listed = max(listed, roman(r.group(1)))
                elif re.search(r"\bp\.?\s*\d+\s*[a-d]?$", p):          # (a contents line without its numeral)
                    pass
                elif p == "CONTENTS":
                    pass
                elif _caps(p):
                    lead.append(f"*{p[0] + p[1:].lower()}*")
                elif p not in ("CONTENTS", "PREFACE") and not re.fullmatch(r"p\.?\s*\d+\s*[a-d]?(?:\s*\d+)?", p):
                    lead.append(p)
                continue
            p = re.sub(r"^\[([A-Z][A-Z .'-]+)\]\s*", lambda x: f"*[{x.group(1).title()}]* ", p)
            chapters[f"{n}.{cur}"].append(p)
        expect(cur == listed and cur > 0, f"Praeparatio {n}: {cur} chapters, {listed} in its contents")
        if lead:
            chapters[f"{n}.0"] = lead
    chapters = dict(sorted(chapters.items(), key=lambda kv: tuple(map(int, kv[0].split(".")))))
    save("patristics/praeparatio_evangelica.json", "trans. E. H. Gifford (1903)",
         {"Praeparatio Evangelica": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items() if vs}})


def _ia(ident: str) -> str:
    """An archive.org item's OCR text (cached)."""
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "ia" / f"{ident}.txt"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            f"https://archive.org/download/{ident}/{ident}_djvu.txt",
            headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=120).read())
    return path.read_text(encoding="utf-8")


def porphyry() -> None:
    """Mark the Deacon's Life of Porphyry, Bishop of Gaza, trans. G. F. Hill (Oxford, 1913; archive.org
    lifeofporphyrybi00marcuoft, OCR checked against the scans): the 103 chapters of the Teubner text, which Hill
    numbers in the margin (at the line's start on a left-hand page, at its end on a right-hand one), a paragraph a
    verse. Hill's footnotes and the Teubner page marks ("T 9") are left out."""
    t = _ia("lifeofporphyrybi00marcuoft")
    a = t.index("IT  is  a  good  thing  to  behold")
    b = t.index("NOTES", t.index("ever  and  ever.     Amen.", a))
    chapters, cur, n = {}, [], 1
    para: list[str] = []
    # chapters whose number the OCR lost or misread, by their first words (checked against the scans)
    manual = {"And on a day meeting him on the steps": 5, "But after the tenth day came the admirable": 63,
              "And this marvel came also unto the hearing": 67, "But after a few days Saint Porphyry remem": 100,
              "note all that was said and disputed": 88}

    def flush_para():
        if para:
            text = " ".join(para)
            text = re.sub(r"(\w)- (\w)", r"\1\2", text)
            text = re.sub(r" [\\/](?= )", "", text).replace("f eareth", "feareth")
            cur.append(text)
            para.clear()

    def num_of(x: str) -> int | None:
        x = x.replace(" ", "").replace("!", "1").replace("°", "0")
        return int(x) if x.isdigit() else None

    in_notes = False
    # (a reader's underlinings and marks in the scanned copy, read against the scans)
    for k, v in {"^ch^n^e^that": "by chance that", "^manner": "manner", "doT36": "do T36", "T<i4": "T44"}.items():
        t = t.replace(k, v)
    for raw in t[a:b].split("\n"):
        s = re.sub(r"\s+", " ", raw).strip()
        if not s:
            if para and re.search(r"[.!?'’]$", para[-1]):
                flush_para()
            in_notes = False
            continue
        if re.fullmatch(r"(?:\S{1,4} ){0,3}(?:Life of P ?orphyry|Bishop ?of ?G\S{1,4})(?: \S{1,4}){0,3}\W*", s):
            in_notes = False                # (a running head)
            continue
        if in_notes or re.match(r"[\d*a-z]{1,2} (?:\d )?\[?(?:Cp\.|\[\d\] [A-Z][a-z]+ [ivxlc]+\.|[A-Z][a-z]*\.? [ivxlc]+\.|Ps\.|Num\.|"
                                r"Isa\.|Acts|Tit\.|Prov\.|Matt\.)", s) \
                or re.fullmatch(r"\[?[A-Z][a-z]*\. [ivxlc]+\. \d+\.\]?", s) or re.match(r"\d [a-z] [A-Z][a-z]+\. [ivxlc]+\.", s):
            in_notes = True                 # (the footnotes, to the page's end)
            continue
        s = re.sub(r"\s?\b546[-.]20 [a-hG]\b", "", s).strip()
        if not s or re.fullmatch(r"[a-h] ?2|\d+[A-Z]-\d+|t|\d{1,3}", s) or s.startswith("THE LIFE OF SAINT") or s == "BISHOP OF GAZA":
            continue                        # (signature marks)
        s = re.sub(r"^(?:T ?[\dioa]{1,3}|T [a-z]) ?(?=[a-zA-Z])|(?<=\S) (?:T ?[\dioa]{1,3}|T [a-z])$", "", s)  # (Teubner pages)
        num = None
        m = re.match(r"((?:\d|!) ?\d?\d?) (?=\S)", s)
        if m and num_of(m.group(1)) == n + 1:
            num, s = n + 1, s[m.end():]
        m = re.search(r" (\d ?\d?\d?|\d°)$", s)
        if m and num_of(m.group(1)) is not None:
            if num_of(m.group(1)) == n + 1:
                num = n + 1
            s = s[:m.start()]               # (else a footnote mark)
        for k, v in manual.items():
            i = s.find(k)
            if 0 <= i <= 6 and v == n + 1:
                num, s = v, s[i:]
        if num:
            # a chapter can begin inside a line, after the sentence that ends the chapter before
            last = (para[-1] if para else cur[-1] if cur else ".")
            if s[:1].islower() or not re.search(r"[.!?'’:]$", last):
                parts = re.split(r"(?<=[.!?’'])\s+(?=[A-Z‘'])", s)
                if len(parts) > 1:
                    para.append(" ".join(parts[:-1]))
                    s = parts[-1]
            flush_para()
            chapters[str(n)] = cur
            cur, n = [], num
        s = re.sub(r"^(?=\S*[\d\\/%&$^<>])\S{1,3} (?=\S)|(?<=\S) (?=\S*[\d\\/%&$^<>])\S{1,3}$", "", s)  # (margin specks)
        s = re.sub(r" [\\/%&] ", " ", s)
        s = re.sub(r"(?<=[a-z,;:.!?'’)])(?: ?\d| \*)(?= |$)", "", s)       # (footnote marks)
        s = re.sub(r"(?<=[a-z,;:]) [\d*]{1,2}(?= )", "", s)
        s = re.sub(r"\s+([,;:.!?])", r"\1", s)
        if s:
            para.append(s)
    flush_para()
    chapters[str(n)] = cur
    expect(n == 103 and len(chapters) == 103, f"Life of Porphyry: reached chapter {n}, {len(chapters)} chapters")
    out = {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}
    save("patristics/life_of_porphyry.json", "Mark the Deacon, trans. G. F. Hill (1913)", {"Life of Porphyry": out})


def barlaam() -> None:
    """Barlaam and Ioasaph, ascribed to John of Damascus, trans. G. R. Woodward and H. Mattingly (Loeb, 1914; Project
    Gutenberg 749): the introduction as chapter 0 and the forty chapters, a paragraph a verse."""
    t = _get("https://www.gutenberg.org/cache/epub/749/pg749.txt", "gutenberg").replace("\r", "")
    a = t.index("\nINTRODUCTION\n", t.index("BARLAAM AND IOASAPH\n\nAN EDIFYING STORY"))
    b = t.index("End of Project Gutenberg's Barlaam")
    parts = re.split(r"(?m)^(INTRODUCTION|[IVXL]+\.|X)\s*$", t[a:b])
    chapters = {}
    for i in range(1, len(parts), 2):
        c = "0" if parts[i] == "INTRODUCTION" else str(roman(parts[i].rstrip(".")))
        paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", parts[i + 1])]
        chapters[c] = {str(k): p for k, p in enumerate((p for p in paras if p), 1)}
    expect(list(chapters) == [str(k) for k in range(41)], f"Barlaam: {list(chapters)}")
    save("patristics/barlaam_and_ioasaph.json", "trans. G. R. Woodward and H. Mattingly (1914)",
         {"Barlaam and Ioasaph": chapters})


def censorinus() -> None:
    """Censorinus, De Die Natali, trans. William Maude (New York, 1900; elfinspell.com's transcription). Maude
    translates only chapters 12-24 (music, the music of the spheres, the stages of life, the great year, the calendar,
    the day); he numbers them I-XIII with the Latin chapter in brackets, and the Latin numbering, by which Censorinus is
    cited ("De Die Natali, 18"), is kept here. A paragraph a verse; Maude's footnotes left out."""
    import html as _html
    base = "https://elfinspell.com/ClassicalTexts/Maude/Censorinus/"
    chapters = {}
    for fname in ("DeDieNatale-Part1.html", "DeDieNatale-Part2.html"):
        t = _get(base + fname, "censorinus")
        body = re.split(r"(?i)<H2>\s*FOOTNOTES", t)[0]
        body = re.sub(r'(?is)<A name="topref\d+"[^>]*>.*?</A>|<SPAN CLASS="pagenum">.*?</SPAN>', "", body)
        parts = re.split(r'(?i)<H2><A NAME="chap(\d+)"></A>', body)
        for k in range(1, len(parts), 2):     # (Maude's chapter n is the Latin n + 11; the transcription's
            head, _, rest = parts[k + 1].partition("</H2>")   # bracketed numbers slip at IX and X)
            n = int(parts[k]) + 11
            title = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", head.split("(", 1)[1].split(")", 1)[1])))
            title = re.sub(r"(?<!^)\b(Of|The)\b", lambda w: w.group().lower(), title.strip(" .").title())
            paras = []
            for p in re.findall(r"(?is)<P>(.*?)</P>", rest):
                s = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", p))).replace("\xa0", " ").strip()
                if s:
                    paras.append(s.replace("Thisis why", "This is why"))
            paras[0] = f"*{title}*\n" + paras[0]
            chapters[str(n)] = {str(i): v for i, v in enumerate(paras, 1)}
    expect(list(chapters) == [str(k) for k in range(12, 25)], f"Censorinus: {list(chapters)}")
    save("classical/censorinus.json", "trans. William Maude (1900)", {"De Die Natali": chapters})


def nicomachus() -> None:
    """Nicomachus of Gerasa, Introduction to Arithmetic, trans. Martin Luther D'Ooge (University of Michigan Studies,
    1926; archive.org nicomachus-introduction-to-arithmetic, OCR): the translation's two books, chapter "book.chapter"
    as the work is cited ("Arith. Intr. 1.6"), a paragraph a verse (the OCR keeps too few of D'Ooge's margin section
    numbers to number by them). The footnotes (set in smaller type: longer lines, a note mark first), running heads and
    note marks are left out; the number tables, which the OCR scrambles, are marked "[Table not reproduced.]"."""
    t = _ia("nicomachus-introduction-to-arithmetic")
    a = t.index("\nBOOK I \n", t.index("TRANSLATION OF THE INTRODUCTION TO ARITHMETIC"))
    b = re.compile(r"\nPART I\S* \n").search(t, a).start()       # (Part III: the notes and glossary)
    head = re.compile(r"(?:\S{1,4} )?NICOMACHUS OF GERASA|TRANSLATION: BOOK I+ \S+|\S{3}|.*(?:Original from|Digitized by|"
                      r"OF MICHIGAN|by Google|GOORTE).*|.{0,3}")
    note = re.compile(r"(?:\d{1,2} ?|[?!*'‘’\"]+ ?)(?=[A-Z(‘'\"*+])|1 rots dws|The reference is to Homer")
    chapters, book, chap = {}, 0, None
    for i, piece in enumerate(re.split(r"\n(BOOK I+|CHAPTER [IVXL]+) \n", t[a - 1:b])[1:]):
        if i % 2 == 0:
            if piece.startswith("BOOK"):
                book, chap = piece.count("I"), None
            else:
                chap = f"{book}.{roman(piece.split()[1])}"
            continue
        if chap is None:
            continue
        paras_out, in_notes = [], False
        for p in re.split(r"\n\s*\n", piece):
            lines = [re.sub(r"\s+", " ", x).strip() for x in p.split("\n") if x.strip()]
            lines = [x for x in lines if not re.fullmatch(r".{0,3}|[^a-z]{0,6}", x)]      # (specks)
            if not lines:
                continue
            if any(head.fullmatch(x) for x in lines):
                in_notes = False            # (a page break: running head, page number, library stamp)
                continue
            text = " ".join(lines)
            if re.search(r"^1 rots dws|The reference is to Homer|^Lam!$", text) \
                    or (note.match(lines[0]) and (max(map(len, lines)) > 80 or len(text) < 70)) \
                    or sum(len(x) > 80 for x in lines) * 2 > len(lines):
                in_notes = True             # (the footnotes, to the page's foot)
            if in_notes:
                continue
            lines[0] = re.sub(r"^\d{1,2} (?=[A-Z‘])", "", lines[0])                 # (section numbers)
            lines = [re.sub(r"(?<=[a-z,;:.’)]) \d{1,2}$", "", x) for x in lines]
            s = re.sub(r"(\w)- (\w)", r"\1\2", " ".join(lines))
            s = re.sub(r" ' (?=\w)| \* (?=\w)|(?<=[a-z,])[?!*'‘] (?=[a-z])", " ", s)  # (note marks)
            s = re.sub(r"(?<=[a-z,;])[?!*'](?= )", "", s)
            s = re.sub(r"\s?\*?[®°]+|(?<=\w)\*(?=\W)", "", s)
            q = []                           # (a ” with no “ open before it is a note mark)
            for ch in s:
                if ch == "”" and q.count("“") <= q.count("”"):
                    continue
                q.append(ch)
            s = re.sub(r"\s+", " ", "".join(q)).strip()
            s = re.sub(r"(?<=[.,;:’])[*?!]+(?=\s|$)|(?<=\w)[*!]+(?=[\s’,.;:])| [?!*] (?=[a-z])", lambda m: " " if
                       m.group().startswith(" ") else "", s)
            s = re.sub(r" [?!*] (?=[A-Z])", ". " if False else " ", s).replace(" ,", ",")
            toks = s.split()
            words = [w for w in toks if re.fullmatch(r"[‘“(]*[A-Za-z][a-z’'\-]*[a-z]?[’”),.;:?!]*", w)]
            if len(toks) > 6 and len(words) < 0.6 * len(toks):
                s = "[Table not reproduced.]"   # (the number tables, which the OCR scrambles)
            if paras_out and (s[:1].islower() or not re.search(r"[.!?:’”)]$", paras_out[-1])):
                paras_out[-1] += " " + s    # (a paragraph cut by a page break)
            else:
                paras_out.append(s)
        fixed = []
        for s in paras_out:                 # (notes the page layout ran into the text, read against the scan)
            s = re.sub(r",? 1 xal edOds.*?is omitted by Codex G\.", ",", s)
            s = s.replace("[Table not reproduced.] [Table not reproduced.] OF, ; mei (sm+5™) = 6m, ", "")
            s = re.sub(r"Pyramids numerically represented : .*?Third Pyramid ", "[Figure not reproduced.] ", s)
            s = re.sub(r" a_a—5b The harmonic proportion is .*?extremes and differences respectively\.", "", s)
            s = re.sub(r"^10 ©0\. |^! See I\. 19\. 2 and the note.*$", "", s)
            s = re.sub(r"(?<=[a-z.,])\"(?= )|(?<=[a-z.])!'(?= )", "", s)
            s = re.sub(r"\bI(?=\d)|(?<=\d)I\b", "1", s)            # (figures the OCR misread)
            s = re.sub(r"\b(?:ro|Io)\b", "10", s)
            s = re.sub(r"(?<=[\d,] )g\b|\bg(?=[,:;.]? ?\d)", "9", s)
            s = re.sub(r"(\d)(or|and|is)\b", r"\1 \2", s)
            s = re.sub(r"\b6?1s\b", lambda m: "6 is" if m.group().startswith("6") else "is", s)
            for k, v in {"1m": "in", "1f": "if", "0n": "on", "1o": "10", "9g": "9", "4g": "49", "Is": "is"}.items():
                s = re.sub(rf"(?<=[\w,] ){k}\b" if k == "Is" else rf"\b{k}\b", v, s)
            s = re.sub(r"^(?:9o|t) (?=[A-Z])| \| | l4o \+10 = 2% 25\.", " ", s).replace("Buton", "But on")
            s = re.sub(r"(\[Table not reproduced\.\] )+\[Table not reproduced\.\]", "[Table not reproduced.]", s)
            if s.strip():
                fixed.append(s.strip())
        chapters[chap] = {str(k): v for k, v in enumerate(fixed, 1)}
    want = [f"1.{i}" for i in range(1, 24)] + [f"2.{i}" for i in range(1, 30)]
    expect(list(chapters) == want, f"Nicomachus: {list(chapters)}")
    save("classical/nicomachus_arithmetic.json", "trans. Martin Luther D'Ooge (1926)",
         {"Introduction to Arithmetic": chapters})


def pionius() -> None:
    """Pionius, Life of Polycarp, trans. J. B. Lightfoot, The Apostolic Fathers II.3 (1889; tertullian.org): the 32
    chapters, a paragraph a verse."""
    t = _get("https://www.tertullian.org/fathers/pionius_life_of_polycarp_01_text.htm", "tertullian")
    t = t[t.find("<hr>") + 4:]
    t = t[:re.search(r"(?i)<hr>\s*<p align=\"center\">\s*<a href", t).start()]
    t = re.sub(r"(?is)<a name=\"p\d+\">\s*<span class=\"?pb\"?>\|\d+</span>\s*</a>", " ", t)
    t = re.sub(r"(?is)<a href=\"#\d+\">\s*<sup>.*?</sup>\s*</a>", "", t)
    chapters = {}
    parts = re.split(r'(?i)<SPAN class="chapterno"><A NAME="C(\d+)"></A>\d+\.</SPAN>', t)
    for k in range(1, len(parts), 2):
        paras = [s for kind, s in _blocks("<p>" + parts[k + 1]) if kind == "p"]
        chapters[parts[k]] = {str(i): s.strip() for i, s in enumerate(paras, 1)}
    expect(list(chapters) == [str(i) for i in range(1, len(chapters) + 1)] and len(chapters) >= 30,
           f"Pionius: {list(chapters)}")
    save("patristics/pionius_life_of_polycarp.json", "trans. J. B. Lightfoot (1889)", {"Life of Polycarp": chapters})


_ORDN = ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
         "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth").split()
_ORDN += [""] * 9 + ["thirtieth"] + [""] * 9 + ["fortieth"] + [""] * 9 + ["fiftieth"]


def patriarchs() -> None:
    """Severus of al-Ashmunein (and continuators), History of the Patriarchs of the Coptic Church of Alexandria, trans.
    B. Evetts, Patrologia Orientalis 1, 5, 10 (1904-1915; tertullian.org): St Mark to Joseph (849). Chapter = the
    patriarch, numbered in order as the book has them (1 Mark ... ), the four prefaces and the Priesthood of Christ
    as chapter 0; a paragraph a verse; each life's heading in italics. Evetts's footnotes left out."""
    base = "https://www.tertullian.org/fathers/severus_hermopolis_hist_alex_patr_0{}_part{}.htm"
    chapters, n, cur = {}, 0, []
    chapters["0"] = cur
    for k in range(1, 5):
        t = _get(base.format(k, k), "tertullian")
        t = t[t.rfind("<p", 0, t.find("CLASS=pb>")):]                  # (from the first page mark)
        t = re.split(r'(?i)<p class="editorial">\[Footnotes|<hr>\s*<p align="center">\s*<a href', t)[0]
        t = re.sub(r"(?is)<a href=\"#\d+\">\s*<sup>.*?</sup>\s*</a>", "", t)
        t = re.sub(r"(?is)<a name=\"p\d+\">\s*<span class=\"?pb\"?>\|\d+</span>\s*</a>", " ", t)
        t = re.sub(r'(?is)<p align="center">\s*<b>\s*(<a name="[^"]+">.*?)</p>',
                   lambda m: "<h4>" + m.group(1) + "</h4>", t)
        for kind, s in _blocks(t):
            s = re.sub(r"\s+", " ", s).strip()
            if not s or re.fullmatch(r"\|?\d+|[IVX]+", s):
                continue
            if kind == "h":
                o = re.search(r"\b((?:twenty|thirty|forty|fifty)-)?(first|second|third|fourth|fifth|sixth|seventh|"
                              r"eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|"
                              r"seventeenth|eighteenth|nineteenth|twentieth|thirtieth|fortieth|fiftieth) patriarch", s,
                              re.I)
                if o or (n == 0 and s.upper().startswith("CHAPTER I.")):
                    m = 1
                    if o:
                        m = _ORDN.index(o.group(2).lower()) + 1
                        if o.group(1):
                            m += {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}[o.group(1)[:-1].lower()]
                    if m != n:
                        n = m
                        cur = chapters.setdefault(str(n), [])
                head = re.sub(r"\b(Of|The|And|In|To|A|An|Upon)\b", lambda w: w.group().lower(), s.title()).strip(" .")
                head = re.sub(r"(?i)\ba\. ?d\.|\b[ivx]{1,4}\b", lambda w: w.group().upper(), head[:1].upper() + head[1:])
                head = re.sub(r"\s+([,.])", r"\1", head).replace("----", "—").replace("Agripp1Nus", "Agrippinus")
                cur.append(f"*{head}*")
                continue
            if cur and re.fullmatch(r"\*.*\*", cur[-1]):
                cur[-1] += "\n" + s
            else:
                cur.append(s)
    expect(n > 50, f"Patriarchs: {n} lives")
    save("patristics/history_of_the_patriarchs.json", "trans. B. Evetts (1904-1915)",
         {"History of the Patriarchs of Alexandria": {c: {str(i): v for i, v in enumerate(vs, 1)}
                                                     for c, vs in chapters.items() if vs}})


def longinus() -> None:
    """[Longinus], On the Sublime, trans. H. L. Havell (1890; Project Gutenberg 17957): the 44 chapters, verse = the
    numbered section within each (the first section of a chapter is unnumbered in the print and is 1 here). Havell's
    footnotes and note marks left out."""
    t = _get("https://www.gutenberg.org/cache/epub/17957/pg17957.txt", "gutenberg").replace("\r", "")
    a = t.index("\nI\n\n1\nThe treatise of Caecilius")
    b = t.index("\nNOTES ON LONGINUS", a)
    body = re.sub(r"(?s)\[Footnote[^\]]*?(?:\[[^\]]*\][^\]]*?)*\]", "", t[a:b])
    body = re.sub(r"\[\d+\]", "", body)
    body = re.sub(r"_([^_\n]+(?:\n[^_\n]+)?)_", r"*\1*", body)          # (italics)
    body = re.sub(r"\+([^+]+)\+", r"*\1*", body)                         # (Havell's Greek, transliterated)
    parts = re.split(r"\n([IVXL]+)\n", "\n" + body)
    chapters = {}
    for k in range(1, len(parts), 2):
        n = roman(parts[k])
        verses, cur = {}, "1"
        for blk in re.split(r"\n\s*\n", parts[k + 1]):
            m = re.match(r"\s*(\d+)\n", blk)
            if m:
                cur, blk = m.group(1), blk[m.end():]
            s = re.sub(r"\s+", " ", blk).strip()
            if not s or re.fullmatch(r"[*\s]+", s):
                continue
            verses[cur] = verses[cur] + "\n" + s if cur in verses else s
        if n > 44:
            break
        chapters[str(n)] = verses
    expect(list(chapters) == [str(i) for i in range(1, 45)], f"Longinus: {list(chapters)}")
    save("classical/longinus_sublime.json", "trans. H. L. Havell (1890)", {"On the Sublime": chapters})


def procopius() -> None:
    """Procopius, History of the Wars, Books I-VI.15 (the Persian and Vandalic Wars and the Gothic War to VI.15: Dewing's first three volumes), trans. H. B. Dewing, Loeb
    (1914-1919; Project Gutenberg 16764, 16765, 20298). Chapter = book.chapter; Gutenberg's text has no section numbers,
    so a paragraph is a verse. Dewing's notes, note marks, illustrations and plans left out; his Greek, transliterated in
    the transcription, in italics. The rest (VI.16-VIII; Dewing 1924, 1928) isn't on Gutenberg."""
    chapters = {}
    for gid in (16764, 16765, 20298):
        t = _get(f"https://www.gutenberg.org/cache/epub/{gid}/pg{gid}.txt", "gutenberg").replace("\r", "")
        t = t[:t.rfind("\n INDEX\n")] if "\n INDEX\n" in t else t
        heads = list(re.finditer(r"HISTORY OF THE WARS[:.][\s*]*BOOK ([IVX]+)\s*\n\s*THE (?:PERSIAN|VANDALIC|GOTHIC) WAR"
                                 r"[^\n]*\n(?=(?:\s*\n)+[IVXL]+\n)", t))
        expect(len(heads) == 2, f"Procopius {gid}: {len(heads)} book heads")
        for i, h in enumerate(heads):
            book = roman(h.group(1))
            end = heads[i + 1].start() if i + 1 < len(heads) else len(t)
            body = t[h.end():end]
            body = re.sub(r"(?s)\nFOOTNOTES?:.*?(?=\n[IVXL]+\n|\Z)", "\n", body)          # (after a chapter or a book)
            body = re.sub(r"\s?\[(?:[A-Z][a-z]*\.?,?\s)?(?:\d{1,2},?\s)?\d{3}(?:-\d{3})?(?:\sA\.D\.)?\]\s?", " ", body)  # (margin dates)
            body = re.sub(r"\[[A-Z]\]", "", body)                                     # (note marks)
            body = re.sub(r"(?s)\[Illustration[^\]]*\]", "", body)
            body = re.sub(r"\[Greek: ([^\]]+)\]", r"*\1*", body)
            body = re.sub(r"\[\d+\]", "", body)
            body = re.sub(r"_([^_\n]+(?:\n[^_\n]+)?)_", r"*\1*", body)
            parts = re.split(r"\n([IVXL]+)\n", "\n" + body)
            for k in range(1, len(parts), 2):
                verses = [re.sub(r"\s+", " ", b).strip() for b in re.split(r"\n\s*\n", parts[k + 1])]
                verses = [v for v in verses if v and not re.fullmatch(r"[*\s]+", v)]
                if verses:
                    chapters[f"{book}.{roman(parts[k])}"] = {str(j): v for j, v in enumerate(verses, 1)}
    books = sorted({int(c.split(".")[0]) for c in chapters})
    expect(books == [1, 2, 3, 4, 5, 6], f"Procopius books {books}")
    save("classical/procopius_wars.json", "trans. H. B. Dewing (1914-1919)", {"History of the Wars": chapters})


def testament_of_our_lord() -> None:
    """The Testament of Our Lord (Testamentum Domini), trans. from the Syriac by James Cooper and A. J. Maclean (1902;
    archive.org cu31924029296170, OCR): its two books, chapter = book.chapter (the preface before I.1 is 1.0), a
    paragraph a verse, with paragraphs cut by a page break joined. Left out: the introduction, the translators'
    footnotes and endnotes, running heads, and the note marks (some superscript numbers the OCR read as ? or ! may
    remain as punctuation)."""
    t = _ia("cu31924029296170")
    a = t.index("\nTHE FIRST BOOK \n")
    b = t.index("The Second Book of Clement is ended", a)
    b = t.index("\n\n", t.index("998 of the Greeks", b))
    t = t[a:b]
    t = re.sub(r"\n([(\[]*C[HhUu][AaPp][A-Za-z]{2,5} +\d[^\n]{0,8})\n", r"\n\n\1\n\n", t)   # (heads run into a block)
    head = re.compile(r"[(\[]*C[HhUu][AaPp][A-Za-z]{2,5}\s+(\d[\d ]*)\S*\s*")
    run = re.compile(r"(?:\d{1,3}\s+TESTAMENT OF OUR LORD\s*\[|[I1l]{1,2}\.\s*[\d\s,\-]+\]\s+[A-Z ]+\d{1,3}|\[[I1l]{1,2}\.\s*\d)")
    note = re.compile(r"[\d*§�>°®$#\u2020\u2021]{1,3}\s*(?:[A-Z]|Lit|Or|So|Cf|St\.|Ie|Ze|Te|\w\.)|(?:Lit\.|Or:|Cf\.)")
    noteln = re.compile(r"(?:[\d§*!?]{1,2}\]?\s?\S.*(?::|translated|transliterated|\b[IVXL]+\.|\b[a-z]+\. [ivxl]+[.,]"
                        r"|Note|omits|adds|Lit\.|Or\b)|\d{1,3} _? ?TESTAMENT OF OUR LORD|[IVX1l]+\. [\d\- ,]+\] [A-Z ]+\d+$)")
    chapters, book, chap, in_notes = {}, 1, 0, False
    cur = chapters.setdefault("1.0", [])
    for blk in re.split(r"\n\s*\n", t):
        lines = [re.sub(r"\s+", " ", x).strip() for x in blk.split("\n") if x.strip()]
        if not lines:
            continue
        first = lines[0]
        if "SECOND BOOK OF CLEMENT" in first:
            book, chap, in_notes = 2, 0, False
            continue
        if "FIRST BOOK" in first:
            continue
        if run.match(first) or re.fullmatch(r"\d{1,3}|[a-z]\.?|\S{1,3}", first) and len(lines) == 1:
            in_notes = False                          # (a page break)
            if len(lines) == 1:
                continue
            lines = lines[1:]
            first = lines[0]
        m = head.fullmatch(first) if len(lines) == 1 else None
        if m:
            digits = m.group(1).replace(" ", "")
            want = str(chap + 1)
            if digits.startswith(want):
                chap, in_notes = chap + 1, False
                cur = chapters.setdefault(f"{book}.{chap}", [])
                continue
        if in_notes or noteln.match(first) or note.match(first) and (len(lines) < 3 or re.match(r"[\d*§�>°®$#]", first)):
            in_notes = True
            continue
        lines = [x for x in lines if not noteln.match(x)]   # (note lines the layout set among the text's)
        s = " ".join(lines)
        s = re.sub(r"(\w)- (\w)", r"\1\2", s)
        s = re.sub(r"(?<=[A-Za-z,;:.\]\)’'])[\d*§�$#®°\u2020\u2021]+(?=[\s,;:.)]|$)", "", s)   # (note marks)
        s = re.sub(r" [\d*§�$#®°]{1,3}(?= [a-z])", "", s)
        s = re.sub(r" [\d*]{1,2} ?(?:Lit\.|Or[: ]|Cf\.|So |See |There may|Ie\.|I\.e\.|[SMCB]\.(?:,? [SMCB]\.)*[:,]? (?:omits|adds|has|inserts|reads)|[SMCB]\.:|Copto-arab).*$", "", s)  # (a note run in)
        s = re.sub(r"[®™>°\u2020\u2021]|(?<=\S)!\*|(?<= )[\d*]{1,2}°? (?=[A-Z][a-z])", "", s)
        s = re.sub(r"^Ir came", "It came", s).replace(" Lf the", " If the")
        s = re.sub(r"^Lf ", "If ", s)
        s = re.sub(r"^T tell ", "I tell ", s)
        s = re.sub(r"\s+", " ", s).strip()
        if not s:
            continue
        if cur and (s[:1].islower() or not re.search(r"[.!?:;’'\"\]]$", cur[-1])):
            cur[-1] += " " + s
        else:
            cur.append(s)
    for vs in chapters.values():                      # (what the joins brought together)
        for i, v in enumerate(vs):
            v = re.sub(r" \?? ?Copto-arab\..*$| \S? ?Lit\.:.*$", "", v)
            v = re.sub(r"\s(?:of |\d\] )?(?:[1-3] )?[A-Z][a-z]{1,5}\. [ivxlc]+[.,] ?\d+\.(?= )", "", v)   # (a note's text)
            v = re.sub(r"(?<=[,;.”’!?])!?[\d§*]{1,2}(?= )|(?<=[\s{])[*§](?=[\s;,\]—])|[}”]?\d$|(?<= )\d (?=\[)", "", v)
            v = re.sub(r"(?<=\w)\}\??|\} ,|(?<=\]) ?!\*|(?<= )[17]%? (?=[A-Z])|(?<= )1\? | §\. here breaks off.*$", " ", v)
            v = re.sub(r"\{(?=\w+\])", "[", v)
            v = re.sub(r"(?<=[a-z,;:])[?!]+(?= [a-z])|(?<=[,;])[?!]+|\s?!\*|(?<=[a-z\u2019]) [?!](?= [a-z])|(?<=\u2019)\?",
                       "", v)          # (note marks read as ? or !)
            v = re.sub(r" 18 (?=\[)| 4 (?=Similarly)", " ", v)
            vs[i] = re.sub(r"\s+", " ", v).replace(" ;", ";").replace("{them ]", "[them]").replace(" ,", ",").strip()
        vs[:] = [v for v in vs if v and not re.match(r"[‘'+]?(?:Or:|[+§]\S*,? .*(?:resumes|breaks off))", v)]
    chapters = {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items() if vs}
    n1 = sum(c.startswith("1.") for c in chapters) - 1
    n2 = sum(c.startswith("2.") for c in chapters)
    expect(n1 >= 46 and n2 == 27, f"Testament of Our Lord: book I {n1}, book II {n2} chapters")
    save("nt_apocrypha/testament_of_our_lord.json", "trans. James Cooper and A. J. Maclean (1902)",
         {"Testament of Our Lord": chapters})


def gelasian_decree() -> None:
    """The Decretum Gelasianum, from E. von Dobschütz's edition (TU 38.4, 1912), English translation by Roger Pearse
    (tertullian.org, 2000; part V checked by him against Hennecke-Schneemelcher). Chapter = part I-V, verse = the
    numbered section, any text before a part's first section kept with it. Part V's list of apocrypha is unnumbered:
    its opening is verse 1 and each listed book a verse after it, in order, with the closing anathema last; the
    list's verdict ("apocryphal") follows each title after a dash."""
    import html as _html
    t = _get("https://www.tertullian.org/decretum_eng.htm", "tertullian")
    s = _html.unescape(re.sub(r"(?s)<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</p>", "\n", t))).replace("\r", "")
    s = s[s.find("HERE BEGINS THE COUNCIL OF ROME"):s.find("This page has been online")]
    s = re.sub(r"(?<=[a-z'\]])([.;])(?=[A-Za-z])", r"\1 ", s)                    # (spaces lost in the transcription)
    parts = re.split(r"\n\s*(I|II|III|IV|V)\. ", "\n" + s)
    chapters = {}
    for k in range(1, len(parts), 2):
        n, body = roman(parts[k]), parts[k + 1]
        if n == 5:
            head, _, rest = body.partition("LIKEWISE")
            items = [re.sub(r"\s+", " ", b).strip() for b in re.split(r"\n\s*\n", rest) if b.strip()]
            intro = re.sub(r"\s+", " ", head).strip()
            verses, first = [intro], items[0]
            first = re.sub(r"^\s*A LIST OF APOCRYPHAL BOOKS\s*", "", first)
            verses.append(first)
            for it in items[1:]:
                m = re.fullmatch(r"(.*?)\s+(apocryph\w*)", it)
                verses.append(f"{m.group(1)} — {m.group(2)}" if m else it)
            chapters["5"] = {str(i): v for i, v in enumerate(verses, 1)}
            continue
        secs = re.split(r"\n\s*(\d+)\. ", "\n" + body)
        verses = {}
        pre = re.sub(r"\s+", " ", secs[0]).strip()
        for j in range(1, len(secs), 2):
            blocks = [re.sub(r"\s+", " ", b).strip() for b in re.split(r"\n\s*\n", secs[j + 1]) if b.strip()]
            v = "; ".join(blocks).replace(":;", ":") if n == 2 else "\n".join(blocks)
            if j == 1 and pre:
                v = pre + "\n" + v
            verses[secs[j]] = v
        chapters[str(n)] = verses or {"1": pre}
    expect(list(chapters) == ["1", "2", "3", "4", "5"] and len(chapters["5"]) > 50,
           f"Gelasian Decree: {list(chapters)}")
    save("patristics/gelasian_decree.json", "trans. Roger Pearse (2000)", {"Gelasian Decree": chapters})


def history_of_the_virgin() -> None:
    """The (Syriac) History of the Blessed Virgin Mary, trans. E. A. Wallis Budge, Luzac's Semitic Text and
    Translation Series V (1899; archive.org historyofblessed02budg, OCR): the translation from "By the might of our
    Lord Jesus Christ we begin to write the History" to its end (Budge's pp. 3-168). Chapter = Budge's printed page, a
    paragraph a verse (one cut by a page break split there, as the page is cited); each page's running head, which
    Budge writes as a caption for the page, in italics before its first paragraph. Left out: the translator's preface
    (printed in black-letter, which the OCR cannot read), the footnotes (set in a wider measure: longer lines), the
    margin references to the Syriac pages, note marks, and a reader's pencillings in the scanned copy."""
    t = _ia("historyofblessed02budg")
    a = t.index("BY    THE     IMIGHT     OF     OUR     LORD")
    b = t.index("Here    endeth    the   History", a)
    t = t[a:b]
    digit = str.maketrans({"l": "1", "I": "1", "i": "1", "O": "0", "o": "0", "g": "9", "y": "7", "S": "3"})

    def is_head(s):
        letters = re.findall(r"[A-Za-z]", s)
        return len(letters) >= 6 and sum(c.isupper() for c in letters) > 0.85 * len(letters)

    def num_of(x):
        x = (x or "").replace(" ", "").translate(digit)
        return int(x) if x.isdigit() else None

    note_line = re.compile(r"(?:[\d^'*‘’\"tTI.,;:\-]{1,3}\s*)?(?:See |Gr\.|In the |The Greek|There is no|Literally|Read |Syr\.|Pseudo-Matthew|Protevang|I\.\s?e\.|Cf\.|Lit\.)|[\d^*'’]{1,2}\s+[A-Z]")
    note_any = re.compile(r"\^\s*See |\bVar\. |\by\.a[lt]\b|\[j|\bIn B the text")
    pages, page, cur_head, num_set, in_notes = {}, 3, "", False, False
    lines = [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]
    # the opening title, "By the might of our Lord Jesus Christ we begin to write the History...", is page 3's head
    k = 0
    while k < len(lines) and (not lines[k] or is_head(lines[k])):
        k += 1
    cur_head = heading_case(re.sub(r"\s*Page 3|\*", "", " ".join(x for x in lines[:k] if x)).replace("IMIGHT", "MIGHT").strip(" ."))
    blocks, blk = [], []
    for x in lines[k:] + [""]:
        if re.fullmatch(r"[\dIlO ]{1,5}", x) and num_of(x) is not None or is_head(x):
            if blk:
                blocks.append(blk)
            blocks.append(("EVENT", x))
            blk = []
        elif not x:
            if blk:
                blocks.append(blk)
            blk = []
        else:
            blk.append(x)
    for blk in blocks:
        if isinstance(blk, tuple):
            x = blk[1]
            in_notes = False
            if not is_head(x):                       # (a page number by itself)
                n = num_of(x)
                if n == page + 1:
                    page, num_set = n, True
                continue
            if num_set:
                num_set = False
            else:
                page += 1
            m = re.match(r"(\S{1,3}(?: \S)?) (?=[A-Z])", x)
            m2 = re.search(r" (\S{1,2}(?: \S{1,2})?)$", x)
            for g in (m.group(1) if m else None, m2.group(1) if m2 else None):
                n = num_of(g)
                if n is not None and abs(n - page) <= 2:
                    page = n
            head = re.sub(r"^(?:[\dIl]{1,3} ){1,3}(?=[A-Z]{2})|^\S{1,3}(?: \S)? (?=[A-Z]{2})|(?<=[A-Z.]) \S{1,2}(?: \S{1,2})?$|(?<=[A-Z.]) \S*\d\S*$", "", x)
            cur_head = heading_case(head.replace("OP'", "OF").replace("OP^", "OF").strip(" .,"))
            continue
        if len(blk) == 1 and re.fullmatch(r"\S{1,4}|\d+\*|Pa[gs]e \d+", blk[0]):
            continue                                  # (signature marks, specks)
        if in_notes:
            continue
        long = sum(len(x) > 60 for x in blk)
        if long * 2 > len(blk) or re.match(r"[\^'*\d.{(]{1,4}\s", blk[0]) and long:
            in_notes = True                           # (footnotes, to the page's foot)
            continue
        cut = next((i for i, x in enumerate(blk) if note_line.match(x) or note_any.search(x)), None)
        if cut is not None:
            blk, in_notes = blk[:cut], True
            if not blk:
                continue
        out, qopen = [], False
        for x in blk:
            x = re.sub(r"\s*\|\s*", " ", x)
            x = re.sub(r"\s*\bPa[gs]i?e\s+\d+\b\s*", " ", x)                     # (the Syriac pages)
            x = re.sub(r"(?<=[a-z.,;:\"])\^+|\S*-\^ge \d+", "", x)                     # (note marks; a misread page)
            x = re.sub(r"(?:^| )(?=\S*[\^/{}<>~])\S+(?= |$)", "", x)              # (pencillings)
            if qopen and x.startswith('"'):
                x = x[1:]                             # (Budge's quotation marks repeated at each line's head)
            qopen = (qopen + x.count('"')) % 2 == 1
            out.append(x.strip())
        s = " ".join(o for o in out if o)
        s = re.sub(r"(\w)- (\w)", r"\1\2", s)
        s = re.sub(r" ['’*-](?= )|(?<=[a-z,;.])['*-]+(?= )|(?<=[a-z,.;!?\"])\d(?= |$)|\"\*", "", s)  # (note marks)
        s = re.sub(r"\s*Pa[gs]i?e ?[\dioIlgS]{1,3}\b\s*", " ", s)                  # (the Syriac pages, misread)
        s = re.sub(r"\s+", " ", s).strip()
        notes = r"\b[Ii]n the (?:Greek|Arabic|Latin)\b|Pseudo-Matthew|Protevang|\bGr\.|ends the Protevangelium"
        if re.search(notes, s):                       # (a footnote the layout ran into the text)
            if len(s) < 400:
                continue
            s = re.sub(r" (?:\d )?(?:" + notes + r")[^\"“”]*$", "", s)
        s = re.sub(r"(?:^| )(?:\"\w+ )?\S{0,4} (?:has|reads|adds),? [\"“].*$", "", s)  # (variant notes)
        s = re.sub(r" \S+ name is probably a mistake.*$| DESCRI\S* OK .*$", "", s)
        s = re.sub(r"(?<=[.;\"]) \d (?=[A-Z])", " ", s)
        if re.search(r"[\"”],? etc\.$", s) and not re.search(r"[.!?]\"? [A-Z]", s):
            continue                                  # (the tail of a variant note)
        s = re.sub(r"\b0 (?=[A-Za-z])", "O ", s).replace("ParN9u oghitha e.", "Paroghitha")
        s = re.sub(r"(?<=[a-z]) 1 (?=[a-z])|(?<=\w)\\(?=\w)|(?<=\w) \\ (?=\w)", " ", s)
        if re.match(r"is probably a mistake|see my ", s):
            continue
        damaged = s.count("(;") + s.count("\\") > 5
        if damaged:
            s = "[This page of the scanned copy is too damaged to read.]"
        if not s or len(re.findall(r"[a-z]", s)) < 5:
            continue
        if cur_head:
            s, cur_head = f"*{cur_head}*\n{s}", ""
        prev = pages.get(page)
        if prev and not damaged and (s[:1].islower() or not re.search(r"[.!?:;\"’)\]]$", prev[-1])):
            prev[-1] += " " + s                       # (a paragraph cut by a footnote block)
        else:
            pages.setdefault(page, []).append(s)
    for vs in pages.values():                         # (what the joins above brought together)
        for i, v in enumerate(vs):
            v = re.sub(r" \S+ name is probably a mistake.*$| DESCRI\S* OK .*$| \"liftec$| \S?iterally,? \"[^\"]*\"", "", v)
            v = v.replace("**", "").replace("Coming Off", "Coming of")
            v = re.sub(r" (?:[Pp]a[gsy]e|I'aye) \d{1,3}(?= )|(?<=[a-z,]) \d{1,3} (?=[\"a-z])", " ", v)
            v = re.sub(r" \S{0,2}\)? ?Literally, ['\"]+[^\"]*\";?", "", v)
            v = re.sub(r"^(\*[^*\n]*?),? \d+\*", r"\1*", v)
            vs[i] = re.sub(r"(?<=[.;\"]) \d (?=[A-Z])", " ", v)
    expect(len(pages) > 140, f"History of the Virgin: {len(pages)} pages: {sorted(pages)}")
    save("nt_apocrypha/history_of_the_virgin.json", "trans. E. A. Wallis Budge (1899)",
         {"History of the Blessed Virgin Mary": {str(p): {str(i): v for i, v in enumerate(vs, 1)}
                                                 for p, vs in sorted(pages.items())}})


STEPS = {"testament": testament_of_our_lord, "gelasian": gelasian_decree, "procopius": procopius, "apollonius": apollonius, "virgin": history_of_the_virgin, "longinus": longinus, "pionius": pionius, "patriarchs": patriarchs, "nicomachus": nicomachus, "censorinus": censorinus, "singer": singer, "stobaeus": stobaean_hermetica, "rp": records_of_the_past, "edessa": edessa, "cicero_finibus": cicero_finibus, "porphyry": porphyry, "barlaam": barlaam, "callimachus": callimachus, "egeria": egeria, "cory": cory, "praeparatio": praeparatio, "zachariah": zachariah, "onomasticon": onomasticon, "cicero": cicero, "theocritus": theocritus,
         "aristophanes": aristophanes, "romances": romances, "ptahhotep": ptahhotep}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
