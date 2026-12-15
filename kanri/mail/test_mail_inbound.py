# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for mail-inbound's attachment check.

    python3 kanri/mail/test_mail_inbound.py
"""
import http.client
import importlib.machinery
import importlib.util
import io
import os
import gzip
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
    return zipped(("[Content_Types].xml", b"<Types/>"), *entries)


OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
EXT_TEMPLATE = (b'<Relationships><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                b'relationships/attachedTemplate" Target="http://example.com/t.dotm" TargetMode="External"/></Relationships>')
EXT_LINK = (b'<Relationships><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            b'relationships/hyperlink" Target="https://example.com/" TargetMode="External"/></Relationships>')


def check(m):
    return M.refused_attachment(m.as_bytes())


class Names(unittest.TestCase):
    def test_plain_mail_passes(self):
        self.assertIsNone(check(mail()))

    def test_documents_pass(self):
        self.assertIsNone(check(mail(("見積.pdf", b"%PDF"), ("表.xlsx", b"x"), ("文.docx", b"x"), ("写真.jpg", b"x"))))

    def test_program_refused(self):
        self.assertEqual(check(mail(("invoice.exe", b"MZ"))), ".exe")

    def test_upper_case_and_trailing_dot(self):
        self.assertEqual(check(mail(("INVOICE.PDF.EXE.", b"MZ"))), ".exe")

    def test_japanese_name(self):
        self.assertEqual(check(mail(("請求書.js", b"x"))), ".js")

    def test_macro_office_refused(self):
        self.assertEqual(check(mail(("集計.xlsm", b"x"))), ".xlsm")

    def test_rar_and_7z_refused(self):
        self.assertEqual(check(mail(("a.rar", b"Rar!"))), ".rar")
        self.assertEqual(check(mail(("a.7z", b"7z"))), ".7z")
        self.assertEqual(check(mail(("a.zip", zipped(("b.RAR", b"x"))))), "zip の中の .rar")

    def test_disk_image_refused(self):
        self.assertEqual(check(mail(("doc.iso", b"x"))), ".iso")

    def test_attached_mail_is_looked_into(self):
        inner = mail(("run.bat", b"x"))
        outer = mail()
        outer.add_attachment(inner)
        self.assertEqual(check(outer), ".bat")


class Inside(unittest.TestCase):
    def test_renamed_program_refused(self):
        self.assertEqual(check(mail(("invoice.pdf", b"MZ\x90\x00"))), "Windows のプログラム")

    def test_new_names_refused(self):
        for n in ("a.xll", "a.one", "a.vhdx", "a.chm"):
            self.assertIsNotNone(check(mail((n, b"x"))), n)

    def test_old_office_with_macro_refused(self):
        self.assertEqual(check(mail(("a.xls", OLE + b"x" * 100 + "_VBA_PROJECT_CUR".encode("utf-16-le")))), "マクロ入りの Office")

    def test_old_office_without_macro_passes(self):
        self.assertIsNone(check(mail(("a.doc", OLE + "WordDocument".encode("utf-16-le")))))

    def test_locked_office_refused(self):
        self.assertEqual(check(mail(("a.docx", OLE + "EncryptedPackage".encode("utf-16-le")))), "パスワード付きの Office")

    def test_new_office_passes(self):
        self.assertIsNone(check(mail(("a.docx", office(("word/document.xml", b"<w/>"), ("word/_rels/document.xml.rels", EXT_LINK))))))

    def test_new_office_with_macro_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/vbaProject.bin", b"x"))))), "マクロ入りの Office")

    def test_outside_template_refused(self):
        self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", EXT_TEMPLATE))))), "外から読み込む Office")


    def test_outside_template_in_single_quotes_refused(self):
        rels = EXT_TEMPLATE.replace(b'"', b"'")
        self.assertEqual(check(mail(("a.docx", office(("word/_rels/settings.xml.rels", rels))))), "外から読み込む Office")

    def test_many_relationship_tags_are_quick(self):
        rels = b"<Relationship " * 20000  # 260 KB; took minutes with the old pattern
        start = time.monotonic()
        self.assertIsNone(check(mail(("a.docx", office(("word/_rels/a.rels", rels))))))
        self.assertLess(time.monotonic() - start, 2)

    def test_too_many_files_in_zip_refused(self):
        many = zipped(*((f"{i}.txt", b"") for i in range(1001)))
        self.assertEqual(check(mail(("a.zip", many))), "中のファイルが多すぎる zip")


class Pages(unittest.TestCase):
    def test_plain_page_and_picture_pass(self):
        self.assertIsNone(check(mail(("a.html", b"<html><body><p>Hello</p><a href='https://example.com/'>x</a></body></html>"))))
        self.assertIsNone(check(mail(("a.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><circle r='5'/></svg>"))))

    def test_script_refused(self):
        self.assertIsNotNone(check(mail(("a.html", b"<html><SCRIPT>x()</SCRIPT></html>"))))

    def test_svg_onload_refused(self):
        self.assertIsNotNone(check(mail(("a.svg", b"<svg/onload=alert(1)>"))))

    def test_hidden_javascript_link_refused(self):
        self.assertIsNotNone(check(mail(("a.svg", b"<svg><a href='&#106;ava\tscript:x()'>a</a></svg>"))))

    def test_form_refused(self):
        self.assertIsNotNone(check(mail(("login.htm", b"<form action='https://evil.example/'><input type=password></form>"))))

    def test_redirect_refused(self):
        self.assertIsNotNone(check(mail(("a.html", b"<meta http-equiv='refresh' content='0;url=https://evil.example/'>"))))

    def test_svgz_looked_into(self):
        self.assertIsNotNone(check(mail(("a.svgz", gzip.compress(b"<svg><script>x()</script></svg>")))))

    def test_utf16_page_looked_into(self):
        self.assertIsNotNone(check(mail(("a.html", "<script>x()</script>".encode("utf-16")))))

    def test_page_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.html", b"<script>x()</script>"))))),
                         "zip の中の 動く部分か入力の欄がある Web のページか svg")

    def test_html_body_is_not_an_attachment(self):
        m = mail()
        m.add_alternative("<html><body><form></form></body></html>", subtype="html")
        self.assertIsNone(check(m))

    def test_page_without_name_but_attached(self):
        m = mail()
        m.add_attachment("<script>x()</script>", subtype="html")
        self.assertIsNotNone(check(m))


class Zips(unittest.TestCase):
    def test_zip_of_documents_passes(self):
        self.assertIsNone(check(mail(("a.zip", zipped(("a.pdf", b"x"), ("b.txt", b"y"))))))

    def test_program_in_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("dir/setup.exe", b"MZ"))))), "zip の中の .exe")

    def test_zip_in_zip_refused(self):
        inner = zipped(("x.lnk", b"x"))
        self.assertEqual(check(mail(("a.zip", zipped(("b.zip", inner))))), "zip の中の .lnk")

    def test_password_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", zipped(("a.pdf", b"x"), encrypted=True)))), "パスワード付きの zip")

    def test_broken_zip_refused(self):
        self.assertEqual(check(mail(("a.zip", b"PK\x03\x04broken"))), "読めない zip")

    def test_too_deep_refused(self):
        z = zipped(("a.txt", b"x"))
        for _ in range(3):
            z = zipped(("n.zip", z))
        self.assertEqual(check(mail(("a.zip", z))), "zip の中の zip が深すぎる")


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
        self.assertEqual(self.post(mail(("a.pdf", b"x"))), (503, None))


if __name__ == "__main__":
    unittest.main()
