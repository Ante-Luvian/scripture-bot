"""
Jewish and Christian works the library lacked (the owner's list, 2026-12-23):

  jerahmeel   The Chronicles of Jerahmeel (Gaster, 1899), from sacred-texts' archive: the compiler's preface as chapter 0,
              chapters I-XCVIII by Gaster's paragraph numbers ("Chronicles of Jerahmeel 25:5")
                                                                  -> data/jewish/jerahmeel.json
  melito      On Pascha (Hawthorne, 1975), sections 1-105     -> data/patristics/melito.json
  gregory     The History of the Franks (Brehaut, 1916, abridged), "book.chapter"; his bracketed summaries of the
              chapters he leaves out kept                      -> data/medieval/gregory_of_tours.json
  didascalia  The Didascalia Apostolorum (Gibson, 1903), chapters I-XXVI, each opening with its italic summary
                                                                  -> data/patristics/didascalia.json
  statutes    The Ethiopic Statutes of the Apostles (Horner, 1904): 1-21 the Apostolic Church Order
                                                                  -> data/patristics/statutes_of_the_apostles.json
  budge_coptic  Budge's Coptic Apocrypha (1913), the six English translations
                                                                  -> data/nt_apocrypha/coptic_apocrypha.json
  chronicle   Eusebius' Chronicle, Book 1 (Bedrosian, 2008, from the Armenian), by his pages 1-111
                                                                  -> data/patristics/eusebius_chronicle.json
  gobar       Photius, Bibliotheca codex 232, on Stephen Gobar (Harnack, 1923)
                                                                  -> data/patristics/photius_codex_232.json

The last three are from the Internet Archive's OCR (scripts/ia_text.py), used because it is good (the owner allowed
archive.org "if and only if the OCR isn't shitty", 2026-12-23): each was checked against a list of the words in it no
other large English text of the library has, and the misreadings found are mended by the tables below (the italic of
Gibson's summaries reads worst). Left out for poor OCR: Budge's Contendings of the Apostles (vol. 2: black-letter
openings, every line's quotation marks, frequent misreadings) and Cowley's Aramaic Papyri.

Afterwards: python scripts/clean_corpora.py.

    python scripts/build_religious_more.py [step ...]
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_world_texts import expect, roman, st_index, st_page  # noqa: E402

DATA = ROOT / "data"


def save(rel: str, source: str, books: dict, book_sources: dict = None) -> None:
    payload = {"source": source, **({"book_sources": book_sources} if book_sources else {}), "books": books}
    path = DATA / rel
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    for book, chapters in books.items():
        words = sum(len(v.split()) for c in chapters.values() for v in c.values())
        print(f"  {rel}: {book}: {len(chapters)} chapters, {sum(len(c) for c in chapters.values())} verses, {words:,} words")


def heading_case(s: str) -> str:
    small = {"a", "an", "and", "of", "the", "in", "on", "to", "by", "is", "this", "for", "with"}
    words = s.lower().split()
    return " ".join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(words))


# ── The Chronicles of Jerahmeel ────────────────────────────────────────────

def jerahmeel() -> None:
    chapters = {}
    pages = [(p, label) for p, label in st_index("bib/coj/index.htm") if re.match(r"bib/coj/coj\d{3}\.htm", p)]
    for page, label in pages:
        n = int(page[-7:-4])
        if n < 4:
            continue                                     # (title page, contents, Gaster's preface and introduction)
        t = st_page(page, by_link=True)
        t = re.sub(r"\s*\(###\)", "", t)                 # (the site's mark for Gaster's Hebrew words)
        t = re.sub(r"###", "…", t)
        text = re.sub(r"\s+", " ", t).strip()
        head, intro = "", ""
        if n == 4:
            chap = "0"
            text = re.sub(r"^CHRONICLES OF JERAHMEEL\.\s*", "", text)
        else:
            rn = label.split(".")[0].strip()
            chap = str(roman(rn))
            expect(int(chap) == n - 4, f"Jerahmeel {page} is chapter {chap}")
            m = re.search(rf"(?<![A-Za-z]){rn}\.\s*(?=\(1\))", text)
            before, text = (text[:m.start()], text[m.end():]) if m else ("", text)
            before = re.sub(r"^.*Internet Sacred Text Archive.*?(?:Previous|Next)\s*", "", before)   # (the site's menu)
            if not m:                                    # (chapter XCVIII, whose number the page leaves out of its text)
                text = re.sub(r"^.*Internet Sacred Text Archive.*?(?:Previous|Next)\s*", "", text)
            # the chapter's title in capitals ("THE FORMATION OF THE CHILD."), and any words of the compiler's before it
            caps = re.search(r"((?:[A-Z‘’'ḤḲṢṬ(),\-]+\s+)*[A-Z‘’'ḤḲṢṬ(),\-]{2,}\.)\s*$", before)
            if caps and len(caps.group(1)) > 3:
                head, intro = heading_case(caps.group(1).rstrip(".")), before[:caps.start()].strip()
            else:
                intro = before.strip()
        if n == 4:
            m = re.match(r"((?:[A-Z']+\s+)*[A-Z']+\.)\s*", text)
            head, text = heading_case(m.group(1).rstrip(".")), text[m.end():]
        parts = re.split(r"\((\d+)\)\s*", text)
        verses = {}
        lead = " ".join(x for x in (intro, parts[0].strip()) if x)
        if lead:
            verses["1" if len(parts) == 1 else "0"] = lead
        for num, body in zip(parts[1::2], parts[2::2]):
            body = body.strip()
            if num in verses:                            # (a "(3)" inside a verse: a cross-reference, kept)
                verses[list(verses)[-1]] += f" ({num}) {body}"
            else:
                verses[num] = body
        if head:
            first = next(iter(verses))
            verses[first] = f"*{head}*\n{verses[first]}"
        chapters[chap] = verses
    expect(len(chapters) == 99, f"Jerahmeel: {len(chapters)} chapters")
    save("jewish/jerahmeel.json", "trans. M. Gaster (1899)", {"Chronicles of Jerahmeel": chapters})


# ── Melito of Sardis, On Pascha ────────────────────────────────────────────
# Gerald F. Hawthorne's translation (1975), as silouanthompson.net gives it: 105 sections (one chapter: "On Pascha 102"),
# the outline's headings ("I. The Meaning of the OT Passover (11-71)") leading the sections they head, in italics; the
# manuscript's closing words ("The Peri Pascha of Melito. Peace to the one who wrote...") end section 105.

def melito() -> None:
    import html as _html
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "melito" / "st.html"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            "https://silouanthompson.net/?p=549", headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=60).read())
    t = path.read_text(encoding="utf-8")
    t = t[t.find("Introduction (1-10)") - 10:t.find("This translation, by Dr. Gerald")]
    verses, pending = {}, []
    for tag, body in re.findall(r"(?is)<(h[23]|p)\b[^>]*>(.*?)</\1>", t):
        s = _html.unescape(re.sub(r"<[^>]+>", "", body)).replace("\xa0", " ").strip()
        if not s:
            continue
        if tag.lower() != "p":
            pending.append(f"*{s}*")
            continue
        m = re.match(r"(\d+)\.\s+", s)
        if m and str(len(verses) + 1) == m.group(1):
            verses[m.group(1)] = "\n".join(pending + [s[m.end():]])
            pending = []
        else:                                            # (the closing words, after 105)
            last = list(verses)[-1]
            verses[last] += "\n" + s
    expect(len(verses) == 105, f"Melito: {len(verses)} sections")
    save("patristics/melito.json", "trans. Gerald F. Hawthorne (1975)", {"On Pascha": {"1": verses}})


# ── Gregory of Tours, History of the Franks ────────────────────────────────
# Brehaut's translation (1916), which leaves out much of the work, from the Medieval Sourcebook's full text of it:
# Books I-X, a chapter by Gregory's own number (Brehaut keeps them, with gaps where he omits), a paragraph a verse;
# each book's preface is its chapter 0 ("History of the Franks 1.0"... cited "History of the Franks 2:30"). Left out:
# the lists of chapter titles before each book, Halsall's and Brehaut's introductions, the bracketed notes ("[note: the
# Arians]").

def gregory() -> None:
    import html as _html
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "gregory" / "fordham.html"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            "https://sourcebooks.fordham.edu/basis/gregory-hist.asp",
            headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}), timeout=120).read())
    t = path.read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", t)
    t = re.sub(r"(?is)\[\s*<i>\s*<b>\s*note:[^\]]{0,1500}?</i>\s*\]|\[\s*note:[^\]]*\]", "", t)
    t = re.sub(r"\s+", " ", t)                           # (the page's own line wrapping)
    t = re.sub(r"(?is)</p>|<br\s*/?>", "\n", t)
    t = _html.unescape(re.sub(r"(?s)<[^>]+>", " ", t)).replace("\xad", "").replace("\xa0", " ")
    t = "\n".join(re.sub(r"\s+", " ", l).strip() for l in t.split("\n"))
    t = re.sub(r"\n{2,}", "\n", t)
    t = t[:t.rfind("Bibliography")] if "Bibliography" in t[-20000:] else t
    starts = list(re.finditer(r"HERE BEGINS (?:THE \w+ BOOK|BOOK \w+)[^\n]*\n", t))
    pre = re.search(r"HERE BEGINS GREGORY'S FIRST PREFACE\s*\n(.*?)HERE BEGIN THE CHAPTERS", t, re.S)
    expect(pre, "Gregory: no first preface")
    expect(len(starts) == 10, f"Gregory: {len(starts)} books")
    chapters = {}
    for b, m in enumerate(starts, 1):
        end = t.find("HERE BEGIN THE CHAPTERS", m.end())
        body = t[m.end():end if end > 0 else len(t)]
        body = re.sub(r"(?m)^\s*(?:-+|IN CHRIST'S NAME.*|HERE ENDS? .*|BOOK [IVX]+|[A-Z][A-Z ,.']+)\s*$", "", body)
        # the chapter marks: "12. " starting a sentence, numbers rising
        cur, last = "0", 0
        verses_of = {"0": [p.strip() for p in pre.group(1).split("\n")
                           if p.strip() and not re.fullmatch(r"BOOK [IVX]+", p.strip())] if b == 1 else []}
        bracket = False
        for para in [p.strip() for p in body.split("\n") if p.strip()]:
            if para == "[":                              # (Brehaut's bracketed summary of a chapter he leaves out)
                bracket = True
                continue
            alone = re.fullmatch(r"\[?\s*(\d{1,3})\.+\s*", para)       # (a chapter's number set on its own)
            if alone and last < int(alone.group(1)) <= last + 40:
                cur = alone.group(1)
                last = int(cur)
                bracket = bracket or para.startswith("[")
                continue
            if bracket:
                para, bracket = "[" + para, False
            pieces, pos = [], 0
            for cm in re.finditer(r"(?:(?<=^)|(?<=\[ )|(?<=\[)|(?<=[.!?\"'”’:;)\]] ))(\d{1,2})\.\s+(?=[A-Z\"“‘'(\[])", para):
                n = int(cm.group(1))
                if last < n <= last + 25:
                    pieces.append((cur, para[pos:cm.start()].strip()))
                    cur, last, pos = str(n), n, cm.end()
            pieces.append((cur, para[pos:].strip()))
            for c, s in pieces:
                if s == "[":
                    bracket = True
                    continue
                if bracket and s:
                    s, bracket = "[" + s, False
                if s:
                    verses_of.setdefault(c, []).append(s)
                else:
                    verses_of.setdefault(c, [])
        for c, paras in verses_of.items():
            if paras:
                chapters[f"{b}.{c}"] = {str(i): p for i, p in enumerate(paras, 1)}
    expect(len(chapters) > 150, f"Gregory: {len(chapters)} chapters")
    save("medieval/gregory_of_tours.json", "trans. Earnest Brehaut (1916), abridged", {"History of the Franks": chapters})


# ── Scans: the Internet Archive's OCR, where it is good (scripts/ia_text.py) ──

def _ia_fix(p: str) -> str:
    p = re.sub(r"\s+", " ", p).strip()
    p = re.sub(r"(?<![\d,.])\b1 (?=[a-z])", "I ", p)               # (the pronoun read as a figure)
    p = re.sub(r" ([;:?!])", r"\1", p)
    p = re.sub(r"(?:(?<=^)|(?<=\s))\" (?=\w)", "\"", p)              # (an opening quote, set off by the OCR)
    return p


def _ia_paras(ident: str, first: int, last: int, note=None, head=r"CHAPTER\s+[IVXL]+\.?$", small=0.82, book_size=False) -> list:
    """[(page, paragraph)] of the body over pages first..last, a paragraph a page break cut joined up again (the next
    page goes on in lower case, or the last didn't end a sentence); lines matching `note` (a footnote that escaped the
    small-type test) left out."""
    from ia_text import pages
    out = []
    for n, paras in pages(ident, words=True, small=small, book_size=book_size):
        if not first <= n <= last:
            continue
        for i, p in enumerate(paras):
            p = _ia_fix(p)
            if p.startswith("^ ") or re.match(r"(?:\^ ?|\d \*?)[A-Z]\w", p) and len(p) < 400:
                break                                    # (a footnote, its mark read as "^": the rest of the page is notes)
            if not p or (note and re.match(note, p)):
                continue
            heading_only = out and re.match(head, out[-1][1]) and len(out[-1][1]) < 40
            if out and not re.match(head, p) and not heading_only and (re.match(r"[a-z]", p) or ((i == 0 or p.startswith("(")) and not re.search(r"[.?!:\"”’')\]]$", out[-1][1]))):
                prev = out[-1][1]
                out[-1] = (out[-1][0], prev[:-1] + p if prev.endswith("-") else f"{prev} {p}")
            else:
                out.append((n, p))
    return out


# the Didascalia's misreadings, most in the italic of Gibson's chapter summaries, each checked against the scan's
# sense: OCR -> Gibson
_DIDASCALIA_OCR = {
    "tlie": "the", "tJie": "the", "tJte": "the", "tlte": "the", "Jie": "he", "abotit": "about", "Abotit": "About",
    "thoii": "thou", "uith": "with", "^uith": "with", "MattJiew": "Matthew", "tc/be": "to be", "jttdge": "judge",
    "jtidge": "judge", "s.aved": "saved", "tJtat": "that", "zvho": "who", "jttstice": "justice", "np": "up",
    "widoivs": "widows", "Wido^vs": "Widows", "vho": "who", "shotdd": "should", "jlear": "hear", "tne": "the",
    "JieatJien": "heathen", "t/ient": "them", "sJwuld": "should", "Hhat": "that", "snould": "should", "qtiiet": "quiet",
    "htimble": "humble", "honottred": "honoured", "tJteatrical": "theatrical", "heatlien": "heathen",
    "lieretics": "heretics", "ivlw": "who", "whicli": "which", "Jwod": "hood", "wlw": "who", "stattite": "statute",
    "condiict": "conduct", "wJio": "who", "wiU": "will", "ceimired": "censured", "witJiout": "without",
    "CJiurch": "Church", "ancl": "and", "tJuy": "they", "wnich": "which", "wno": "who", "phcenix": "phoenix",
    "gopdness": "goodness", "rnayest": "mayest", "priestjfV": "priest", "He1": "He", "2Then": "Then",
    "1A bout": "About", "1a ": "a ", "2a ": "a ", "'2ye": "ye", "2ye": "ye", "3[how]": "[how]",
    "^ *s g00^ tnat": "it is good that", "finc] j^ ancj": "find it, and", "MCj": "Me", "^vho": "who", "&yodz": "Yod",
    "3The": "The", "A bout": "About", "widow hood": "widowhood", "// is": "It is", "watch/idly": "watchfully",
    "/lands": "hands", "Korali": "Korah", "\\they honour]": "[they honour]", "Exhorting'": "Exhorting",
    "'the Bishopric": "the Bishopric", "justly '": "justly", "approach '": "approach", "neighbour '•.": "neighbour.",
    "Jier": "her", "lie repent": "he repent", "lof": "of", "4- and": "+ and", "(S. 4-": "(S. +", "l'm the evening": "In the evening",
}


def _split_long(p: str, most: int = 2400) -> list:
    """A page-long paragraph in pieces at sentence ends, none over `most` characters."""
    if len(p) <= most:
        return [p]
    out, cur = [], ""
    sentences = []
    for s in re.split(r"(?:(?<=[.?!])|(?<=[.?!][\"”’])) (?=[\"“‘]?[A-Z])", p):
        sentences.extend(re.split(r"(?<=;) ", s) if len(s) > most else [s])
    for s in sentences:
        if cur and len(cur) + len(s) + 1 > most:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}" if cur else s
    return out + ([cur] if cur else [])


def didascalia() -> None:
    chapters, cur, summary_next = {}, None, False
    # the translation, Gibson's pp. 1-111; footnotes left in by the OCR ("1 Cod. unmarried.", "1 M. of the Lord.")
    # and a signature mark ("D. B")
    note = r"(?:\d+ (?:Cod|M|marg|Harris|Lagarde|cf)\b|[A-Z]\. ?[A-Z]$|\(?Codex Sangerman)"
    for n, p in _ia_paras("didascaliaaposto00gibsuoft", 29, 139, note):
        if True:
            m = re.fullmatch(r"CHAPTER\s+([IVXL]+)\.?", p)
            if m:
                cur, summary_next = str(roman(m.group(1))), True
                chapters[cur] = []
                continue
            if cur == "5" and p.startswith("Also teaches the Bishop, that he"):
                cur, summary_next = "6", True            # (Chapter VI's heading not read)
                chapters[cur] = []
            if cur is None:
                continue
            for bad, good in _DIDASCALIA_OCR.items():
                p = re.sub(rf"(?<![\w^']){re.escape(bad)}(?!\w)" if bad[-1].isalnum() else rf"(?<![\w^']){re.escape(bad)}",
                           good, p)
            p = re.sub(r"(?<![\w])[Jx](?=(?:the|not|nor|of|one|and|that|how)\b)", "", p)   # (Gibson's ⌈ ⌉ read as J, x)
            p = re.sub(r"\(R\.2\+", "(R. +", p)
            p = re.sub(r"^Chapter I\. \\?\[?About the simple and natural law\W*\]?\s*", "", p)
            if summary_next:
                # where the scan's text goes on from the italic summary with no indent, the OCR ran them together
                body = {"3": "i. Again, let the woman", "5": "It is required of thee", "6": "Therefore judge severely",
                        "25": "We therefore have begun", "26": "The opinion therefore which"}.get(cur)
                rest = ""
                if body and body in p:
                    p, rest = p.split(body, 1)
                    rest = re.sub(r"^i\. ", "", body) + rest
                chapters[cur].append(f"*{p.strip().rstrip('.')}.*")
                if rest:
                    chapters[cur].extend(_split_long(rest))
                summary_next = False
            else:
                chapters[cur].extend(_split_long(p))
    expect(len(chapters) == 26, f"Didascalia: {len(chapters)} chapters")
    books = {"Didascalia Apostolorum": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}}
    save("patristics/didascalia.json", "trans. Margaret Dunlop Gibson (1903)", books)


_STATUTES_OCR = {
    "g^ven": "given", "Am€n": "Amen", "K^fas": "Kefas", "Tom§s": "Tomas", "P^tros": "Petros", "KefaS": "Kefas",
    "thejr": "their", "gfiven": "given", "gfivest": "givest", "gfiving": "giving", "noly": "holy", "g^nt": "grant",
    "gprant": "grant", "ordg^ined": "ordained", "g^rant": "grant", "grrand": "grand", "tiiem": "them", "tfaev": "they",
    "soi^t": "sought", "broi^t": "brought", "pnayer": "prayer", "axkl": "and",
    "fiiU": "full", "g^ve": "give", "Eulog^a": "Eulogia", "regeneratioa": "regeneration", "prqare": "prepare",
    "tlio": "the", "incorinptible": "incorruptible", "resurrectioo": "resurrection", "evfl": "evil", "spixit": "spirit",
    "thenu": "them", "havii": "having", "hcdy": "holy", "widi": "with", "uriio": "unto", "b^ytised": "baptised",
    "eariy": "early", "b^ises": "baptises", "Sfnrit": "Spirit", "Aposdes": "Apostles", "Aposde": "Apostle",
    "liot": "not", "g^ce": "grace", "g^ace": "grace", "bom": "born", "plax:e": "place", "speecL": "speech",
    "transgp-ess": "transgress", "judgpnent": "judgment", "Gkxl": "God", "etnain": "remain", "r^eneration": "regeneration",
    "tliee": "thee", "Paraklltos": "Paraklitos", "Iamb": "lamb", "h'im": "him", "htm": "him",
    "(Jit.": "(lit.", "{lit.": "(lit.", "Jit.": "lit.",
}


def statutes() -> None:
    """Horner's translation of the Ethiopic Statutes of the Apostles (the Sinodos): Statutes 1-21 are the Apostolic
    Church Order, 22-48 the Apostolic Tradition, the rest from the Apostolic Constitutions' eighth book. Chapters are
    Horner's statute numbers as printed (he has no 26 or 49, and two 40s: the second goes on in the first); the
    opening blessing is chapter 0."""
    chapters, cur, last = {"0": []}, "0", 0
    digits = str.maketrans({"I": "1", "l": "1", "i": "1", "D": "0", "O": "0", "o": "0", "a": "0", "S": "5", "$": "5"})
    for n, p in _ia_paras("statutesapostle00unkngoog", 173, 278, r"\d+$|Statutes of the Apostles$",
                          head=r"(?:\d+\s+)?Statute\s"):
        p = re.sub(r"^TRANSLATION OF THE ETHIOPIC TEXT\s*", "", p)
        p = re.sub(r"'The service of that to which man comes,' probably confusion .*? two\.' ", "", p)   # (a footnote)
        for bad, good in _STATUTES_OCR.items():
            p = re.sub(rf"(?<![\w^']){re.escape(bad)}(?!\w)", good, p)
        p = re.sub(r"\{lit\.? ", "(lit. ", p)
        p = re.sub(r" ?\^(?=[\s,.;:)]|$)", "", p)                       # (note marks)
        m = re.match(r"(?:\d+\s+)?Statute\s+([\dIlDOoaiS$ ]{1,4}?)[.,*]?\s+(?=[A-Z(])", p)
        if m:
            raw = m.group(1).replace(" ", "").translate(digits)
            num = int(raw) if raw.isdigit() and 0 < int(raw) <= last + 3 else last + 1
            p = p[m.end():]
            if num > last:
                cur, last = str(num), num
                chapters.setdefault(cur, [])
            else:
                p = f"*Statute {num}* {p}"
        chapters[cur].extend(_split_long(p))
    expect(len(chapters) > 65, f"Statutes: {len(chapters)} chapters")
    books = {"Statutes of the Apostles": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items() if vs}}
    save("patristics/statutes_of_the_apostles.json", "trans. G. Horner (1904), from the Ethiopic", books)


def _budge_clean(p: str) -> str:
    """Budge's translations: his marks of the manuscript's pages ("|"), note marks, and the Coptic of a Greek word he
    gives in brackets after its English, which the OCR can't read ("(eTCi&.CTHpiolt)")."""
    p = re.sub(r"\s*\|\s*", " ", p)
    p = re.sub(r"(?:(?<=\s)|(?<=^)|(?<=[a-z]))Fo[lIij1][.,]?(?:\s?\d+)?(?:\s?[abd&6])?(?=[\s.,;:]|$)\.?", "", p)   # (his folio marks)
    p = re.sub(r"\s?\(([^()]{1,40})\)", lambda m: "" if re.search(r"[&^\\<>«»£©®@*~]|[a-z][A-Z]|\d[a-zA-Z]|[a-zA-Z]\d",
                                                                      m.group(1)) else m.group(0), p)
    p = re.sub(r"(?<=\w)[\^®]+[\d\"'’]*|\s[\^®]+[\d\"'’]*(?=[\s,.;:])", "", p)
    p = re.sub(r"(?<=[\w.,;:!?’'])['’\"]?\^+", "", p)
    # a run of the OCR's Coptic (three or more such words, a short word or two between them allowed)
    toks = p.split(" ")
    coptic = [bool(re.search(r"[«»&£©€^\\]|[a-z][A-Z]|[A-Z]{2,}[a-z]|\w\.\w\w", t)) for t in toks]
    drop, i = set(), 0
    while i < len(toks):
        if coptic[i]:
            j, last, n = i, i, 0
            while j < len(toks) and (coptic[j] or (j - last <= 2 and len(toks[j]) <= 6 and toks[j].islower())):
                if coptic[j]:
                    last, n = j, n + 1
                j += 1
            if n >= 3:
                drop.update(range(i, last + 1))
            i = last + 1
        else:
            i += 1
    p = " ".join(t for k, t in enumerate(toks) if k not in drop)
    p = re.sub(r" \(?[^\s()]*[«€\\][^\s]*?(?=[\s?.,;:]|$)\)?", "", p)          # (a lone Coptic word)
    for bad, good in {"I3clU/ ": "", "j ^{\\\\ relate": "I relate", "Arch- F0U6O bishop": "Archbishop",
                      "holokottinoi'V": "holokottinoi';", "which;is": "which is", "OE APA": "OF APA",
                      "Ever3rthing": "Everything", "ever3rthing": "everything", "Pai'adise": "Paradise",
                      "h'ke": "like", "g'ain": "grain", "l)e": "be", "H6rsiesios": "Horsiesios"}.items():
        p = p.replace(bad, good)
    p = re.sub(r"\s{2,}", " ", p).strip()
    return p


