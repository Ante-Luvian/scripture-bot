"""
Works cited in Soφia's local collections that the library lacked (StudyOffline\\xrefs\\ALL_MISSING.txt), where a
public-domain or freely licensed English exists. One step a work:

  apostolic    The Apostolic Tradition of Hippolytus (Easton, 1934; Gutenberg 61614)  -> patristics/apostolic_tradition.json
  cassiodorus  Cassiodorus, Variae (Hodgkin, 1886; Gutenberg 18590)            -> patristics/cassiodorus_variae.json
  rhetoric     Cicero's rhetorical works (Yonge, 1903; Gutenberg 11080)        -> classical/cicero_rhetoric.json
  horace       Horace, Epistles (Conington, 1870; Gutenberg 5419)              -> classical/horace_epistles.json
  lucian       Lucian, Hermotimus and Apology (Fowler, 1905; Gutenberg 6585); Plutarch, On the Pythian Oracles
               (Goodwin, 1870; Gutenberg 78851)                  -> classical/lucian_fowler.json, plutarch_morals_more.json
  imagines     Philostratus, Imagines; Callistratus (Fairbanks, 1931; theoi.com) -> classical/imagines.json
  hippocrates  Hippocrates, Nature of Man, Regimen in Health (Jones, 1931; IA)  -> classical/hippocrates_jones.json
  beowulf      Beowulf (Gummere, 1910; Gutenberg 981)                          -> medieval/beowulf.json
  malmesbury   William of Malmesbury (Giles, 1847; Gutenberg 50778)            -> medieval/william_of_malmesbury.json
  summa        Aquinas, Summa Theologica (Dominican Fathers; Gutenberg)        -> medieval/summa_theologica.json
  berkeley     Berkeley, Three Dialogues (1713; Gutenberg 4724)                -> reformation/berkeley_dialogues.json

Looked at and left out: Edmonds's Elegy and Iambus (1931; the open archive.org scans are DLI copies whose OCR is poor,
the Greek read as Latin letters, the clean ones lending-only); Banks's prose Theognis (1856; no line numbers);
Cicero's Brutus (E. Jones, 1776; Gutenberg 9776: no section numbers); the Younger Philostratus (theoi.com has nine of
his seventeen pictures); FitzGerald's Alexander of Aphrodisias On Fate (1931; not online).

Afterwards: python scripts/clean_corpora.py.

    python scripts/build_missing.py [step ...]
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_religious_more import save  # noqa: E402
from build_world_texts import expect, gutenberg, roman  # noqa: E402
from build_cited import _get, _ia  # noqa: E402

_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _verses(chapters: dict) -> dict:
    return {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}


# ── Hippolytus, The Apostolic Tradition ──────────────────────────────────────

def apostolic_tradition() -> None:
    """Easton's translation (1934; Gutenberg 61614, its copyright not renewed). Chapter = Easton's chapter, verse = his
    superscript section numbers; the margin sigla (LAT, GRE, ETH...) that say which version a passage follows, the
    note marks and his notes are left out, the part headings kept in italics before the chapter they open."""
    t = gutenberg(61614)
    start = t.index("\n", t.index("TRANSLATION\n", t.index("THE APOSTOLIC TRADITION OF HIPPOLYTUS")))
    end = t.index("\n                                NOTES\n", start)
    body = t[start:end]
    body = re.sub(r"(?m)^(?:[A-Z]{3,4}(?:\[\d+\])?)(?=\s)", "", body)       # (margin sigla)
    body = re.sub(r"\[\d+\]", "", body)
    chapters, cur, head, later = {}, None, None, False
    for para in re.split(r"\n\s*\n", body):
        lines = [l.strip() for l in para.splitlines() if l.strip()]
        if not lines:
            continue
        p = " ".join(lines)
        p = re.sub(r"\s+", " ", p).strip()
        if p == "LATER ADDITIONS":                       # (Easton's additions to chapters, their sections numbered on)
            later = True
            continue
        if re.match(r"On th(?:is|ese) sections?\b|It may be further observed", p) or re.search(r"\bcompare pp?\. \d", p):   # (Easton's comments)
            continue
        if later and len(p) > 120 and not re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]", p):   # (his discussion of the additions)
            continue
        if re.fullmatch(r"PART [IV]+", p):
            head = f"*{p.title().replace('Iv', 'IV').replace('Iii', 'III').replace('Ii', 'II')}*"
            continue
        m = re.match(r"(\d+)\. (.*)", p)
        if m and (cur is None or later or int(m.group(1)) > int(cur)):
            cur, p = m.group(1), m.group(2)
            chapters.setdefault(cur, [])
            if head:
                chapters[cur].append(head)
                head = None
        if cur is None:
            continue
        p = re.sub(r"_([^_]+)_", r"*\1*", p)
        chapters[cur].append(p)
    out = {}
    for c, paras in chapters.items():
        text = "\n".join(paras)
        parts = re.split(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", text)
        verses = {}
        lead = parts[0].strip()
        for k in range(1, len(parts), 2):
            n = parts[k].translate(_SUP)
            v = parts[k + 1].strip()
            if lead:
                v, lead = f"{lead}\n{v}", ""
            verses[n] = (verses[n] + "\n" + v) if n in verses else v
        if lead:
            verses.setdefault("1", lead)
        out[c] = {k: re.sub(r" *\n *", "\n", v).strip() for k, v in verses.items()}
    out = dict(sorted(out.items(), key=lambda kv: int(kv[0])))
    expect(len(out) >= 28, f"Apostolic Tradition: {len(out)} chapters")
    save("patristics/apostolic_tradition.json", "trans. Burton Scott Easton (1934)",
         {"The Apostolic Tradition": out})


# ── shared: Gutenberg paragraphs and roman-numbered chapters ─────────────────

def _paras(block: str) -> list:
    """paragraphs without footnote blocks, note marks, illustrations or rules; Gutenberg's _italics_ as *italics*"""
    block = re.sub(r"(?ms)^\[Footnote [^\]]*?:.*?\]\s*$", "", block)
    block = re.sub(r"(?s)\[Illustration[^\]]*\]", "", block)
    block = re.sub(r"(?m)^ *\[\d+\] (?:.+(?:\n|\Z))*", "", block)                          # (footnotes set as "[12] ...")
    block = re.sub(r"\[\d+\]|\{\d+[a-z]?\}|\[[A-Z]\]", "", block)
    out = []
    for p in re.split(r"\n\s*\n", block):
        p = re.sub(r"\s+", " ", " ".join(l.strip() for l in p.strip().splitlines())).strip()
        p = re.sub(r"_([^_]+)_", r"*\1*", p)
        if p and not re.fullmatch(r"[*\s.]+", p):
            out.append(p)
    return out


