# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for mail-inbound's attachment check (only the allowed kinds pass) and the mark for 疑わしい.

    python3 kanri/mail/test_mail_inbound.py
"""
import http.client
import importlib.machinery
import importlib.util
import base64
import email
import io
import os
import socket
import tempfile
import threading
import time
import unittest
import zipfile
import zlib
from email.message import EmailMessage

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = "test-token"


def load():
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "token"), "w") as f:
        f.write(TOKEN)
    os.environ["CREDENTIALS_DIRECTORY"] = d
    with socket.socket() as s:  # a port nobody listens on: Dovecot is "down"
        s.bind(("127.0.0.1", 0))
        os.environ["LMTP_PORT"] = str(s.getsockname()[1])
    loader = importlib.machinery.SourceFileLoader("mail_inbound", os.path.join(HERE, "mail-inbound"))
    spec = importlib.util.spec_from_loader("mail_inbound", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


M = load()
PDF = b"%PDF-1.7\n..."
PNG = b"\x89PNG\r\n\x1a\n...."
JPG = b"\xff\xd8\xff\xe0...."


def mail(*files):
    m = EmailMessage()
    m["From"] = "a@example.com"
    m["To"] = "b@example.org"
    m["Subject"] = "test"
    m.set_content("本文です。")
    for name, data in files:
        m.add_attachment(data, maintype="application", subtype="octet-stream", filename=name)
    return m


def zipped(*entries, encrypted=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in entries:
            z.writestr(name, data)
    data = bytearray(b.getvalue())
    if encrypted:  # zipfile cannot write a password, so set the "encrypted" bit by hand
        for sig, at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            i = data.find(sig)
            while i >= 0:
                data[i + at] |= 0x1
                i = data.find(sig, i + 4)
    return bytes(data)


def office(*entries):
    return zipped(("[Content_Types].xml", b"<Types/>"), ("word/document.xml", b"<w/>"), *entries)


EXT = (b'<Relationships><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
       b'relationships/%s" Target="http://example.com/t" TargetMode="External"/></Relationships>')


def check(m):
    return M.refused_attachment(m.as_bytes())


def raw_mail(part):
    """A mail with one hand-written part, for header shapes EmailMessage will not write."""
    return (b'From: a@example.com\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary="B"\r\n\r\n'
            b"--B\r\nContent-Type: text/plain\r\n\r\nhello\r\n--B\r\n" + part + b"\r\n--B--\r\n")


class Allowed(unittest.TestCase):
    def test_plain_mail_passes(self):
        self.assertIsNone(check(mail()))

    def test_allowed_kinds_pass(self):
        self.assertIsNone(check(mail(("見積.pdf", PDF), ("a.PNG", PNG), ("写真.jpeg", JPG), ("b.jpg", JPG),
                                     ("メモ.txt", "こんにちは".encode()), ("表.csv", "a,b".encode("cp932")),
                                     ("c.adoc", b"= x"), ("d.md", b"# x"), ("e.txt", "x".encode("utf-16")))))

    def test_office_passes(self):
        self.assertIsNone(check(mail(("a.docx", office()), ("b.xlsx", office()), ("c.pptx", office()))))

    def test_office_with_outside_link_passes(self):
        self.assertIsNone(check(mail(("a.docx", office(("word/_rels/document.xml.rels", EXT % b"hyperlink"))))))

    def test_zip_of_allowed_kinds_passes(self):
        self.assertIsNone(check(mail(("a.zip", zipped(("a.pdf", PDF), ("dir/", b""), ("b.docx", office()))))))

    def test_html_body_is_not_an_attachment(self):
        m = mail()
        m.add_alternative("<html><body><script>x()</script></body></html>", subtype="html")
        self.assertIsNone(check(m))

    def test_inline_picture_without_name_passes(self):
        m = mail()
        m.add_attachment(PNG, maintype="image", subtype="png", disposition="inline")
        del m.get_payload()[-1]["Content-Disposition"]
        self.assertIsNone(check(m))


class OrdinaryParts(unittest.TestCase):
    def test_pictures_invitations_cards_and_signatures_pass(self):
        for ct, name, data in (("image/gif", "logo.gif", b"GIF89a..."), ("application/ics", "invite.ics", b"BEGIN:VCALENDAR"),
                               ("text/calendar", "invite.ics", b"BEGIN:VCALENDAR"), ("text/vcard", "a.vcf", b"BEGIN:VCARD"),
                               ("application/pkcs7-signature", "smime.p7s", b"0\x82\x00\x01"),
                               ("application/pgp-signature", None, b"-----BEGIN PGP SIGNATURE-----"),
                               ("text/x-amp-html", None, b"<html amp4email></html>")):
            head = f"Content-Type: {ct}" + (f'; name="{name}"' if name else "") + "\r\nContent-Transfer-Encoding: base64\r\n"
            part = head.encode() + b"\r\n" + base64.encodebytes(data)
            self.assertIsNone(M.refused_attachment(raw_mail(part)), ct)

    def test_shapes_that_stay_refused(self):
        for ct, name, data in (("image/gif", "a.gif", b"MZ"),  # the first bytes must agree
                               ("application/octet-stream", "smime.p7s", b"0"),  # the type must say signature
                               ("application/pkcs7-signature", "a.exe", b"MZ"),  # so must the name
                               ("text/calendar", "invite.ics", b"\x00\x01")):
            part = f'Content-Type: {ct}; name="{name}"\r\nContent-Transfer-Encoding: base64\r\n\r\n'.encode() + base64.encodebytes(data)
            self.assertIsNotNone(M.refused_attachment(raw_mail(part)), (ct, name))

    def test_names_with_odd_characters_refused(self):
        for name in ("=?UTF-8?Q?a.bat=00.txt?=", "a.bat:.txt", "=?UTF-8?Q?a.bat=0A.txt?=", "a/b.txt", "a\\b.txt",
                     "=?UTF-8?B?" + base64.b64encode("a\u202etxt.exe.txt".encode()).decode() + "?="):
            part = f'Content-Type: text/plain; name="{name}"\r\n\r\nhello'.encode()
            self.assertEqual(M.refused_attachment(raw_mail(part)), "ファイル名に使えない文字がある", name)

    def test_very_long_names_are_quick(self):
        many = " ".join(["=?UTF-8?B?44GC?="] * 20000) + ".pdf"
        start = time.monotonic()
        part = f'Content-Type: application/pdf; name="{many}"\r\n\r\n%PDF-1.7'.encode()
        self.assertEqual(M.refused_attachment(raw_mail(part)), M.NOT_ALLOWED)
        self.assertLess(time.monotonic() - start, 0.5)
        start = time.monotonic()
        many = " ".join(["=?UTF-8?B?44GC?="] * 40000)
        self.assertEqual(M.suspicious(f"From: {many} <a@example.com>\r\n\r\nx".encode()), "from")
        self.assertLess(time.monotonic() - start, 0.5)
        name = "=?UTF-8?B?" + base64.b64encode(("請求書" * 40 + ".pdf").encode()).decode() + "?="
        part = f'Content-Type: application/pdf; name="{name}"\r\n\r\n%PDF-1.7'.encode()
        self.assertIsNone(M.refused_attachment(raw_mail(part)))  # a long Japanese name still passes

    def test_unknown_character_set_names_are_not_kept(self):
        import encodings
        before = len(encodings._cache)
        for i in range(500):
            M.known_charset(f"x-unknown-{i}")
        self.assertLess(len(encodings._cache) - before, 5)
        self.assertEqual(M.known_charset(" Shift_JIS "), "shift_jis")
        self.assertEqual(M.known_charset("x-sjis"), "shift_jis")
        self.assertIsNone(M.known_charset("punycode"))

    def test_refused_kinds_are_logged_without_names(self):
        m = mail(("秘密の名前.exe", b"MZ"), ("b.XLS", b"x"), ("a.pdf", b"%PDF-1.7"))
        self.assertEqual(M.refused_kinds(m.as_bytes()), "application/octet-stream .exe、application/octet-stream .xls")
        part = b'Content-Type: application/x-evil\r\nContent-Disposition: attachment; filename="a.\xe3\x81\x82"\r\n\r\nx'
        self.assertEqual(M.refused_kinds(raw_mail(part)), "application/x-evil -")

    def test_names_in_unread_character_sets(self):
        start = time.monotonic()
        for ct in ('text/plain; name="=?punycode?q?x-' + "9" * 80000 + '?="',
                   "text/plain; name*=punycode''x-" + "9" * 80000,
                   'text/plain; name="=?utf-7?q?a.txt?="'):
            self.assertEqual(M.refused_attachment(raw_mail(f"Content-Type: {ct}\r\n\r\nhello".encode())), M.NOT_ALLOWED)
        self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(M.decoded("=?shift_jis?B?grmCtYKr?="), "せしき")
        self.assertEqual(M.decoded("=?x-sjis?B?grmCtYKr?="), "せしき")
        self.assertEqual(M.decoded("=?x-euc-jp?B?pLukt6St?="), "せしき")


class Refused(unittest.TestCase):
    def test_other_kinds_refused(self):
        for n in ("a.exe", "a.html", "a.svg", "a.doc", "a.xlsm", "a.rar", "a.tar", "a.p7s", "a.asc", "a", "a.pdf.exe"):
            self.assertEqual(check(mail((n, b"x"))), M.NOT_ALLOWED, n)

    def test_trailing_dot_and_space(self):
        self.assertEqual(check(mail(("a.html. ", b"x"))), M.NOT_ALLOWED)

    def test_name_and_first_bytes_must_agree(self):
        self.assertEqual(check(mail(("a.pdf", b"MZ\x90\x00"))), "拡張子と中身が合わない")
        self.assertEqual(check(mail(("a.docx", b"x" + office()))), "拡張子と中身が合わない")

    def test_text_must_be_text(self):
        self.assertEqual(check(mail(("a.txt", b"MZ\x00\x00"))), "中身がテキストでない")

    def test_attached_page_without_name_refused(self):
        m = mail()
        m.add_attachment("<p>x</p>", subtype="html")
        self.assertEqual(check(m), M.NOT_ALLOWED)

    def test_unnamed_program_refused(self):
        m = mail()
        m.add_attachment(b"MZ", maintype="application", subtype="octet-stream", disposition="inline")
        self.assertEqual(check(m), M.NOT_ALLOWED)


class Office(unittest.TestCase):
    def test_macro_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/vbaProject.bin", b"x"))))), "マクロ入りの Office")

    def test_activex_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/activeX/activeX1.bin", b"x"))))), "マクロ入りの Office")

    def test_outside_parts_refused(self):
        for kind in (b"attachedTemplate", b"frame", b"subDocument"):
            rels = EXT % kind
            for r in (rels, rels.replace(b'"', b"'"), rels.replace(b"<Relationship ", b"<Relationship\n")):
                self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", r))))),
                                 "外部のファイルを読み込む Office", r)

    def test_embedded_object_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/embeddings/oleObject1.bin", b"x"))))), M.NOT_ALLOWED)

    def test_only_hyperlinks_may_point_outside(self):
        for kind in (b"image", b"externalLinkPath", b"anythingNew"):
            self.assertEqual(check(mail(("a.docx", office(("word/_rels/document.xml.rels", EXT % kind))))),
                             "外部のファイルを読み込む Office", kind)
        self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels",
                                                         EXT.replace(b'"External"', b'"&#69;xternal"') % b"attachedTemplate"))))),
                         "外部のファイルを読み込む Office")  # a character reference reads as Word reads it

    def test_outside_only_on_another_machine_is_refused(self):
        def rels(target, kind=b"attachedTemplate"):
            return check(mail(("a.docx", office(("word/_rels/settings.xml.rels",
                                                 (EXT % kind).replace(b"http://example.com/t", target))))))
        for t in (b"https://example.com/t.dotm", b"\\\\host\\share\\t.dotm", b"//host/t", b"file://host/t.dotm",
                  b"file:////host/share/t.dotm", b"smb://host/t"):
            self.assertEqual(rels(t), "外部のファイルを読み込む Office", t)
        for t in (b"file:///C:\\Users\\a\\Normal.dotm", b"C:\\Users\\a\\Normal.dotm", b"other.xlsx", b"../b/other.xlsx"):
            self.assertIsNone(rels(t), t)
        self.assertIsNone(rels(b"other.xlsx", b"externalLinkPath"))
        self.assertEqual(rels(b"&#104;ttps://example.com/t.dotm"), "外部のファイルを読み込む Office")  # read as Word reads it

    def test_objects_that_run_are_refused_wherever_kept(self):
        inside = (b'<Relationships><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                  b'relationships/oleObject" Target="media/image2.bin"/></Relationships>')
        for r in (inside, EXT % b"oleObject"):
            self.assertEqual(check(mail(("a.docx", office(("word/_rels/document.xml.rels", r))))),
                             "OLE オブジェクトを埋め込んだ Office")

    def test_rels_must_be_plain_utf8(self):
        rels = (EXT % b"attachedTemplate").decode()
        for data in (rels.encode("utf-16"), rels.encode("utf-16-le"), b"<Relationships>\xff</Relationships>"):
            self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", data))))),
                             "外部のファイルを読み込む Office")

    def test_embedded_workbook_passes(self):
        self.assertIsNone(check(mail(("a.pptx", office(("ppt/embeddings/Book1.xlsx", office()))))))

    def test_many_relationship_tags_are_quick(self):
        rels = b"<Relationships>" + b'<Relationship Id="r" Type="x" Target="a"/>' * 24000 + b"</Relationships>"
        start = time.monotonic()
        self.assertIsNone(check(mail(("a.docx", office(("word/_rels/a.rels", rels))))))  # 1 MB
        self.assertEqual(check(mail(("a.docx", office(("word/_rels/a.rels", rels + b" " * (1 << 20)))))), M.OUTSIDE)
        self.assertLess(time.monotonic() - start, 5)

    def test_rels_read_as_xml(self):
        t = b"http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate"
        ns = b"http://schemas.openxmlformats.org/package/2006/relationships"
        for r in (b'<Relationships><Relationship Id="r1" Type="' + t + b'" Target="https://example.com/t.dotm?a>b" TargetMode="External"/></Relationships>',
                  b'<r:Relationships xmlns:r="' + ns + b'"><r:Relationship Id="r1" Type="' + t + b'" Target="https://example.com/t" TargetMode="External"/></r:Relationships>',
                  b'<!DOCTYPE Relationships [<!ENTITY t "https://example.com/t">]><Relationships><Relationship Id="r1" Type="' + t + b'" Target="&t;" TargetMode="External"/></Relationships>',
                  b'<Relationships><Relationship Id="r1" Type="' + t + b'" Target="file:///%5C%5Chost%5Cs%5Ct.dotm" TargetMode="External"/></Relationships>',
                  b'<Relationships><Relationship Id="r1 type=\'x/hyperlink\' targetmode=\'Internal\'" Type="' + t + b'" Target="https://example.com/t" TargetMode="External"/></Relationships>',
                  b'<Relationships><Relationship Id="r1" Type="' + t + b'" Target="https://example.com/t" TargetMode="External"/>',
                  b'<Relationships xmlns:a="x"><Relationship Id="r1" TargetMode="External" Type="' + t + b'" Target="https://example.com/t" a:TargetMode="Internal"/></Relationships>',
                  b'<!DOCTYPE Relationships><Relationships/>'):
            self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", r))))), M.OUTSIDE, r)
        r = (b'<Relationships><Relationship Id="r1 type=\'x/oleObject\'" Type="http://schemas.openxmlformats.org/'
             b'officeDocument/2006/relationships/oleObject" Target="embeddings/a.bin"/></Relationships>')
        self.assertEqual(check(mail(("a.docx", office(("word/_rels/document.xml.rels", r))))), "OLE オブジェクトを埋め込んだ Office")


class Zips(unittest.TestCase):
    def test_other_kind_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("dir/setup.exe", b"MZ"))))), M.NOT_ALLOWED)

    def test_wrong_first_bytes_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.pdf", b"MZ"))))), "拡張子と中身が合わない")

    def test_password_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.pdf", PDF), encrypted=True)))), "パスワード付きの zip")

    def test_broken_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", b"PK\x03\x04broken"))), "展開できない zip")

    def test_broken_packed_data_refused(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("a.txt", b"hello " * 100)
        data = bytearray(b.getvalue())
        data[35] = 0xFF  # the first byte of a.txt's packed data: a block type that does not exist
        self.assertEqual(check(mail(("a.zip", bytes(data)))), "展開できない zip")

    def test_data_before_or_after_refused(self):
        z = zipped(("a.pdf", PDF))
        self.assertEqual(check(mail(("a.zip", zipped(("a.txt", b"x")) + z))), "展開できない zip")
        self.assertEqual(check(mail(("a.zip", z + b"x"))), "展開できない zip")

    def test_too_deep_refused(self):
        z = zipped(("a.txt", b"x"))
        for _ in range(3):
            z = zipped(("n.zip", z))
        self.assertEqual(check(mail(("a.zip", z))), "zip の入れ子が深すぎる")

    def test_too_many_files_refused(self):
        many = zipped(*((f"{i}.txt", b"") for i in range(1001)))
        self.assertEqual(check(mail(("a.zip", many))), "ファイル数が多すぎる zip")


class TwoReadings(unittest.TestCase):
    """A mail that can be read in two ways is refused."""

    def test_two_encodings(self):
        part = (b'Content-Type: application/pdf; name="a.pdf"\r\nContent-Disposition: attachment; filename="a.pdf"\r\n'
                b"Content-Transfer-Encoding: 7bit\r\nContent-Transfer-Encoding: base64\r\n\r\nJVBERi0=")
        self.assertEqual(M.refused_attachment(raw_mail(part)), "解釈が 2 通りできる")

    def test_names_differ(self):
        part = (b'Content-Type: text/plain; name="a.js"\r\nContent-Disposition: attachment; filename="a.txt"\r\n\r\nx')
        self.assertEqual(M.refused_attachment(raw_mail(part)), "解釈が 2 通りできる")

    def test_encoded_attached_mail(self):
        part = b"Content-Type: message/rfc822\r\nContent-Transfer-Encoding: base64\r\n\r\nRnJvbTogYUBiCgp4"
        self.assertEqual(M.refused_attachment(raw_mail(part)), "解釈が 2 通りできる")

    def test_attached_mail_is_looked_into(self):
        outer = mail()
        outer.add_attachment(mail(("run.exe", b"MZ")))
        self.assertEqual(check(outer), M.NOT_ALLOWED)

    def test_same_parameter_twice(self):
        for cd in (b"attachment; filename=\"a.txt\"; filename*=utf-8''a.bat",
                   b'attachment; filename="a.txt"; filename="a.bat"'):
            part = b"Content-Type: application/octet-stream\r\nContent-Disposition: " + cd + b"\r\n\r\nx"
            self.assertEqual(M.refused_attachment(raw_mail(part)), "解釈が 2 通りできる", cd)
        part = b"Content-Type: text/plain\r\nContent-Disposition: attachment; filename*0=\"a\"; filename*1=\".txt\"\r\n\r\nx"
        self.assertIsNone(M.refused_attachment(raw_mail(part)))  # one name written in two pieces

    def test_two_boundaries(self):
        raw = (b'From: a@example.com\r\nContent-Type: multipart/mixed; boundary="AA"; boundary="BB"\r\n\r\n'
               b"--AA\r\nContent-Type: text/plain\r\n\r\nhello\r\n--AA--\r\n")
        self.assertEqual(M.refused_attachment(raw), "解釈が 2 通りできる")

    def test_headers_read_in_another_way(self):
        tail = b'Content-Type: multipart/mixed; boundary="B"\r\n\r\n--B\r\nContent-Type: text/plain\r\n\r\nx\r\n--B--\r\n'
        for head in (b"From: a@example.com\r\nContent-Type : text/plain\r\n",   # a space before the colon
                     b"From: a@example.com\r\nX-A: b\r\r\n",                    # a CR alone
                     b"From: a@example.com\r\nX-A: b\n\x0c"):                     # a form feed
            self.assertEqual(M.refused_attachment(head + tail), "解釈が 2 通りできる", head)
        for c in (b"\x0b", b"\x0c", b"\x1c"):  # in the text they change nothing: a printed page break and the like
            raw = b"From: a@example.com\r\nContent-Type: text/plain\r\n\r\nhello" + c + b"page 2\r\n"
            self.assertIsNone(M.refused_attachment(raw), c)

    def test_file_written_into_the_text(self):
        raw = b"From: a@example.com\r\nContent-Type: text/plain\r\n\r\nhello\r\nbegin 644 a.exe\r\nM...\r\nend\r\n"
        self.assertEqual(M.refused_attachment(raw), "解釈が 2 通りできる")
        raw = b"From: a@example.com\r\nContent-Type: text/plain\r\n\r\nWe begin 644 rows\r\n"
        self.assertIsNone(M.refused_attachment(raw))

    def test_japanese_file_names_pass(self):
        enc = "=?UTF-8?B?6KuL5rGC5pu4LnBkZg==?="  # 請求書.pdf
        pct = "%E8%AB%8B%E6%B1%82%E6%9B%B8.pdf"
        for ct, cd in ((f'application/pdf; name="{enc}"', f"attachment; filename*=UTF-8''{pct}"),
                       (f'application/pdf; name="{enc}"', f'attachment; filename="{enc}"'),
                       ("application/pdf", f"attachment; filename*=UTF-8''{pct}"),
                       ("application/pdf", f'attachment; filename="a.pdf"; filename*=UTF-8\'\'a.pdf')):
            part = f"Content-Type: {ct}\r\nContent-Disposition: {cd}\r\nContent-Transfer-Encoding: base64\r\n\r\nJVBERi0=".encode()
            self.assertIsNone(M.refused_attachment(raw_mail(part)), (ct, cd))
        part = (f'Content-Type: application/octet-stream; name="=?UTF-8?B?YS5leGU=?="\r\n'  # a.exe
                f'Content-Disposition: attachment; filename="=?UTF-8?B?YS5leGU=?="\r\n\r\nMZ').encode()
        self.assertEqual(M.refused_attachment(raw_mail(part)), M.NOT_ALLOWED)


def html_mail(body, sender="a@example.com"):
    m = EmailMessage()
    m["From"] = sender
    m["To"] = "b@example.org"
    m["Subject"] = "test"
    m.set_content("本文です。")
    m.add_alternative(body, subtype="html")
    return m


def odd(m):
    return M.suspicious(m.as_bytes())


class Suspicious(unittest.TestCase):
    """Mail that passes but looks like a trick goes to the folder 疑わしい."""

    def test_plain_mail_is_not(self):
        self.assertIsNone(odd(mail(("a.pdf", PDF))))

    def test_link_text_matches_where_it_goes(self):
        for a in ('<a href="https://www.bank.example.jp/login">https://bank.example.jp/login</a>',
                  '<a href="https://bank.example.jp/">bank.example.jp</a>',
                  '<a href="https://evil.example.com/">こちら</a>',
                  '<a href="mailto:x@example.jp">x@example.jp</a>'):
            self.assertIsNone(odd(html_mail(f"<p>{a}</p>")), a)

    def test_link_text_shows_another_address(self):
        for a in ('<a href="https://evil.example.com/">https://bank.example.jp/login</a>',
                  '<a href="https://evil.example.com/"><b>www.bank.example.jp</b></a>',
                  '<a href="javascript:go()">https://bank.example.jp</a>',
                  '<a href="https://evil.example.com/">bank.example.jp',  # never closed
                  '<a href="https://evil.example.com/">&#x62;ank.example.jp</a>'):
            self.assertEqual(odd(html_mail(f"<p>{a}</p>")), "link", a)
        for a in ('<a href="https://evil.example/">https://bank.example/ を開く</a>',
                  '<a href="https://evil.example/">▶ bank.example</a>',
                  '<a href="https://evil.example\\@bank.example/">bank.example</a>',
                  '<a href="https://evil.example/">ｂａｎｋ．ｅｘａｍｐｌｅ．ｊｐ</a>'):
            self.assertEqual(odd(html_mail(f"<p>{a}</p>")), "link", a)

    def test_file_names_are_not_addresses(self):
        for a in ('<a href="https://files.example.jp/x">請求書.pdf</a>', '<a href="https://files.example.jp/x">a.xlsx</a>'):
            self.assertIsNone(odd(html_mail(f"<p>{a}</p>")), a)

    def test_unknown_character_set(self):
        for cs in (b"x-sjis", b"unknown-8bit", b"iso-8859-8-i"):
            raw = (b"From: a@example.com\r\nContent-Type: text/html; charset=" + cs + b"\r\n\r\n"
                   b'<a href="https://evil.example/">bank.example.jp</a>')
            self.assertEqual(M.suspicious(raw), "link", cs)

    def test_unreadable_mail_goes_to_suspicious(self):
        real, M.why_suspicious = M.why_suspicious, lambda raw: 1 / 0
        try:
            self.assertEqual(odd(mail()), "odd")
        finally:
            M.why_suspicious = real

    def test_display_name_holds_another_address(self):
        def sent_by(value):
            return M.suspicious(b"From: " + value.encode() + b"\r\nTo: b@example.org\r\nSubject: t\r\n\r\nx\r\n")
        for v in ('"support@bank.example.jp" <evil@example.com>',
                  "=?utf-8?b?c3VwcG9ydEBiYW5rLmV4YW1wbGUuanA=?= <evil@example.com>",
                  "support@bank.example.jp <evil@example.com>",  # unquoted: cannot be read plainly
                  "a@example.jp, b@example.com", ""):
            self.assertEqual(sent_by(v), "from", v)
        self.assertEqual(sent_by('"support＠bank.example.jp" <evil@example.com>'), "from")  # full-width ＠, raw UTF-8
        for v in ('"Bank support@bank.example.jp" <support@bank.example.jp>', "=?utf-8?b?6YqA6KGM?= <s@bank.example.jp>",
                  "s@bank.example.jp", "<s@bank.example.jp>"):
            self.assertIsNone(sent_by(v), v)

    def test_two_senders(self):
        raw = b"From: a@example.com\r\nFrom: c@example.com\r\nSubject: t\r\n\r\nx\r\n"
        self.assertEqual(M.suspicious(raw), "from")
        self.assertEqual(M.suspicious(b"Subject: t\r\n\r\nx\r\n"), "from")

    def test_pdf_that_runs_something(self):
        for body in (b"<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>",
                     b"<< /S /Launch /F (cmd.exe) >>",
                     b"<< /S /J#61vaScript /J#53 (x) >>",
                     b"<< /Length 30 /Filter /FlateDecode >>\nstream\n" + zlib.compress(b"<< /S /JavaScript >>")
                     + b"\nendstream"):
            self.assertEqual(odd(mail(("a.pdf", b"%PDF-1.7\n" + body))), "pdf", body[:30])
        self.assertEqual(odd(mail(("a.pdf", b"%PDF-1.7\nstream\r" + zlib.compress(b"/JS (x)") + b"endstream"))), "pdf")
        self.assertEqual(odd(mail(("a.zip", zipped(("in.pdf", b"%PDF-1.7\n<< /S /Launch >>"))))), "pdf")

    def test_pdf_that_cannot_be_seen_into(self):
        for body in (b"<< /Filter /ASCIIHexDecode >>\nstream\n2F4A53\nendstream", b"<< /Encrypt 5 0 R >>",
                     b"<< /XFA 7 0 R >>", b"<< /Filter [/FlateDecode /FlateDecode] >>\nstream\nx\nendstream",
                     b"<< /Filter /FlateDecode >>\nstream\n" + zlib.compress(b"<< /Filter /LZWDecode >>") + b"\nendstream"):
            self.assertEqual(odd(mail(("a.pdf", b"%PDF-1.7\n" + body))), "unseen", body[:30])

    def test_pdf_and_zip_looked_into_only_as_files(self):
        z = zipped(("in.pdf", b"%PDF-1.7\n<< /S /Launch >>" + b"\x00" * 1000))
        for data in (z, b"%PDF-1.7\n<< /S /Launch >>"):
            raw = (b"From: a@example.com\r\nContent-Type: text/plain\r\nContent-Transfer-Encoding: base64\r\n\r\n"
                   + base64.encodebytes(data))
            self.assertIsNone(M.suspicious(raw))  # the mail's own text, not a file

    def test_only_the_start_of_a_link_text_is_kept(self):
        links = M.Links()
        links.feed('<a href="https://x.example/">')
        for _ in range(100):
            links.feed("a" * 1000 + "<b>b</b>")  # the text comes in many pieces
        self.assertLessEqual(sum(map(len, links.text)), M.SHOWN_MAX)

    def test_unread_character_sets_are_quick(self):
        start = time.monotonic()
        for ct in ("text/html; charset=punycode", "text/html; charset*=punycode''x-" + "9" * 80000):
            raw = (f"From: a@example.com\r\nContent-Type: {ct}\r\n\r\n".encode() + b"x-" + b"9" * 80000)
            self.assertIsNone(M.suspicious(raw), ct[:30])
        raw = b"From: =?punycode?q?x-" + b"9" * 80000 + b"?= <a@example.com>\r\n\r\nx"
        self.assertEqual(M.suspicious(raw), "from")
        self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(M.charset(email.message_from_bytes(b"Content-Type: text/html; charset=x-unknown\r\n\r\n")), "utf-8")
        self.assertEqual(M.charset(email.message_from_bytes(b"Content-Type: text/html; charset=Shift_JIS\r\n\r\n")), "shift_jis")
        # a name written in another character set (RFC 2231) is not read at all
        self.assertEqual(M.charset(email.message_from_bytes(b"Content-Type: text/html; charset*=utf-7''+AHM-hift_jis\r\n\r\n")), "utf-8")

    def test_escaped_streams_are_quick(self):
        pdf = b"%PDF-1.7\nstream\n" + zlib.compress(b"#41" * (20 * 1024 * 1024)) + b"endstream\n"
        start = time.monotonic()
        self.assertIsNone(M.pdf_mark(pdf))
        self.assertLess(time.monotonic() - start, 2)
        self.assertEqual(M.pdf_mark(b"%PDF-1.7\n/J#61va#53cript"), "pdf")
        self.assertEqual(M.pdf_mark(b"%PDF-1.7\n/#46ilter [/Fl#61teDecode /A#48x]"), "unseen")
        self.assertEqual(M.pdf_mark(b"%PDF-1.7\n/Filter [/#46lateDecode /#46lateDecode]"), "unseen")
        self.assertIsNone(M.pdf_mark(b"%PDF-1.7\n/JS#20 /Fi#6Cter[/FlateDecode]"))

    def test_one_budget_for_the_mail(self):
        big = zlib.compress(b"\x00" * (40 * 1024 * 1024))
        pdf = b"%PDF-1.7\nstream\n" + big + b"endstream\n"
        self.assertIsNone(M.pdf_mark(pdf))  # 40 MiB alone is within the budget
        m = mail(("a.pdf", pdf), ("b.pdf", pdf))
        self.assertEqual(odd(m), "unseen")  # two of them are not

    def test_amp_part_links_are_looked_at(self):
        raw = (b'From: a@example.com\r\nContent-Type: text/x-amp-html\r\n\r\n'
               b'<a href="https://evil.example/">https://bank.example/</a>')
        self.assertEqual(M.suspicious(raw), "link")

    def test_long_shapes_are_quick(self):
        start = time.monotonic()
        self.assertEqual(M.pdf_mark(b"%PDF-1.7\n/Filter[/" + b"a" * 100000 + b" " * 100000), "unseen")
        self.assertIsNone(M.pdf_mark(b"%PDF-1.7\n" + b"/Filter [/FlateDecode] " * 20000))
        self.assertIsNone(odd(html_mail('<a href="https://x.example/">' + "\ufdfa" * 300000 + "</a>")))
        self.assertEqual(M.suspicious(b'From: "' + b"a" * 200000 + b'" <a@example.com>\r\n\r\nx'), "from")
        self.assertLess(time.monotonic() - start, 2)

    def test_streams_without_end_are_quick(self):
        start = time.monotonic()
        self.assertIsNone(M.pdf_mark(b"%PDF-1.7\n" + b"stream\n" * 200000))
        self.assertIsNone(M.pdf_mark(b"%PDF-1.7\n" + b"stream\n" * 50000 + b"endstream"))  # one end for all
        self.assertLess(time.monotonic() - start, 1)

    def test_ordinary_pdf(self):
        body = (b"<< /OpenAction [3 0 R /XYZ 0 792 0] /JSans 1 >>\n<< /Filter /FlateDecode >>\nstream\n"
                + zlib.compress(b"BT /F1 12 Tf (JavaScript) Tj ET") + b"\nendstream")
        self.assertIsNone(odd(mail(("a.pdf", b"%PDF-1.7\n" + body))))


class Server(unittest.TestCase):
    """A refused mail gets 422 rejected before Dovecot; a good one goes on (Dovecot is down here: 503)."""

    @classmethod
    def setUpClass(cls):
        cls.srv = M.ThreadingHTTPServer(("127.0.0.1", 0), M.Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def post(self, m):
        c = http.client.HTTPConnection(*self.srv.server_address)
        c.request("POST", "/inbound", body=m.as_bytes(), headers={
            "Authorization": "Bearer " + TOKEN, "X-Mail-From": "a@example.com", "X-Rcpt-To": "b@example.org"})
        r = c.getresponse()
        return r.status, r.getheader("X-Mail-Inbound")

    def test_refused(self):
        self.assertEqual(self.post(mail(("a.exe", b"MZ"))), (422, "rejected"))

    def test_good_mail_goes_on(self):
        self.assertEqual(self.post(mail(("a.pdf", PDF))), (503, None))

    def test_suspicious_mail_is_marked(self):
        handed = []

        class LMTP:  # stands in for Dovecot and keeps what was handed over
            def __init__(self, *a, **k): pass
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def sendmail(self, f, t, raw, mail_options=()): handed.append(raw)

        real, M.smtplib.LMTP = M.smtplib.LMTP, LMTP
        try:
            self.assertEqual(self.post(html_mail('<a href="https://evil.example.com/">bank.example.jp</a>')),
                             (204, "delivered"))
            self.assertEqual(self.post(mail(("a.pdf", PDF))), (204, "delivered"))
        finally:
            M.smtplib.LMTP = real
        self.assertTrue(handed[0].startswith(b"X-Aiseed-Suspicious: link\r\n"))
        self.assertNotIn(b"X-Aiseed-Suspicious", handed[1])


if __name__ == "__main__":
    unittest.main()