def _english(p: str) -> bool:
    """Whether a paragraph is English, not the OCR's reading of Coptic or Ethiopic."""
    letters = re.findall(r"[A-Za-z]+", p)
    words = [w for w in letters if len(w) > 2]
    common = sum(w.lower() in {"the", "and", "of", "unto", "him", "his", "that", "which", "said", "they", "thou",
                                "with", "for", "was", "had", "who", "not", "this", "from", "into", "when", "them"}
                 for w in words)
    return bool(words) and (common >= 2 or (len(words) <= 6 and common >= 1)) and \
        len(re.findall(r"[^\w\s.,;:!?'’\"“”()\[\]—-]", p)) < 0.03 * len(p)


def budge_coptic() -> None:
    """Budge's Coptic Apocrypha in the Dialect of Upper Egypt (1913), the English only: each work a book, its own
    text chapter 1 and its appendices after (Pisentius: the Memphitic Life's three stories, 2; the Ethiopic
    Synaxarium's notice, 3. Bartholomew: the Synaxarium's notice, 2). Left out: the Paris fragments of the Book of the
    Resurrection, whose page is more of Budge's notes and Coptic than English."""
    ident = "copticapocryphai00budguoft"
    works = [
        ("The Book of the Resurrection of Christ by Bartholomew", [(370, 406), (422, 423)]),
        ("The Repose of Saint John the Evangelist", [(424, 431)]),
        ("The Mysteries of Saint John and the Holy Virgin", [(432, 448)]),
        ("The Life of Pisentius", [(449, 512), (513, 521), (524, 525)]),
        ("Encomium on John the Baptist", [(526, 542)]),
        ("The Instructions of Apa Pachomius", [(543, 573)]),
    ]
    books = {}
    for title, ranges in works:
        chapters = {}
        for c, (a, b) in enumerate(ranges, 1):
            verses = []
            for n, p in _ia_paras(ident, a, b, r"\d+$|[A-Z][a-z]?$|[A-Z]{1,2} [a-z]$|\(Brit\. Mus\.|Rendering doubtful",
                                  head=r"$^", small=0.93, book_size=True):
                p = _budge_clean(p)
                if not p or not _english(p) or (len(p) < 90 and p.upper() == p):
                    continue                             # (Coptic or Ethiopic, a running title in capitals)
                verses.extend(_split_long(p))
            # the work's title in capitals, which the OCR may break in lines: one italic heading
            # (the manuscript's own titles, in capitals the OCR reads worst: the Encomium's long one kept and mended,
            # the rest, short and garbled, left out)
            def caps(v):
                letters = re.findall(r"[A-Za-z]", v)
                return letters and sum(ch.isupper() for ch in letters) >= 0.6 * len(letters)
            title_lines = []
            while verses and caps(verses[0]):
                title_lines.append(verses.pop(0))
            if title_lines and title.startswith("Encomium"):
                head = " ".join(title_lines).replace("Foij a ", "").replace("CON- STANTINOPLE", "CONSTANTINOPLE")
                head = head.replace('CHRY" SOSTOM', "CHRYSOSTOM").replace("TO SEE? IN THE PEACE OF GODL", "TO SEE?' IN THE PEACE OF GOD!")
                head = head.replace(" AMEN.", " Amen.")
                head = head[:1] + head[1:].lower()
                head = re.sub(r"\b(saint|apa|john|constantinople|christ|god|baptist|matthew|chrysostom|gospel|herod|"
                              r"golden-mouth|forerunner|amen)\b", lambda m: m.group(1).capitalize(), head)
                head = re.sub(r"(?<=[?!] )([a-z])", lambda m: m.group(1).upper(), head)
                head = head.replace("peace of godl", "peace of God!").replace("'what went", "'What went")
                head = head.replace("to see? In the", "to see?' In the")
                verses.insert(0, f"*{head}*")
            if verses and verses[0].startswith("THE APOSTLE (From the Ethiopic"):
                verses.pop(0)
            verses = [v.replace("The subject 5 of", "The subject of") for v in verses]
            chapters[str(c)] = {str(i): v for i, v in enumerate(verses, 1)}
        books[title] = chapters
    expect(sum(len(v) for c in books.values() for v in c.values()) > 300, "Budge: too few paragraphs")
    save("nt_apocrypha/coptic_apocrypha.json", "trans. E. A. Wallis Budge (1913)", books)