def _roman_chapters(block: str, what: str, lead_italic=True, gap=2) -> dict:
    """{chapter: [paragraphs]} for a block whose chapters open "IV. ..." (a numeral one or two above the last)"""
    out, cur, lead = {}, 0, []
    for p in _paras(block):
        m = re.match(r"([IVXLC]+)\. (?=\S)", p)
        if m and cur < roman(m.group(1)) <= cur + gap:
            cur = roman(m.group(1))
            out[str(cur)] = lead + [p[m.end():]]
            lead = []
        elif cur == 0:
            if lead_italic:
                lead.append(p if re.fullmatch(r"\*[^*]+\*", p) else f"*{p.replace('*', '')}*")
        else:
            out[str(cur)].append(p)
    expect(len(out) > 3, f"{what}: {len(out)} chapters")
    return out


# ── Cicero, the rhetorical works (Yonge) ─────────────────────────────────────

def cicero_rhetoric() -> None:
    """Yonge's translations (Bohn, reprinted 1903; Gutenberg 11080, the fourth volume of the Orations): On Invention
    (2 books, book.chapter), the Orator, the Topics, the Oratorical Partitions and On the Best Style of Orators (by
    chapter). Yonge's prefatory notes in italics at the head of the first chapter; his footnotes left out."""
    t = gutenberg(11080)
    t = re.sub(r"(?m)^\s*\*\s+\*\s+\*\s+\*\s+\*\s*$|^BOOK I+\.\s*$", "", t)
    i1 = t.index("RHETORICAL INVENTION.\n", t.index("OF THE TREATISE BY M.T. CICERO ON"))
    i2 = t.index("INVENTION, OF M.T. CICERO.")
    i3 = t.index("THE ORATOR OF M.T. CICERO.")
    i4 = t.index("DEDICATED TO CAIUS TREBATIUS.")
    i5 = t.index("A DIALOGUE CONCERNING ORATORICAL PARTITIONS.\n", i4)
    i6 = t.index("THE TREATISE OF M. T. CICERO ON THE BEST STYLE OF ORATORS.")
    i7 = t.index("END OF THE TREATISE.", i6)
    inv = {f"1.{c}": v for c, v in _roman_chapters(t[t.index("\n", i1):i2], "On Invention I", gap=4).items()}
    inv.update({f"2.{c}": v for c, v in _roman_chapters(t[t.index("\n", i2):i3], "On Invention II", gap=4).items()})
    books = {"Cicero: On Invention": inv}
    for name, a, b in [("Orator", i3, i4), ("Topics", i4, i5), ("Oratorical Partitions", i5, i6),
                       ("On the Best Style of Orators", i6, i7)]:
        block = t[t.index("\n", a):b]
        block = re.sub(r"(?m)^(?:BY MARCUS TULLIUS CICERO\.|ADDRESSED TO MARCUS BRUTUS\.|THE ARGUMENT\.)\s*$", "", block)
        books[f"Cicero: {name}"] = _roman_chapters(block, name, gap=4)
    expect(sum(k.startswith("1.") for k in inv) > 35 and sum(k.startswith("2.") for k in inv) > 35,
           f"On Invention: {len(inv)} chapters")
    save("classical/cicero_rhetoric.json", "trans. C. D. Yonge (1903)", {k: _verses(v) for k, v in books.items()})


