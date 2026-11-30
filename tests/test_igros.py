"""Igros Kodesh, the Lubavitcher Rebbe's letters in Touger's English selections (scripts/build_igros.py): each
letter a chapter under its Igros Kodesh number, a paragraph a verse."""
import re

import pytest


@pytest.mark.parametrize("ref, words", [
    ("Igros Kodesh 99:2", "Be careful with regard to [the Sages'] coals, lest you be burnt."),
    ("Igrot Kodesh 99:1", "*To Chayim Aharon DovBer P.*"),                        # (a recipient heading)
    ("Igros Kodesh 0:4", '"In Lubavitch we do not hold miracles in esteem."'),     # (the unnumbered letter, 5692)
    ("Igros Kodesh 185:1", "B\"H, Thursday, 1 Nissan, 5705"),                       # (its number marked as a note)
    ("Igros Kodesh 141:3", "b) Since all the texts of the Tanya"),                  # (141*, its twin not selected)
    ("Igros Kodesh 98:1", "**I**sh **L**e'rei'eihu **U**Matonos **L**'evyonim"),   # (the acronym's initials)
    ("Igros Kodesh 306:9", "g) I am including below the response"),                # (li value=7; its note star out)
    ("Igros Kodesh 305:13", "(18 × $18)"),
])
def test_passages(lookup, ref, words):
    result = lookup.get_verse(ref)
    assert result.get("found"), ref
    assert words in result["text"], (ref, result["text"][:300])


def test_starred_letter_follows_its_twin(lookup):
    letter = lookup._data["jewish"]["Igros Kodesh"]["213"]
    starred = [k for k, t in letter.items() if t.startswith("*Letter 213 starred")]
    assert len(starred) == 1 and int(starred[0]) > 1


def test_gaps_name_the_nearest_letters(lookup):
    result = lookup.get_verse("Igros Kodesh 2")
    assert not result.get("found")
    assert "the nearest are 0 and 11" in result["error"]


def test_whole_and_clean(lookup):
    letters = lookup._data["jewish"]["Igros Kodesh"]
    assert len(letters) == 553 and list(letters)[:3] == ["0", "11", "12"]
    for number, verses in letters.items():
        assert [int(k) for k in verses] == list(range(1, len(verses) + 1)), number
        assert verses["1"].startswith("*"), number                                  # (the letter's title)
        for text in verses.values():
            assert not re.search(r"Back to text|Sichos In English|Copyright|<|>|&\w+;|\*\*\*", text), (number, text[:100])
            for line in text.split("\n"):
                assert line.count("**") % 2 == 0 and line.replace("**", "").count("*") % 2 == 0, (number, line[:100])
