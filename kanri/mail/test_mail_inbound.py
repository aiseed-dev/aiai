# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for mail-inbound's attachment check.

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