# ── Berkeley, Three Dialogues ────────────────────────────────────────────────

def berkeley() -> None:
    """Berkeley's Three Dialogues between Hylas and Philonous (1713; Gutenberg 4724): chapter = dialogue, verse = a
    speech (a paragraph)."""
    t = gutenberg(4724)
    parts = re.split(r"(?m)^\s*THE (FIRST|SECOND|THIRD) DIALOGUE\s*$", t)
    expect(len(parts) == 7, f"Berkeley: {len(parts)} parts")
    out = {}
    for n, (_, body) in enumerate(zip(parts[1::2], parts[2::2]), 1):
        paras = [p for p in _paras(body) if not re.match(r"(THE END|End of)", p)]
        out[str(n)] = paras
    save("reformation/berkeley_dialogues.json", "George Berkeley (1713)",
         {"Three Dialogues between Hylas and Philonous": _verses(out)})


# ── Horace, Epistles (Conington) ─────────────────────────────────────────────

def horace_epistles() -> None:
    """Conington's verse translation (1870; Gutenberg 5419) of the Epistles: chapter = book.epistle, verse = a line of
    the translation (which follows the Latin closely but not line for line). The Satires and Art of Poetry in the same
    volume are left out (the Art of Poetry is in from Perseus)."""
    t = gutenberg(5419)
    a = t.index("THE EPISTLES.\n\nBOOK I.")
    b = t.index("THE EPISTLES\n\nBOOK II.", a)
    c = t.index("ART OF POETRY", b)
    c = t.rfind("\n\n\n", b, c)
    out = {}
    for book, block in ((1, t[a:b]), (2, t[b:c])):
        block = block[block.index("BOOK I"):]
        parts = re.split(r"(?m)^([IVX]+)\. (.+)$", block)
        for num, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
            lines = [l.strip() for l in body.split("\n") if l.strip()]
            if lines and lines[0].isupper():                # (the Latin opening words)
                lines = lines[1:]
            lines = [re.sub(r"_([^_]+)_", r"*\1*", l) for l in lines]
            title = title.strip().rstrip(".")
            title = (_titlecase(title) if title.isupper() else re.sub(r"^TO\b", "To", title)).replace("Iccitus", "Iccius")   # (its misprint)
            out[f"{book}.{roman(num)}"] = [f"*{title}*\n{lines[0]}"] + lines[1:]
    counts = [sum(k.startswith(f"{b}.") for k in out) for b in (1, 2)]
    expect(counts == [20, 2] or counts == [20, 3], f"Horace Epistles: {counts}")
    save("classical/horace_epistles.json", "trans. John Conington (1870)", {"Horace: Epistles": _verses(out)})


# ── Beowulf (Gummere) ────────────────────────────────────────────────────────

