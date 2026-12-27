# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tries how tools/kakunin.py reads the sources out of a document.

    python tools/test_kakunin.py
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kakunin  # noqa: E402


def sources(text):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "doc.adoc")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return kakunin.sources(path)


def urls(text):
    return [u for u, _, _ in sources(text)]


class UrlEndTest(unittest.TestCase):
    def test_an_adoc_link_ends_at_its_bracket(self):
        self.assertEqual(urls("* https://www.crowdsec.net/pricing[crowdsec.net]\n"),
                         ["https://www.crowdsec.net/pricing"])

    def test_full_width_brackets_end_a_url(self):
        text = "料金\uff08https://www.crowdsec.net/pricing\uff09や説明書\uff08https://docs.crowdsec.net/u/console/intro/\uff09に書かれています\n"
        self.assertEqual(urls(text), ["https://www.crowdsec.net/pricing", "https://docs.crowdsec.net/u/console/intro/"])

    def test_japanese_quotes_end_a_url(self):
        self.assertEqual(urls("「https://ganigeorgiev.com/pocketbase/pocketbase」とあります\n"),
                         ["https://ganigeorgiev.com/pocketbase/pocketbase"])

    def test_a_markdown_link_and_japanese_punctuation_end_a_url(self):
        text = "[国税庁](https://www.nta.go.jp/taxes/a.htm)と https://www.soumu.go.jp/b.html、それに https://www.maff.go.jp/c.html。\n"
        self.assertEqual(urls(text), ["https://www.nta.go.jp/taxes/a.htm", "https://www.soumu.go.jp/b.html",
                                      "https://www.maff.go.jp/c.html"])

    def test_a_query_stays_in_the_url(self):
        self.assertEqual(urls("https://bugzilla.redhat.com/show_bug.cgi?id=1317620[redhat.com]\n"),
                         ["https://bugzilla.redhat.com/show_bug.cgi?id=1317620"])


class NotSourcesTest(unittest.TestCase):
    def test_code_and_our_own_sites_are_not_sources(self):
        text = ("`https://www.nta.go.jp/in-code` と https://aiai.aiseed.dev/sagasu.html と\n"
                "https://github.com/aiseed-dev/aiai と https://サーバーのアドレス/callback/google\n"
                "----\nhttps://www.nta.go.jp/in-a-block\n----\n"
                "https://www.nta.go.jp/a-source\n")
        self.assertEqual(urls(text), ["https://www.nta.go.jp/a-source"])


class DateTest(unittest.TestCase):
    def test_a_source_takes_the_date_of_its_section_and_else_of_the_file(self):
        text = ("== 一つ目\nhttps://www.nta.go.jp/a 2026-09-25 に確かめました。\n"
                "== 二つ目\nhttps://www.nta.go.jp/b\n"
                "== 三つ目\nhttps://www.nta.go.jp/c 2026-10-02 に確かめました。2026-12-07 に確かめ直しました。\n")
        self.assertEqual([(u, d) for u, _, d in sources(text)],
                         [("https://www.nta.go.jp/a", "2026-09-25"), ("https://www.nta.go.jp/b", "2026-12-07"),
                          ("https://www.nta.go.jp/c", "2026-12-07")])

    def test_no_date_anywhere_gives_none(self):
        self.assertEqual([d for _, _, d in sources("https://www.nta.go.jp/a\n")], [None])


class FetchTest(unittest.TestCase):
    def test_an_unreadable_url_is_reported_not_raised(self):
        self.assertEqual(kakunin.fetch("https://x[y"), ("ValueError", "https://x[y"))


if __name__ == "__main__":
    unittest.main()