def _tertullian(name: str) -> str:
    import urllib.request
    path = ROOT / "scripts" / ".cache" / "tertullian" / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(urllib.request.Request(
            f"https://www.tertullian.org/fathers/{name}", headers={"User-Agent": "ScriptureBotCorpusBuilder/1.0"}),
            timeout=60).read())
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def _blocks(t: str) -> list:
    """An HTML page as paragraphs; a heading comes back as ("h", text), a paragraph as ("p", text)."""
    import html as _html
    t = re.sub(r"(?is)<(h[1-6])\b[^>]*>(.*?)</\1>", lambda m: "\n\n@@H " + re.sub(r"\s+", " ", m.group(2)) + "\n\n", t)
    t = re.sub(r"(?i)<(p|br|hr|center|div|table|tr)\b[^>]*>|</(p|center|div|tr|table)>", "\n\n", t)
    t = _html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    out = []
    for b in re.split(r"\n\s*\n", t):
        b = re.sub(r"\s+", " ", b).strip()
        if b.startswith("@@H "):
            out.append(("h", b[4:].strip()))
        elif b:
            out.append(("p", b))
    return out


# ── Eusebius, Chronicle, Book 1 ────────────────────────────────────────────
# Robert Bedrosian's translation (2008) from the Armenian, the only full witness to Book 1 (placed by him in the public
# domain), as Roger Pearse's tertullian.org gives it: a chapter for each page of Bedrosian's printed edition, which the online text numbers [1]-[111],
# a paragraph a verse, the headings (Berossus, Abydenus, Manetho's dynasties...) in italics leading what they head.
# Left out: the "[g12]" marks, the page ends of Aucher's Armenian edition (1818). Book 2, the tables, survives in Jerome's Latin.