def beowulf() -> None:
    """Gummere's translation (1910; Gutenberg 981): chapter = the fitt (0 the prelude), verse = a line. His note marks
    ({5a}) and notes left out."""
    t = gutenberg(981)
    t = t[t.index("PRELUDE OF THE FOUNDER"):]
    end = re.search(r"(?m)^\s*(?:NOTES|\{Footnote|Footnotes|\*\*\* ?END)", t)
    if end:
        t = t[:end.start()]
    t = re.sub(r"\s*\{\d+[a-z]?\}", "", t)
    parts = re.split(r"(?m)^([IVXL]+)\s*$", t)
    out = {"0": [l.strip() for l in parts[0].split("\n")[1:] if l.strip()]}
    for num, body in zip(parts[1::2], parts[2::2]):
        out[str(roman(num))] = [l.strip() for l in body.split("\n") if l.strip()]
    lines = sum(len(v) for v in out.values())
    expect(len(out) >= 42 and 3000 < lines < 3300, f"Beowulf: {len(out)} fitts, {lines} lines")
    save("medieval/beowulf.json", "trans. Francis B. Gummere (1910)", {"Beowulf": _verses(out)})


# ── Cassiodorus, Variae (Hodgkin) ────────────────────────────────────────────

def cassiodorus() -> None:
    """Hodgkin's condensed translation of the Variae (1886; Gutenberg 18590): chapter = book.letter, verse = a
    paragraph. Hodgkin's sidenotes (his summaries), footnotes and introduction left out; where he only summarises a
    letter, the summary is the letter's text, as he printed it."""
    t = gutenberg(18590)
    a = t.index("\nBOOK I.\n", t.index("\nBOOK I.\n") + 10)
    end = re.search(r"(?m)^\s*THE END\.\s*$", t[a:])
    t = t[a:a + end.start()] if end else t[a:]
    t = re.sub(r"(?s)\[Sidenote:[^\]]*\]", "", t)
    t = re.sub(r"(?s)\n\[Footnote [^:]*:.*?\]\s*?\n(?=\s*\n)", "\n", t)
    out = {}
    parts = re.split(r"(?m)^BOOK ([IVX]+)\.\s*$", "\n" + t)
    for bnum, body in zip(parts[1::2], parts[2::2]):
        b = roman(bnum)
        prev = max([int(k.split(".")[1]) for k in out if k.startswith(f"{b}.")] or [0])
        letters = re.split(r"(?m)^(\d+)\. (.+)$", body)
        for num, title, text in zip(letters[1::3], letters[2::3], letters[3::3]):
            n = int(num)
            if n <= prev or re.search(r"[a-z]", re.sub(r"\[[^\]]*(?:\]|$)|\([^)]*(?:\)|$)", "", title)) or n > prev + 25:   # (a numbered list inside a letter)
                key = f"{b}.{prev}"
                if key not in out:
                    continue
                out[key][-1] += f"\n{num}. {title}"
                out[key] += _paras(text)
                continue
            prev = n
            paras = [p for p in _paras(text) if not re.fullmatch(r"CONTAINING .*", p) and p.count("|") < 3]   # (and his family trees)
            title = re.sub(r"\[\d+\]", "", title).strip()
            while paras and (title.count("[") > title.count("]") or title.count("(") > title.count(")")):
                title += " " + paras.pop(0)
            title = re.sub(r"[A-Z][A-Z'\-]+", lambda m: m.group(0).capitalize() if m.group(0) not in ("A.D", "II", "III", "IV") else m.group(0), title)
            title = re.sub(r"\b(To|Of|The|And|In|On|For|Or|By|At|A)\b(?!\.)", lambda m: m.group(0).lower(), title)
            title = title[0].upper() + title[1:]
            out[f"{b}.{n}"] = [f"*{title.rstrip('.')}*"] + paras
    books = sorted({int(k.split(".")[0]) for k in out})
    expect(books == list(range(1, 13)), f"Cassiodorus: books {books}")
    expect(len(out) > 420, f"Cassiodorus: {len(out)} letters")
    save("patristics/cassiodorus_variae.json", "trans. Thomas Hodgkin (1886), condensed", {"Variae": _verses(out)})


# ── William of Malmesbury (Giles) ────────────────────────────────────────────

