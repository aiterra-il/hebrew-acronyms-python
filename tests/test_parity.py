from __future__ import annotations

import json
import unittest
from pathlib import Path

import hebrew_acronyms
from hebrew_acronyms import (
    ACRONYMS,
    CATEGORIES,
    category_label,
    expand,
    find_acronyms,
    lookup,
    normalize,
    search,
)

FIXTURES = json.loads(Path(__file__).with_name("fixtures.json").read_text(encoding="utf-8"))


class DictionaryTest(unittest.TestCase):
    def test_every_entry_has_a_known_category(self):
        self.assertEqual(len(ACRONYMS), 414)
        for entry in ACRONYMS:
            self.assertTrue(entry.meanings, entry.acronym)
            for meaning in entry.meanings:
                self.assertIn(meaning.category, CATEGORIES, entry.acronym)

    def test_merged_entries_match_the_javascript_package(self):
        for normalized, acronym, meanings in FIXTURES["entries"]:
            entry = lookup(acronym)
            self.assertEqual(entry.normalized, normalized)
            self.assertEqual([[item.text, item.category] for item in entry.meanings], meanings, acronym)

    def test_category_labels(self):
        self.assertEqual(category_label("army"), "צבא וביטחון")
        self.assertEqual(category_label("nope"), "")

    def test_package_is_typed_and_versioned(self):
        self.assertTrue(Path(hebrew_acronyms.__file__).with_name("py.typed").exists())
        self.assertRegex(hebrew_acronyms.__version__, r"^\d+\.\d+\.\d+$")


class ParityTest(unittest.TestCase):
    def test_normalize(self):
        for word, expected in FIXTURES["normalize"]:
            self.assertEqual(normalize(word), expected, repr(word))

    def test_lookup(self):
        for word, acronym, prefix, meaning_count in FIXTURES["lookup"]:
            entry = lookup(word)
            if acronym is None:
                self.assertIsNone(entry, repr(word))
                continue
            self.assertEqual((entry.acronym, entry.prefix, len(entry.meanings)), (acronym, prefix, meaning_count), repr(word))

    def test_expand(self):
        for sentence, ambiguous, expected in FIXTURES["expand"]:
            self.assertEqual(expand(sentence, ambiguous=ambiguous), expected, repr(sentence))

    def test_find_acronyms(self):
        for sentence, hits in FIXTURES["find"]:
            found = [[hit.match, hit.index, hit.entry.acronym, hit.entry.prefix] for hit in find_acronyms(sentence)]
            self.assertEqual(found, hits, repr(sentence))

    def test_search(self):
        for query, category, limit, expected in FIXTURES["search"]:
            options = {"category": category}
            if limit is not None:
                options["limit"] = limit
            found = [[entry.acronym, len(entry.meanings)] for entry in search(query, **options)]
            self.assertEqual(found, expected, repr((query, category, limit)))


class ExamplesTest(unittest.TestCase):
    def test_readme_examples(self):
        self.assertEqual(expand("המנכ״ל אישר את הדו״ח של רו״ח"), "מנהל כללי אישר את דין וחשבון של רואה חשבון")
        self.assertEqual(expand('מחיר כולל מע"מ'), "מחיר כולל מס ערך מוסף")
        self.assertEqual(lookup('ובצה"ל').prefix, "וב")
        self.assertEqual(lookup("צה״ל").meanings[0].text, "צבא הגנה לישראל")
        self.assertIsNone(lookup("שלום"))
        self.assertEqual(search("מנכ")[0].acronym, "מנכ״ל")
        self.assertIn("מע״מ", [entry.acronym for entry in search("מס ערך")])
        self.assertEqual([(hit.match, hit.index) for hit in find_acronyms("חברה בע״מ, כולל מע״מ")], [("בע״מ", 5), ("מע״מ", 16)])

    def test_ambiguous_acronyms_stay_unless_asked(self):
        self.assertEqual(expand("נסענו לב״ב"), "נסענו לב״ב")
        self.assertNotEqual(expand("נסענו לב״ב", ambiguous="first"), "נסענו לב״ב")

    def test_plain_quoted_words_are_not_acronyms(self):
        self.assertEqual(expand('ראו "אמן"'), 'ראו "אמן"')

    def test_non_text_input(self):
        self.assertEqual(normalize(None), "")
        self.assertEqual(expand(None), "")
        self.assertEqual(find_acronyms(None), [])
        self.assertIsNone(lookup(None))


if __name__ == "__main__":
    unittest.main()