def chronicle() -> None:
    t = _tertullian("eusebius_chronicon_02_text.htm")
    t = t[t.find("</h1>") + 5:t.find("This text was translated and placed online")]
    t = re.sub(r"\s*\[g\d+\]", "", t)

    def table(m):                                        # (a king-list table: one verse, a line a row, "1. Alorus 10 sars")
        rows = []
        for row in re.findall(r"(?is)<tr\b.*?</tr>", m.group(0)):
            cells = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", row)]
            cells = [c for c in cells if c]
            if cells:
                if re.fullmatch(r"\d+", cells[0]) and len(cells) > 1:
                    cells[0] += "."
                rows.append(" ".join(cells))
        return "<p>" + " @@BR ".join(rows) + "</p>"
    t = re.sub(r"(?is)<table\b.*?</table>", table, t)
    chapters, cur, pending = {}, None, []
    for kind, s in _blocks(t):
        s = s.replace(" @@BR ", "\n")
        m = re.match(r"\[(\d+)\]\s*", s)
        if m:
            cur, s = m.group(1), s[m.end():]
            expect(cur not in chapters and int(cur) == len(chapters) + 1, f"Chronicle: section {cur} out of order")
            chapters[cur] = []
        if kind == "h":
            if s:
                pending.append(f"*{s.strip('* ')}*")
            continue
        chapters[cur].append("\n".join(pending + [s]))
        pending = []
    if pending:
        chapters[cur].append("\n".join(pending))
    expect(len(chapters) == 111, f"Chronicle: {len(chapters)} sections")
    save("patristics/eusebius_chronicle.json", "trans. Robert Bedrosian (2008), from the Armenian",
         {"Chronicle (Eusebius)": {c: {str(i): v for i, v in enumerate(vs, 1)} for c, vs in chapters.items()}})