def malmesbury() -> None:
    """Giles's revision of Sharpe (1847; Gutenberg 50778): the Gesta Regum Anglorum (5 books) and the Historia Novella
    (3 books). Chapter = book.chapter in Giles's chapters (book.0 a book's preface or prologue; books III and V, which
    he doesn't divide, are book.1), verse = a paragraph. His sidenotes, footnotes and index left out."""
    t = gutenberg(50778)
    t = re.sub(r"(?s)\[Sidenote:(?:[^\[\]]|\[[^\]]*\])*\]", "", t)
    a = t.index("\nPREFACE.", t.index("FOOTNOTES."))
    m = t.index("\nTHE MODERN HISTORY.", a)
    end = t.index("\nINDEX.", m)

    def books(block: str, first_preface: bool) -> dict:
        out = {}
        parts = re.split(r"(?m)^\s*BOOK ([IVX]+)\.\s*$", block)
        if first_preface and _paras(parts[0]):
            out["0"] = _paras(parts[0])
        for bn, body in zip(parts[1::2], parts[2::2]):
            b = roman(bn)
            chs = re.split(r"(?m)^\s*(CHAP\. [IVX]+\.|PREFACE\.|PROLOGUE\.)\s*$", body)
            if _paras(chs[0]):
                out[f"{b}.1"] = _paras(chs[0])
            for head, text in zip(chs[1::2], chs[2::2]):
                n = 0 if head in ("PREFACE.", "PROLOGUE.") else roman(head[6:-1])
                if not n and len(chs) == 3:                         # (a book with no chapters: all of it as b.1)
                    n = 1
                key = f"{b}.{n}"
                paras = _paras(text)
                if n and paras and re.fullmatch(r"\*[^*]+\*(?: \[A\.D\..*\])?", paras[0]):
                    paras[0] = re.sub(r"\s*\[A\.D\..*\]$", "", paras[0])   # (the chapter's title, kept in italics)
                out[key] = paras
        return out

    gesta = books(t[a:m], True)
    novella = books(t[m:end].split("\n", 2)[2], True)
    for name, d in (("Gesta Regum Anglorum", gesta), ("Historia Novella", novella)):
        for k in list(d):
            d[k] = [p for p in d[k] if not re.fullmatch(r"PREFACE[.,]?|ADDRESSED TO .*|THE END\.?", p)]
            if not d[k]:
                del d[k]
    expect(sum(k.startswith("2.") for k in gesta) >= 13 and "5.1" in gesta and "1.1" in novella,
           f"Malmesbury: {list(gesta)} {list(novella)}")
    save("medieval/william_of_malmesbury.json", "trans. J. A. Giles (1847)",
         {"Gesta Regum Anglorum": _verses(gesta), "Historia Novella": _verses(novella)})


# ── Lucian (Fowler) and Plutarch (Shilleto, Goodwin) ─────────────────────────

def _section(t: str, head: str, after: int = 0, until: str = "") -> str:
    """the text from a heading line to the next heading of three or more capitalised words standing on its own"""
    a = t.index("\n" + head, after) + len(head) + 1
    if until:
        return t[a:t.index("\n" + until, a)]
    m = re.search(r"\n\n\n+ *[A-Z][A-Z'‘’ ,.\-]{8,}\n", t[a:])
    return t[a:a + m.start()] if m else t[a:]


def _numbered(block: str, mark: str, what: str) -> dict:
    """{section: [paragraphs]} for a block whose sections open "Sec. IV." or "4." """
    out, cur = {}, None
    for p in _paras(block):
        m = re.match(mark, p)
        if m:
            n = roman(m.group(1)) if not m.group(1).isdigit() else int(m.group(1))
            if cur is None or n == int(cur) + 1:
                cur = str(n)
                out[cur] = [p[m.end():].strip()]
                continue
        if cur is not None:
            out[cur].append(p)
    expect(len(out) > 5, f"{what}: {len(out)} sections")
    return out


