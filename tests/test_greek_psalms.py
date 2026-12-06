"""Psalms numbered the Greek way: `!verse Psalm 22 orthodox` (Greek 22 is English 23), and the Greek-numbered
translations (Septuagint, Brenton, Vulgate, Church Slavonic) asked for by the English number. Their split psalms
used to go wrong: English 147:12 in the Vulgate recursed until it crashed, and English 116 showed 114's text."""
import asyncio
import unicodedata

import pytest

import translation_lookup as tl


@pytest.mark.parametrize("greek, verses, english", [
    (22, (None, None), ["Psalm 23"]),
    (50, (3, None), ["Psalm 51:3"]),
    (9, (None, None), ["Psalm 9", "Psalm 10"]),          # (one Greek psalm, two English)
    (9, (22, 24), ["Psalm 10:1-3"]),
    (9, (20, 23), ["Psalm 9:20-21", "Psalm 10:1-2"]),
    (113, (None, None), ["Psalm 114", "Psalm 115"]),
    (114, (None, None), ["Psalm 116:1-9"]),               # (two Greek psalms, one English)
    (115, (1, 2), ["Psalm 116:10-11"]),
    (146, (None, None), ["Psalm 147:1-11"]),
    (147, (1, None), ["Psalm 147:12"]),
    (8, (None, None), ["Psalm 8"]), (148, (1, None), ["Psalm 148:1"]), (151, (None, None), ["Psalm 151"]),
])
def test_greek_to_english(greek, verses, english):
    assert tl.greek_psalm_refs(greek, *verses) == english


@pytest.mark.parametrize("ref, expected", [
    ("Psalm 23", None),                                                     # (no `orthodox`: untouched)
    ("Psalm 22 orthodox", [("Psalm 23", "Greek Psalm 22")]),
    ("Ps 50:1 orth nkjv", [("Psalm 51:1 nkjv", "Greek Psalm 50:1")]),
    ("Psalm 9 orthodox kjv web", [("Psalm 9 kjv web", "Greek Psalm 9"), ("Psalm 10 kjv web", "Greek Psalm 9")]),
    ("Psalm 22 orthodox douay", [("Psalm 22 douay", "")]),                  # (the Douay is Greek-numbered already)
    ("John 3:16 orthodox", [("John 3:16", "")]),                            # (not a psalm: the word does nothing)
    ("Psalms orthodox", [("Psalms", "")]),
])
def test_orthodox_word(bot_module, ref, expected):
    from bot_commands.verse import greek_numbered
    assert greek_numbered(ref) == expected


# The local Greek and Slavonic psalters, asked for by the English number
@pytest.mark.parametrize("slug, ref, words", [
    ("LXX", "Psalm 23:1", "Κύριος ποιμαίνει με"),
    ("LXX", "Psalm 10:1", "ἵνα τί, Κύριε, ἀφέστηκας"),                     # (Greek 9:22)
    ("LXX", "Psalm 115:1", "μὴ ἡμῖν, Κύριε"),                               # (Greek 113:9)
    ("LXX", "Psalm 116:1", "Ἠγάπησα"),                                      # (Greek 114:1)
    ("LXX", "Psalm 116:10", "Ἐπίστευσα"),                                   # (Greek 115:1)
    ("LXX", "Psalm 147:12", "Ἐπαίνει, Ἰερουσαλὴμ"),                         # (Greek 147:1)
    ("CSL", "Psalm 116:10", "Веровах"),                                     # (its Psalm 114 is a verse short)
    ("CSL", "Psalm 147:1", "Хвалите Господа, яко благ псалом"),
])
def test_greek_numbered_translations(slug, ref, words):
    def bare(s):          # (without accents: the file's Greek and this file's may encode them differently)
        return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    result = tl.get_translation(ref, slug)
    assert result.get("found") and bare(words) in bare(result["text"]), (ref, result)


def test_brenton_divides_some_psalms_as_english_bibles_do(monkeypatch):
    """bolls.life's Brenton: Greek numbers, but psalm 9's verses and psalms 113-116 divided as in English Bibles."""
    chapters = {9: 38, 113: 8, 114: 18, 115: 19, 116: 2, 146: 11, 147: 9, 22: 6}
    asked = []

    def native(slug, book_id, chapter, book_raw=""):
        asked.append(chapter)
        return [{"verse": n, "text": f"Brenton {chapter}:{n}"} for n in range(1, chapters.get(chapter, 5) + 1)]

    monkeypatch.setattr(tl, "_fetch_native_chapter", native)
    assert tl.get_translation("Psalm 10:1", "LXXE")["text"] == "Brenton 9:21"
    assert tl.get_translation("Psalm 116:10", "LXXE")["text"] == "Brenton 115:10"
    assert tl.get_translation("Psalm 117:1", "LXXE")["text"] == "Brenton 116:1"
    assert tl.get_translation("Psalm 147:12", "LXXE")["text"] == "Brenton 147:1"
    assert tl.get_translation("Psalm 23:1", "LXXE")["text"] == "Brenton 22:1"


def test_verse_command_heads_the_psalm_with_both_numbers(bot_module, monkeypatch, fake_ctx):
    from bot_commands import verse
    asyncio.run(verse.verse_prefix.callback(fake_ctx, reference="Psalm 22:1 orthodox"))
    embed = fake_ctx.sent[0]["embed"]
    assert embed.title.startswith("Greek Psalm 22:1 · Psalms 23:1"), embed.title
    assert "shepherd" in embed.description