# ── Photius, Bibliotheca, codex 232 (Stephen Gobar) ────────────────────────
# Adolf von Harnack's translation (Harvard Theological Review 16, 1923) of Photius's whole notice of Stephen Gobar's
# collection of contradictory sayings of the Fathers; Photius's own remarks are in square brackets. Chapter 1: the
# notice's opening and Gobar's 52 general chapters (verse 0 the opening, then one verse per chapter, by its number);
# chapter 2: the 18 special chapters, by number, after Photius's note introducing them. Harnack's study and notes
# around it are left out, and his footnote numbers and page marks.

def gobar() -> None:
    t = _tertullian("harnack_stephen_gobar.htm")
    t = t[t.find("Codex CCXXXII</b>") + 17:t.find("The Person and Work of Gobarus")]
    t = re.sub(r"(?is)<a href=\"#\d+\">\s*<sup>\d+</sup>\s*</a>", "", t)
    t = re.sub(r"(?is)<a name=\"p\d+\">\s*<span class=pb>\|\d+</span>\s*</a>", " ", t)
    paras = [s for _, s in _blocks(t)]
    paras = [re.sub(r"\s*§\s*1\.?$", "", p).strip() for p in paras]
    paras = [p for p in paras if p]
    expect(paras[-1].startswith("[As far as this"), f"Gobar: ends {paras[-1][:40]!r}")
    # (a paragraph is a verse under the first chapter number it gives; where Photius runs several together, "(38)...
    # (41)" or the special chapters "(1)...(5)", they stay one verse under the first, the numbers kept in the text)
    one, two, part = {"0": []}, {"0": []}, 1
    for p in paras:
        if p.startswith("[So far the author has treated"):
            part = 2
        target = one if part == 1 else two
        m = re.match(r"(?:\[[^\]]*\]\s*)?\((\d+)\)\s*", p)
        if not m:
            last = list(target)[-1]
            if last == "0":
                target["0"].append(p)
            else:
                target[last] += "\n" + p
        elif p.startswith("("):
            target[m.group(1)] = p[m.end():]
        else:                                            # (Photius's note, then the chapter it introduces)
            target[m.group(1)] = p
    one["0"], two["0"] = "\n".join(one["0"]), "\n".join(two["0"])
    expect(len(one) == 50 and len(two) == 9, f"Gobar: {len(one) - 1} and {len(two) - 1} verses")
    save("patristics/photius_codex_232.json", "trans. Adolf von Harnack (1923)",
         {"Bibliotheca, Codex 232 (Stephen Gobar)": {"1": one, "2": two}})


STEPS = {"jerahmeel": jerahmeel, "melito": melito, "gregory": gregory, "didascalia": didascalia, "statutes": statutes,
         "budge_coptic": budge_coptic, "chronicle": chronicle, "gobar": gobar}

if __name__ == "__main__":
    for name in sys.argv[1:] or list(STEPS):
        print(name)
        STEPS[name]()