def lucian_plutarch() -> None:
    """Lucian's Hermotimus and Apology for 'The Dependent Scholar' in the Fowlers' translation (1905; Gutenberg 6585),
    chapter 1, verse = a paragraph (they print no section numbers). Plutarch's Why the Pythian Priestess No Longer Gives
    Oracles in Verse in Goodwin's Morals, vol. 3 (1870; Gutenberg 78851), chapter = section: the Perseus copy of the
    same translation ("The Oracle at Delphi no Longer Given in Verse") lacks a third of its sections. (On Exile is in
    from Perseus as "Of Banishment, or Flying One's Country", so Shilleto's isn't added.)"""
    t = gutenberg(6585)
    start = t.index("APOLOGY FOR 'THE DEPENDENT SCHOLAR'", t.index("HERMOTIMUS, OR THE RIVAL") + 50)
    apol = _paras(_section(t, "APOLOGY FOR 'THE DEPENDENT SCHOLAR'", start - 5, "A SLIP OF THE TONGUE"))
    herm = _paras(_section(t, "HERMOTIMUS, OR THE RIVAL PHILOSOPHIES", start, "HERODOTUS AND AETION"))
    herm = [p for p in herm if not re.fullmatch(r"\*?[A-Z][A-Za-z ,]+\*?", p) or len(p) > 60]
    expect(len(apol) > 10 and len(herm) > 100, f"Lucian: {len(apol)} / {len(herm)} paragraphs")
    save("classical/lucian_fowler.json", "trans. H. W. and F. G. Fowler (1905)",
         {"Lucian: Hermotimus": _verses({"1": herm}), "Lucian: Apology for The Dependent Scholar": _verses({"1": apol})})

    t = gutenberg(78851)
    a = t.index("\nWHEREFORE THE PYTHIAN PRIESTESS NOW CEASES", 10000)
    b = re.search(r"\n\n\n+[A-Z][A-Z’' ,.\-]{12,}\n", t[a + 200:])
    pyth = _numbered(t[a:a + 200 + b.start()], r"(\d+)\. ", "Pythian Oracles")
    save("classical/plutarch_morals_more.json", "trans. John Philips, rev. W. W. Goodwin (1870)",
         {"On the Pythian Oracles": _verses(pyth)})


# ── Thomas Aquinas, Summa Theologica ─────────────────────────────────────────

_ORD = ["FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH", "NINTH", "TENTH", "ELEVENTH",
        "TWELFTH", "THIRTEENTH", "FOURTEENTH", "FIFTEENTH", "SIXTEENTH", "SEVENTEENTH", "EIGHTEENTH"]


def _titlecase(s: str) -> str:
    small = {"of", "the", "and", "in", "on", "to", "a", "an", "by", "for", "or", "at", "from", "with", "as"}
    s = re.sub(r"[A-Za-z][A-Za-z'’]*", lambda m: m.group(0)[0].upper() + m.group(0)[1:].lower(), s)
    return re.sub(r"(?<=\S )(" + "|".join(w.title() for w in small) + r")\b(?!\.)", lambda m: m.group(0).lower(), s)


def summa() -> None:
    """The Fathers of the English Dominican Province's translation (1911-25 edition; Gutenberg 17611, 17897, 18755,
    19950): one book a part (I, I-II, II-II, III; the Supplement isn't on Gutenberg), chapter = question.article
    (question.0 the question's title and list of points), verse = a paragraph (objections, "On the contrary", "I answer
    that", the replies)."""
    books = {}
    for gid, part, nq in ((17611, "I", 119), (17897, "I-II", 114), (18755, "II-II", 189), (19950, "III", 90)):
        t = gutenberg(gid).replace("\nOF MAN'S LAST END\n(In Eight", "\nQUESTION 1\n\nOF MAN'S LAST END\n(In Eight")   # (I-II lacks it)
        t = re.sub(r"_{6,}", "\n\n", t).replace("[*", "[")                 # ([*...] its translators' notes)
        t = t[re.search(r"(?m)^ *QUESTION 1\s*$", t).start():]
        out, q, cur, title = {}, 0, None, False
        for p in _paras(t):
            m = re.fullmatch(r"QUESTION (\d+)", p)
            a = re.match(r"(" + "|".join(_ORD) + r") ARTICLE\b(.*)", p)
            if m and q < int(m.group(1)) <= q + 2:
                q = int(m.group(1))
                cur, title = f"{q}.0", True
                out[cur] = []
                continue
            if a and len(p) < 60:
                tq = re.search(r"Q[.,]*\s*(\d+)", a.group(2))
                if tq and int(tq.group(1)) == q + 1:          # (a question whose heading the source lacks)
                    q += 1
                cur, title = f"{q}.{_ORD.index(a.group(1)) + 1}", True
                out[cur] = []
                continue
            if cur is None or re.fullmatch(r"(?:(?:FIRST|SECOND|THIRD) PART|TREATISE ON|END OF)[A-Z ,.():\-\d]*", p):
                continue
            if p.startswith("Objection 1:") and cur.endswith(".0"):   # (a question of one article, which has no heading)
                cur = f"{q}.1"
                out[cur] = []
            if title:
                p = f"*{_titlecase(p) if cur.endswith('.0') else p}*"
                title = False
            out[cur].append(p)
        expect(q == nq, f"Summa {part}: {q} questions")
        books[f"Summa Theologica {part}"] = out
    save("medieval/summa_theologica.json", "trans. Fathers of the English Dominican Province (1911-1925)",
         {k: _verses(v) for k, v in books.items()})


