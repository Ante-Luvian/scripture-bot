"""
Works cited in the notes of Soφia's local collections (Charlesworth's OTP, Elliott, Holmes; listed in
Projects\\Pseudepigrapha\\missing_texts.md) that the library lacked, where a public-domain English exists:

  zachariah   The Syriac Chronicle of Zachariah of Mitylene (Hamilton and Brooks, 1899), from tertullian.org: Books
              1-10 and 12 (Book 11 is lost; Book 1 chapters 2-8 the translators left out), "book.chapter" with each
              book's list of chapters as its chapter 0; Book 10's fragments under the first chapter they cover
                                                                  -> data/patristics/zachariah_chronicle.json

Afterwards: python scripts/clean_corpora.py.

    python scripts/build_cited.py [step ...]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_religious_more import _blocks, _tertullian, save  # noqa: E402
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


STEPS = {"praeparatio": praeparatio, "zachariah": zachariah, "onomasticon": onomasticon, "cicero": cicero, "theocritus": theocritus,
         "aristophanes": aristophanes, "romances": romances, "ptahhotep": ptahhotep}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
