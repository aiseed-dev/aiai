# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests for mail-riyousha (add, re-key and stop mail accounts).

    python3 kanri/mail/test_mail_riyousha.py
"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    loader = importlib.machinery.SourceFileLoader("riyousha", os.path.join(HERE, "mail-riyousha"))
    spec = importlib.util.spec_from_loader("riyousha", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


R = load()
OLD = "yuki@aiseed.dev:{ARGON2ID}$old::::::"


class Test(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        R.USERS = os.path.join(d, "users")
        R.SENDER = os.path.join(d, "sender_login")
        R.LOCK = os.path.join(d, "lock")
        with open(R.USERS, "w") as f:
            f.write(OLD + "\n")
        os.chmod(R.USERS, 0o640)
        with open(R.SENDER, "w") as f:
            f.write("# comment\nyuki@aiseed.dev    yuki@aiseed.dev\n")
        self.calls = []
        self.given = []

        def run(args, given=None):
            self.calls.append([os.path.basename(args[0])] + args[1:])
            self.given.append(given)
            if args[1:2] == ["pw"]:
                return "{ARGON2ID}$new\n"
            return ""
        R.run = run

    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = R.main(["mail-riyousha", *args])
        return code, out.getvalue(), err.getvalue()

    def lines(self, path):
        with open(path) as f:
            return f.read().splitlines()

    def test_tasu_adds_both_lines_and_keeps_others(self):
        code, out, _ = self.main("tasu", "Taro@aiseed.dev")
        self.assertEqual(code, 0)
        self.assertEqual(self.lines(R.USERS), [OLD, "taro@aiseed.dev:{ARGON2ID}$new::::::"])
        self.assertEqual(self.lines(R.SENDER)[-1], "taro@aiseed.dev    taro@aiseed.dev")
        self.assertIn("yuki@aiseed.dev    yuki@aiseed.dev", self.lines(R.SENDER))
        self.assertIn(["postmap", R.SENDER], self.calls)
        self.assertEqual(oct(os.stat(R.USERS).st_mode & 0o777), "0o640")

    def test_password_is_printed_and_hashed_from_stdin_only(self):
        _, out, _ = self.main("tasu", "taro@aiseed.dev")
        password = out.split("パスワード: ")[1].split()[0]
        self.assertGreaterEqual(len(password), 20)
        self.assertEqual(self.given[0], f"{password}\n{password}\n")
        self.assertFalse(any(password in " ".join(c) for c in self.calls))
        self.assertNotIn(password, "\n".join(self.lines(R.USERS)))

    def test_tasu_does_not_double_a_left_sender_line(self):
        with open(R.SENDER, "a") as f:
            f.write("taro@aiseed.dev    taro@aiseed.dev\n")
        self.main("tasu", "taro@aiseed.dev")
        self.assertEqual(sum(l.startswith("taro@") for l in self.lines(R.SENDER)), 1)

    def test_tasu_refuses_an_existing_account(self):
        code, _, err = self.main("tasu", "yuki@aiseed.dev")
        self.assertEqual(code, 1)
        self.assertIn("もう在ります", err)
        self.assertEqual(self.lines(R.USERS), [OLD])

    def test_bad_addresses_are_refused(self):
        for bad in ["taro@example.com", "ta:ro@aiseed.dev", "taro", ".taro@aiseed.dev",
                    "ta..ro@aiseed.dev", "taro@aiseed.dev\nx", "taro @aiseed.dev"]:
            code, _, _ = self.main("tasu", bad)
            self.assertEqual(code, 1, bad)
        self.assertEqual(self.lines(R.USERS), [OLD])

    def test_odd_hash_is_refused(self):
        def run(args, given=None):
            return "{ARGON2ID}$a:b\n" if args[1:2] == ["pw"] else ""
        R.run = run
        code, _, _ = self.main("tasu", "taro@aiseed.dev")
        self.assertEqual(code, 1)
        self.assertEqual(self.lines(R.USERS), [OLD])

    def test_pw_changes_only_that_hash_and_kicks(self):
        with open(R.USERS, "a") as f:
            f.write("zz@aiseed.dev:{ARGON2ID}$zz::::::\n")
        code, _, _ = self.main("pw", "yuki@aiseed.dev")
        self.assertEqual(code, 0)
        self.assertEqual(self.lines(R.USERS),
                         ["yuki@aiseed.dev:{ARGON2ID}$new::::::", "zz@aiseed.dev:{ARGON2ID}$zz::::::"])
        self.assertIn(["doveadm", "kick", "yuki@aiseed.dev"], self.calls)

    def test_pw_refuses_unknown(self):
        self.assertEqual(self.main("pw", "taro@aiseed.dev")[0], 1)

    def test_tomeru_removes_both_lines_and_kicks(self):
        code, _, _ = self.main("tomeru", "yuki@aiseed.dev")
        self.assertEqual(code, 0)
        self.assertEqual(self.lines(R.USERS), [])
        self.assertEqual(self.lines(R.SENDER), ["# comment"])
        self.assertIn(["postmap", R.SENDER], self.calls)
        self.assertIn(["doveadm", "kick", "yuki@aiseed.dev"], self.calls)

    def test_ichiran(self):
        code, out, _ = self.main("ichiran")
        self.assertEqual((code, out), (0, "yuki@aiseed.dev\n"))


if __name__ == "__main__":
    unittest.main()