# ── Philostratus and Callistratus, Imagines (Fairbanks, 1931) ────────────────

def _theoi_sections(page: str) -> dict:
    """{"1.2": (title, [paragraphs])} from a theoi.com page whose sections open <h3>1.2 TITLE</h3>; notes left out"""
    h = _get(f"https://www.theoi.com/Text/{page}", "theoi")
    h = h.decode("utf-8", "replace") if isinstance(h, bytes) else h
    out = {}
    parts = re.split(r"<h3>(?:<a [^>]*></a>)?\s*([\d.]+)\s*(.*?)</h3>", h)
    if '<a name="0"></a>' in parts[0]:                              # (an untitled introduction)
        parts[:1] = ["", "0", "Introduction", "<p>" + parts[0].split('<a name="0"></a>', 1)[1]]
    for num, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        body = body.split("<h3", 1)[0]
        body = re.split(r'<aside|<div id="sidebar|<footer', body, maxsplit=1)[0]
        paras = []
        for p in re.findall(r'(?s)<p(?![^>]*footnotes)[^>]*>(.*?)</p>', body):
            p = re.sub(r"(?s)<sup>.*?</sup>", "", p)
            p = re.sub(r"</?(?:em|i)>", "*", p)
            p = html.unescape(re.sub(r"<[^>]+>", "", p))
            p = re.sub(r"\s+", " ", p).strip()
            if p and p != "THE END":
                paras.append(p)
        if paras:
            title = re.sub(r"(?s)<sup>.*?</sup>", "", title)
            out[num.strip(".")] = (_titlecase(html.unescape(re.sub(r"<[^>]+>", "", title)).strip()), paras)
    return out


def imagines() -> None:
    """Fairbanks's Loeb (1931; public domain in Canada, and in the US from 1 January 2027), from theoi.com: the Elder
    Philostratus's Imagines (chapter = book.picture, 0 his introduction) and Callistratus's
    Descriptions (chapter = statue); verse = a paragraph, the picture's name in italics first. Fairbanks's notes left
    out; theoi.com has only nine of the Younger Philostratus's seventeen pictures, so he is left out."""
    books = {}
    elder = {}
    for page in ("PhilostratusElder1A.html", "PhilostratusElder1B.html", "PhilostratusElder2A.html",
                 "PhilostratusElder2B.html"):
        elder.update(_theoi_sections(page))
    for name, d in (("Philostratus: Imagines", elder),

                    ("Callistratus: Descriptions", _theoi_sections("Callistratus.html"))):
        books[name] = {k: [f"*{title}*\n{paras[0]}"] + paras[1:] for k, (title, paras) in d.items()}
    expect(sum(k.startswith("1.") for k in books["Philostratus: Imagines"]) == 31
           and sum(k.startswith("2.") for k in books["Philostratus: Imagines"]) == 34
           and len(books["Callistratus: Descriptions"]) == 14,
           f"Imagines: {[list(v) for v in books.values()]}")
    save("classical/imagines.json", "trans. Arthur Fairbanks (1931)", {k: _verses(v) for k, v in books.items()})


# ── Hippocrates, vol. 4 (Jones, 1931) ────────────────────────────────────────

_GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")


