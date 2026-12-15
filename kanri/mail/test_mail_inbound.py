# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for mail-inbound's attachment check: only the allowed kinds pass.

    python3 kanri/mail/test_mail_inbound.py
"""
import http.client
import importlib.machinery
import importlib.util
import io
import os
import socket
import tempfile
import threading
import time
import unittest
import zipfile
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


class Refused(unittest.TestCase):
    def test_other_kinds_refused(self):
        for n in ("a.exe", "a.html", "a.svg", "a.doc", "a.xlsm", "a.rar", "a.tar", "a.ics", "a", "a.pdf.exe"):
            self.assertEqual(check(mail((n, b"x"))), M.NOT_ALLOWED, n)

    def test_trailing_dot_and_space(self):
        self.assertEqual(check(mail(("a.html. ", b"x"))), M.NOT_ALLOWED)

    def test_name_and_first_bytes_must_agree(self):
        self.assertEqual(check(mail(("a.pdf", b"MZ\x90\x00"))), "名前と中身が合わない")
        self.assertEqual(check(mail(("a.docx", b"x" + office()))), "名前と中身が合わない")

    def test_text_must_be_text(self):
        self.assertEqual(check(mail(("a.txt", b"MZ\x00\x00"))), "中身が文字でない")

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
        for kind in (b"attachedTemplate", b"oleObject", b"frame", b"subDocument"):
            rels = EXT % kind
            for r in (rels, rels.replace(b'"', b"'"), rels.replace(b"<Relationship ", b"<Relationship\n")):
                self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", r))))),
                                 "外から読み込む Office", r)

    def test_embedded_object_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/embeddings/oleObject1.bin", b"x"))))), M.NOT_ALLOWED)

    def test_embedded_workbook_passes(self):
        self.assertIsNone(check(mail(("a.pptx", office(("ppt/embeddings/Book1.xlsx", office()))))))

    def test_many_relationship_tags_are_quick(self):
        rels = b"<Relationship " * 800000  # 11 MB
        start = time.monotonic()
        self.assertIsNone(check(mail(("a.docx", office(("word/_rels/a.rels", rels))))))
        self.assertLess(time.monotonic() - start, 5)


class Zips(unittest.TestCase):
    def test_other_kind_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("dir/setup.exe", b"MZ"))))), M.NOT_ALLOWED)

    def test_wrong_first_bytes_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.pdf", b"MZ"))))), "名前と中身が合わない")

    def test_password_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.pdf", PDF), encrypted=True)))), "パスワード付きの zip")

    def test_broken_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", b"PK\x03\x04broken"))), "読めない zip")

    def test_data_before_or_after_refused(self):
        z = zipped(("a.pdf", PDF))
        self.assertEqual(check(mail(("a.zip", zipped(("a.txt", b"x")) + z))), "読めない zip")
        self.assertEqual(check(mail(("a.zip", z + b"x"))), "読めない zip")

    def test_too_deep_refused(self):
        z = zipped(("a.txt", b"x"))
        for _ in range(3):
            z = zipped(("n.zip", z))
        self.assertEqual(check(mail(("a.zip", z))), "zip の中の zip が深すぎる")

    def test_too_many_files_refused(self):
        many = zipped(*((f"{i}.txt", b"") for i in range(1001)))
        self.assertEqual(check(mail(("a.zip", many))), "中のファイルが多すぎる zip")


class TwoReadings(unittest.TestCase):
    """A mail that can be read in two ways is refused."""

    def test_two_encodings(self):
        part = (b'Content-Type: application/pdf; name="a.pdf"\r\nContent-Disposition: attachment; filename="a.pdf"\r\n'
                b"Content-Transfer-Encoding: 7bit\r\nContent-Transfer-Encoding: base64\r\n\r\nJVBERi0=")
        self.assertEqual(M.refused_attachment(raw_mail(part)), "読み方が 2 通りある")

    def test_names_differ(self):
        part = (b'Content-Type: text/plain; name="a.js"\r\nContent-Disposition: attachment; filename="a.txt"\r\n\r\nx')
        self.assertEqual(M.refused_attachment(raw_mail(part)), "読み方が 2 通りある")

    def test_encoded_attached_mail(self):
        part = b"Content-Type: message/rfc822\r\nContent-Transfer-Encoding: base64\r\n\r\nRnJvbTogYUBiCgp4"
        self.assertEqual(M.refused_attachment(raw_mail(part)), "読み方が 2 通りある")

    def test_attached_mail_is_looked_into(self):
        outer = mail()
        outer.add_attachment(mail(("run.exe", b"MZ")))
        self.assertEqual(check(outer), M.NOT_ALLOWED)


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


if __name__ == "__main__":
    unittest.main()