def _loeb_english(t: str, heads: str) -> list:
    """the English paragraphs of a stretch of a Loeb's archive.org OCR: the Greek facing pages and their apparatus,
    the running heads (heads: a regex for their words), page numbers, line numbers and the English footnotes left out;
    hyphenated words and paragraphs run over a page joined; note marks dropped"""
    head = re.compile(r"\s*\b(?:" + heads + r"),?\s?\S{0,14}(?:\s\S{1,3})?\.?(?=\s|$)")
    paras, skip = [], False
    for c in re.split(r"\n\s*\n\s*\n+", t):
        s = c.strip()
        if not s:
            continue
        g = len(_GREEK.findall(s)) / len(s)
        if (re.fullmatch(r"[\d\s\]\[_]{1,8}|\d*\s*VOL\..*|[A-Za-z]{1,2}", s) or (len(s) < 60 and s.upper() == s and g < 0.1)
                or (len(s) < 60 and head.match(s))):
            skip = False                                    # (a page number or running head: a new page)
            continue
        if g > 0.05:
            skip = True                                     # (a Greek page, and its apparatus to the page's end)
            continue
        if re.match(r"\d{1,2} ?[A-Z‘“(]|[†*‘']\s", s):
            skip = True                                     # (the English notes, to the page's end)
        if skip:
            continue
        s = head.sub(" ", s)
        note = re.search(r"\n(?:\d{1,2}|[‘'*†]) [A-Z‘“(]", s)
        if note:                                            # (notes with no blank lines before them)
            s, skip = s[:note.start()], True
        s = re.sub(r"\n(?=[IVXL]{1,6}\. [A-Z])", "\n\n", s)                  # (a chapter opening with no blank line)
        for p in re.split(r"\n\s*\n", s):
            p = re.sub(r"(\w)- *\n\s*(\w)", r"\1\2", p)
            p = re.sub(r"\s+", " ", p).strip()
            if len(p) < 12 or re.fullmatch(r"[A-Z ,.;\-—|]+[^a-z]*", p):  # (stray marks; running heads)
                continue
            p = re.sub(r"(?<=[a-z.,;:!?’”])[\d}!]{1,2}(?=[\s,;:.—]|$)", "", p)
            p = re.sub(r"\s+([,;:.!?])", r"\1", re.sub(r"\s*_\s*", " ", p))
            if paras and not re.search(r"[.!?:’”\"]$", paras[-1]) and not re.match(r"[IVXLl1|ΙΧ]{1,6}(?:\.\d?)? [A-Z]", p):
                paras[-1] += " " + p
            else:
                paras.append(p)
    return paras

def hippocrates_jones() -> None:
    """W. H. S. Jones's Loeb Hippocrates, vol. 4 (1931; public domain in Canada, and in the US from 1 January 2027), from
    the archive.org OCR of the Toronto copy (hippocrates04hippuoft), whose English is clean: Nature of Man and Regimen
    in Health. Chapter = Jones's chapter, verse = a paragraph; the Greek, his notes and introduction left out."""
    t = _ia("hippocrates04hippuoft")
    a = t.index("l. He who is accustomed")
    b = t.index("HUMOURS", a + 1000)
    paras = [p.replace("Tue layman", "The layman").replace("man_ has", "man has").replace("giveit", "give it").replace("But ἴῃ summer", "But in summer").replace("one ἢ another", "one or another").replace("pains.1 ", "pains. ")
             for p in _loeb_english(t[a:b], "NATURE OF MAN|REGIMEN IN HEALTH")]
    works, cur, n = [], None, 0
    fix = str.maketrans({"l": "I", "1": "I", "|": "I", "Ι": "I", "Χ": "X", "Υ": "V"})
    for p in paras:
        m = re.match(r"([IVXLl1|ΙΧΥ]{1,6})(\.\d?)? (?=[A-Z‘“])", p)
        r = re.sub(r"(?<=I)L$", "I", m.group(1).translate(fix)) if m else ""     # (VIIL for VIII)
        num = roman(r) if m and re.fullmatch(r"[IVX]+", r) else None
        if num and (m.group(2) or num in (1, n + 1)) and (num == n + 1 or num == 1 or n + 1 < num <= n + 2):
            if num == 1:
                cur = {}
                works.append(cur)
            n = num
            cur[str(n)] = [p[m.end():]]
            continue
        if m and m.group(2) and cur is not None and num is None:   # (a numeral the OCR mangled past reading)
            n += 1
            cur[str(n)] = [p[m.end():]]
            continue
        cur[str(n)].append(p)
    expect(len(works) == 2, f"Hippocrates vol. 4: {[len(w) for w in works]} works")
    save("classical/hippocrates_jones.json", "trans. W. H. S. Jones (1931)",
         {"Nature of Man": _verses(works[0]), "Regimen in Health": _verses(works[1])})


STEPS = {"hippocrates": hippocrates_jones, "imagines": imagines, "summa": summa, "lucian": lucian_plutarch, "malmesbury": malmesbury, "cassiodorus": cassiodorus, "apostolic": apostolic_tradition, "rhetoric": cicero_rhetoric, "berkeley": berkeley,
         "horace": horace_epistles, "beowulf": beowulf}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
