# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tries server.py: registering and signing in with an ID and a password, and
the test account, the dialogue with a guide, the dialogue on improving, the
design and test-procedure jobs from uploaded materials, and the limits, with
a fake Gemini.

    python tameshi/test_server.py
"""
import datetime
import io
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
import zoneinfo

from fastapi.testclient import TestClient

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import server  # noqa: E402

PAGE = "https://aiai.example/app/tameshi"
SKILL = [("files", ("SKILL.md", "# 架空のアプリ".encode(), "text/markdown"))]


class FakeGemini:
    def __init__(self):
        self.seen = []  # (contents, system, the other arguments)
        self.fail = False  # Gemini that stops a job

    def __call__(self, contents, system="", schema=None, **more):
        self.seen.append((contents, system, more))
        if self.fail:
            raise server.gemini.GeminiError("Gemini が答えませんでした")
        text = contents[-1]["text"]
        if schema and "test" in schema["properties"]:
            return json.dumps({"report": "== 確かめ\n\n手順にそろっています。", "test": "= テストの手順\n\n== マニュアルの操作の確かめ\n\n直した版。"}), []
        if schema:
            return json.dumps({"report": "== 確かめ\n\n合っています。", "manual": "= 利用者マニュアル\n\n== 課題一覧\n\n課題を登録を押します。"}), []
        if "テストの手順 docs/test.adoc" in text:
            return "= テストの手順\n\n== マニュアルの操作の確かめ\n\n下書き。", []
        if "設計書 docs/design.adoc" in text:
            return "= 設計書\n\n== 画面\n\n課題一覧: 課題を登録", []
        return f"答え #{len(self.seen)}", []


def materials_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("app/SKILL.md", "---\nname: app\n---\n\n# 架空のアプリ\n\n課題と記録のアプリを作る。")
        z.writestr("app/references/a.adoc", "= 架空の調べ")
        z.writestr("app/run.sh", "echo 読まない")
        z.writestr("../outside.md", "読まない")
    return buf.getvalue()


def design_files():
    """A design and a manual as uploaded materials, for the test procedure."""
    return [("files", ("design.adoc", "= 設計書\n\n== 画面".encode(), "text/plain")),
            ("files", ("manual.adoc", "= 利用者マニュアル".encode(), "text/plain"))]


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {"BASE_URL": "https://aiai.example/tameshi", "RETURN_URLS": PAGE,
                     "DB": os.path.join(self.tmp.name, "t.db"), "TAMESHI_TEST_ID": "shinsa",
                     "TAMESHI_TEST_PASSWORD": "kakunin-no-tame", "TAMESHI_CHAT_PER_DAY": "3",
                     "TAMESHI_DAY_LIMIT": "5", "TAMESHI_REGISTER_PER_DAY": "100",
                     "TAMESHI_APPROVED": os.path.join(self.tmp.name, "approved.txt")}
        self.gemini = FakeGemini()
        self.app = server.create_app(self.env, model=self.gemini, run=lambda fn: fn())
        self.c = TestClient(self.app, follow_redirects=False)

    def tearDown(self):
        self.app.state.db.db.close()
        self.tmp.cleanup()

    def approve(self, *lines):
        """Adds lines to the file of the people the owner approves; the server reads it again each time."""
        with open(self.env["TAMESHI_APPROVED"], "a", encoding="utf-8") as f:
            f.write("".join(line + "\n" for line in lines))

    @staticmethod
    def id_of(sub):
        """The ID a person of the tests registers with: id-<sub>, so that a short name fits the form of an ID."""
        return f"id-{sub}"

    def person(self, sub, approved=True):
        """Registers the ID id-<sub> (or signs in with it, if it is registered) and returns the header of the
        session; approved (local:id-<sub>) unless said not."""
        uid, password = self.id_of(sub), "himitsu-no-pass"
        if approved:
            self.approve(f"local:{uid}")
        r = self.c.post("/api/register", json={"id": uid, "password": password})
        if r.status_code == 409:
            r = self.c.post("/api/login", json={"id": uid, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": "Bearer " + r.json()["token"]}

    def log_in_test(self, password="kakunin-no-tame"):
        return self.c.post("/api/login", json={"id": "shinsa", "password": password})

    def chat(self, h, text="始めたいです", guide="rireki"):
        return self.c.post("/api/chat", json={"guide": guide, "messages": [{"role": "user", "text": text}]}, headers=h)

    def test_info_lists_the_guides(self):
        info = self.c.get("/api/info").json()
        names = {g["name"] for g in info["guides"]}
        self.assertTrue({"rireki", "kanri", "kaiseki"} <= names)
        self.assertNotIn("news", names)  # the news was taken out on 2026-12-07
        self.assertTrue(info["test_login"])

    def test_nothing_without_signing_in(self):
        self.assertEqual(self.chat({}).status_code, 401)
        self.assertEqual(self.c.post("/api/kaizen", json={"messages": [{"role": "user", "text": "困っています"}]}).status_code, 401)
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}).status_code, 401)

    def test_the_test_account(self):
        self.assertEqual(self.log_in_test("chigau").status_code, 401)
        r = self.log_in_test()
        self.assertEqual(r.status_code, 200, r.text)
        h = {"Authorization": "Bearer " + r.json()["token"]}
        self.assertEqual(self.c.get("/api/me", headers=h).json()["provider"], "test")

    def test_dialogue_reads_the_guide(self):
        h = self.person("u1")
        r = self.chat(h)
        self.assertEqual(r.status_code, 200, r.text)
        contents, system, more = self.gemini.seen[-1]
        self.assertIn("度々聞いていることを、アプリにする", system)
        self.assertNotIn("search", more)  # the free Gemini API: no Google Search
        self.assertEqual(r.json()["left"], 2)
        self.assertEqual(self.chat(h, guide="nai").status_code, 422)

    def test_limits_per_person_and_per_day(self):
        h = self.person("u1")
        for _ in range(3):
            self.assertEqual(self.chat(h).status_code, 200)
        self.assertEqual(self.chat(h).status_code, 429)
        g = self.person("u2")
        self.assertEqual(self.chat(g).status_code, 200)
        r = self.c.post("/api/kaizen", json={"messages": [{"role": "user", "text": "困っています"}]}, headers=g)
        self.assertEqual(r.status_code, 200, r.text)
        # five calls today in all: the day's limit
        self.assertEqual(self.chat(g).status_code, 429)
        self.assertEqual(len(self.gemini.seen), 5)


    def job(self, h, kind, files=None, note=""):
        files = files or [("files", ("mirai.zip", materials_zip(), "application/zip"))]
        return self.c.post("/api/jobs", data={"kind": kind, "note": note}, files=files, headers=h)

    def test_design_job_writes_the_documents(self):
        h = {"Authorization": "Bearer " + self.log_in_test().json()["token"]}
        r = self.job(h, "sekkei")
        self.assertEqual(r.status_code, 200, r.text)
        j = self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()
        self.assertEqual(j["status"], "done", j)
        self.assertEqual(j["files"], ["docs/design.adoc", "docs/kakunin.adoc", "docs/manual.adoc"])
        self.assertEqual([x["name"] for x in j["steps"]], ["設計書を書く", "利用者マニュアルを書く", "設計書とマニュアルを照らし合わせる"])
        # what Gemini read: the Markdown and AsciiDoc of the ZIP, not the script, not a path outside it
        sent = self.gemini.seen[0][0][-1]["text"]
        self.assertIn("架空のアプリ", sent)
        self.assertNotIn("echo", sent)
        self.assertNotIn("outside", sent)
        self.assertTrue(all("search" not in more for _, _, more in self.gemini.seen))
        # a file of a job is only ever text
        manual = self.c.get(f"/api/jobs/{r.json()['id']}/file", params={"path": "docs/manual.adoc"}, headers=h)
        self.assertEqual(manual.headers["content-type"], "text/plain; charset=utf-8")
        self.assertIn("課題を登録", manual.text)
        self.assertEqual(self.c.get(f"/api/jobs/{r.json()['id']}/file", params={"path": "../../t.db"}, headers=h).status_code, 404)
        z = zipfile.ZipFile(io.BytesIO(self.c.get(f"/api/jobs/{r.json()['id']}/zip", headers=h).content))
        self.assertIn("docs/manual.adoc", z.namelist())
        # the test account is shared by reviewers, so it has no limit of one person's (a registered person has: one a day)
        self.assertEqual(self.job(h, "sekkei").status_code, 200)
        g = self.person("u43")
        self.assertEqual(self.job(g, "sekkei").status_code, 200)
        self.assertEqual(self.job(g, "sekkei").status_code, 429)

    def test_thinking_how_to_improve_is_a_dialogue_on_step_3(self):
        h = self.person("u6")
        designed = self.design_of(h)
        say = {"role": "user", "text": "先週との比べが無いのが不満です"}
        r = self.c.post("/api/kaizen", json={"messages": [say]}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        contents, system, more = self.gemini.seen[-1]
        self.assertIn("手順の 3", system)
        self.assertIn("先週との比べ", contents[-1]["text"])
        self.assertNotIn("search", more)
        self.assertEqual(r.json()["left"], 2)  # it counts among the turns of the dialogue
        # a job given with it is not read, whoever's it is
        for jid in (designed, "nai"):
            r = self.c.post("/api/kaizen", json={"job": jid, "messages": [say]}, headers=h)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertNotIn("<調べた結果>", self.gemini.seen[-1][1])
            self.assertNotIn("課題一覧: 課題を登録", self.gemini.seen[-1][1])

    def test_the_sample_needs_no_upload(self):
        h = self.person("u9")
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("こむぎ堂", self.gemini.seen[0][0][-1]["text"])

    def assertRefused(self, r, status, detail):
        self.assertEqual((r.status_code, r.json().get("detail")), (status, detail), r.text)

    def restart(self, env=None, **more):
        """The server again on the same files, with other settings or jobs that wait."""
        self.app.state.db.db.close()
        self.app = server.create_app(self.env | (env or {}), model=self.gemini, **more)
        self.c = TestClient(self.app, follow_redirects=False)

    def design_of(self, h):
        """A finished design job of this person, from the sample, for the test procedure to read."""
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()["status"], "done")
        return r.json()["id"]

    def test_the_design_job_needs_materials(self):
        h = self.person("u16")
        # the note alone is not enough: the SKILL.md is what says what to make
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "note": "毎週の集計"}, headers=h)
        self.assertRefused(r, 422, "SKILL.md と参考の資料を選んでください")
        r = self.c.post("/api/jobs", data={"kind": "sekkei"}, headers=h)
        self.assertRefused(r, 422, "SKILL.md と参考の資料を選んでください")
        # none of this used the day's design job
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 1)
        self.assertEqual(self.job(h, "sekkei", files=SKILL).status_code, 200)

    def test_a_new_job_replaces_the_earlier_finished_jobs_of_the_same_kind(self):
        h = self.person("u60")
        k = self.design_of(h)
        a = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": k}, headers=h).json()["id"]
        folder = lambda i: os.path.join(self.tmp.name, "jobs", i)
        self.assertTrue(os.path.isdir(folder(a)))
        # a refused request deletes nothing
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "tesuto"}, headers=h).status_code, 422)
        self.assertEqual(sorted(j["id"] for j in self.c.get("/api/jobs", headers=h).json()["jobs"]), sorted([a, k]))
        b = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": k}, headers=h).json()["id"]
        self.assertEqual(sorted(j["id"] for j in self.c.get("/api/jobs", headers=h).json()["jobs"]), sorted([b, k]))
        self.assertEqual(self.c.get(f"/api/jobs/{a}", headers=h).status_code, 404)
        self.assertFalse(os.path.exists(folder(a)))
        self.assertTrue(os.path.isdir(folder(k)))
        # over the limit of the day: refused, and the finished job stays
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": k}, headers=h).status_code, 429)
        self.assertEqual(self.c.get(f"/api/jobs/{b}", headers=h).status_code, 200)

    def test_the_refusals_of_a_job_say_what_is_missing(self):
        h = self.person("u18")
        r = self.c.post("/api/jobs", data={"kind": "sekkei"}, headers=h)
        self.assertRefused(r, 422, "SKILL.md と参考の資料を選んでください")
        r = self.c.post("/api/jobs", data={"kind": "tesuto"}, headers=h)
        self.assertRefused(r, 422, "読ませる設計書とマニュアルを選ぶか、資料を選んでください")
        # materials that cannot be read are another matter
        r = self.job(h, "sekkei", files=[("files", ("a.sh", b"x", "text/plain"))])
        self.assertRefused(r, 422, "資料が入っていません(.md、.adoc、.txt か、それを入れた ZIP)")
        for kind in ("nani", "chousa", "kadai"):  # the jobs that were removed are no jobs
            self.assertEqual(self.c.post("/api/jobs", data={"kind": kind}, headers=h).json()["detail"], "何をするかを選んでください")

    def test_the_counts_and_the_limits(self):
        h = self.person("u19")
        left = self.c.get("/api/me", headers=h).json()["left"]
        self.assertEqual(left, {"chat": 3, "sekkei": 1, "tesuto": 2})
        for n in (1, 0):
            self.assertEqual(self.job(h, "tesuto", files=design_files()).status_code, 200)
            self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["tesuto"], n)
        r = self.job(h, "tesuto", files=design_files())
        self.assertRefused(r, 429, "今日の分(2 回)は使い終わりました。明日またどうぞ")
        # the limit is one person's: another person's own is not used
        self.assertEqual(self.job(self.person("u20"), "tesuto", files=design_files()).status_code, 200)

    def test_the_day_counts_both_kinds_among_all_the_jobs(self):
        self.restart(env={"TAMESHI_JOBS_PER_DAY": "2"}, run=lambda fn: fn())
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=self.person("u21")).status_code, 200)
        self.assertEqual(self.job(self.person("u22"), "tesuto", files=design_files()).status_code, 200)
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=self.person("u23"))
        self.assertRefused(r, 429, "今日の受け付けは終わりました。明日またどうぞ")
        # the dialogue is not a job
        self.assertEqual(self.chat(self.person("u23")).status_code, 200)

    def test_the_test_procedure_reads_the_design_and_the_manual(self):
        h = self.person("u30")
        designed = self.design_of(h)
        before = len(self.gemini.seen)
        r = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": designed, "note": "スマートフォンで使う"}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        j = self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()
        self.assertEqual(j["status"], "done", j)
        self.assertEqual(j["files"], ["docs/test-kakunin.adoc", "docs/test.adoc"])
        self.assertEqual([x["name"] for x in j["steps"]], ["テストの手順を書く", "設計書とマニュアルと照らし合わせる"])
        # the first request has the design, the manual and the check of the job that was chosen, and the note
        sent = self.gemini.seen[before][0][-1]["text"]
        for name in ("docs/design.adoc", "docs/manual.adoc", "docs/kakunin.adoc"):
            self.assertIn(f'<ファイル name="{name}">', sent)
        self.assertIn("課題一覧: 課題を登録", sent)
        self.assertIn("= 利用者マニュアル", sent)
        self.assertIn("スマートフォンで使う", sent)
        # the result is what the check wrote, and the record of the check
        get = lambda path: self.c.get(f"/api/jobs/{r.json()['id']}/file", params={"path": path}, headers=h).text
        self.assertIn("直した版。", get("docs/test.adoc"))
        self.assertEqual(get("docs/test-kakunin.adoc").splitlines()[0], "= テストの手順の確かめ")

    def test_the_test_procedure_reads_materials_too(self):
        h = self.person("u31")
        r = self.job(h, "tesuto", files=design_files())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()["status"], "done")
        self.assertIn('<ファイル name="design.adoc">', self.gemini.seen[-2][0][-1]["text"])

    def test_the_test_procedure_needs_the_design_and_one_of_ones_own(self):
        h = self.person("u32")
        designed = self.design_of(h)
        r = self.c.post("/api/jobs", data={"kind": "tesuto"}, headers=h)
        self.assertRefused(r, 422, "読ませる設計書とマニュアルを選ぶか、資料を選んでください")
        # the sample is not read for this job
        r = self.c.post("/api/jobs", data={"kind": "tesuto", "mihon": "1"}, headers=h)
        self.assertRefused(r, 422, "読ませる設計書とマニュアルを選ぶか、資料を選んでください")
        # another person's design is no design at all
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": designed}, headers=self.person("u33")).status_code, 404)
        # a job that is not a design (a test procedure that stopped, which is given back)
        self.gemini.fail = True
        stopped = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": designed}, headers=h).json()["id"]
        self.gemini.fail = False
        r = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": stopped}, headers=h)
        self.assertRefused(r, 422, "読ませられるのは、できあがった「設計書とマニュアルを作る」の結果です")
        # none of this used the day's test procedures
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["tesuto"], 2)

    def test_the_test_procedure_has_its_own_limit(self):
        h = self.person("u34")
        designed = self.design_of(h)
        for n in (1, 0):
            self.assertEqual(self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": designed}, headers=h).status_code, 200)
            self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["tesuto"], n)
        r = self.c.post("/api/jobs", data={"kind": "tesuto", "sekkei": designed}, headers=h)
        self.assertRefused(r, 429, "今日の分(2 回)は使い終わりました。明日またどうぞ")

    def test_a_job_that_stops_is_not_counted_against_the_person(self):
        h = self.person("u35")
        self.gemini.fail = True
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        j = self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()
        self.assertEqual((j["status"], j["error"]), ("error", "Gemini が答えませんでした"))
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 1)  # given back; one a day
        self.gemini.fail = False
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertEqual(self.c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()["status"], "done")
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 0)
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h).status_code, 429)

    def test_jobs_cut_off_by_a_restart_are_stopped_and_given_back(self):
        h = self.person("u37")
        self.restart(run=lambda fn: None)  # the job is accepted but never run, as when the old process dies
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertEqual(r.status_code, 200, r.text)
        jid = r.json()["id"]
        self.app.state.db.run("UPDATE jobs SET status = 'running' WHERE id = ?", (jid,))
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 0)
        self.restart(run=lambda fn: fn())  # the new process
        self.assertEqual([(j["id"], j["status"]) for j in self.c.get("/api/jobs", headers=h).json()["jobs"]], [(jid, "error")])
        self.assertEqual(self.c.get(f"/api/jobs/{jid}", headers=h).json()["error"],
                         "サーバーを入れ替えたため、止まりました。もう一度頼んでください")
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 1)
        self.restart(run=lambda fn: fn())  # another restart gives nothing back twice
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 1)

    def test_a_stopped_job_counts_among_all_the_jobs_of_the_day(self):
        self.restart(env={"TAMESHI_JOBS_PER_DAY": "2"}, run=lambda fn: fn())
        h = self.person("u36")
        self.gemini.fail = True
        for _ in range(2):  # each is given back to the person, so the person can ask again
            self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["sekkei"], 1)
        # but the day's number of jobs has run out
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertRefused(r, 429, "今日の受け付けは終わりました。明日またどうぞ")

    def test_replacing_earlier_jobs_does_not_get_around_the_limit_of_jobs(self):
        self.restart(env={"TAMESHI_JOBS_PER_DAY": "3", "TAMESHI_SEKKEI_PER_DAY": "10"}, run=lambda fn: fn())
        h = self.person("u38")
        for _ in range(3):  # each new job deletes the finished one before it, so the table never holds more than one
            self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h).status_code, 200)
        self.assertEqual(len(self.c.get("/api/jobs", headers=h).json()["jobs"]), 1)
        r = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h)
        self.assertRefused(r, 429, "今日の受け付けは終わりました。明日またどうぞ")

    def reviewer(self):
        return {"Authorization": "Bearer " + self.log_in_test().json()["token"]}

    def test_the_test_account_has_no_limit_of_one_person(self):
        # the reviewers share it: one of them using it must not shut the others out
        self.restart(env={"TAMESHI_DAY_LIMIT": "100"}, run=lambda fn: fn())
        t = self.reviewer()
        for _ in range(5):  # one person may talk 3 times a day
            self.assertEqual(self.chat(t).status_code, 200)
        for _ in range(2):  # and may ask for one design a day
            self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=t).status_code, 200)
        g = self.person("u40")
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=g).status_code, 200)
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=g).status_code, 429)

    def test_the_test_account_is_shown_what_is_left_of_everyone_s_limits(self):
        t = self.reviewer()  # a day's limit of 5 Gemini calls in all (setUp)
        left = self.c.get("/api/me", headers=t).json()["left"]
        self.assertEqual(set(left.values()), {5})
        r = self.chat(t)
        self.assertEqual(r.json()["left"], 4)
        self.assertEqual(set(self.c.get("/api/me", headers=t).json()["left"].values()), {4})
        for _ in range(3):
            self.assertEqual(self.chat(t).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=t).json()["left"]["chat"], 1)
        self.assertEqual(self.chat(t).json()["left"], 0)
        r = self.chat(t)
        self.assertRefused(r, 429, "今日の受け付けは終わりました。明日またどうぞ")
        # a registered person still has a limit of one's own, and is shown it
        self.assertEqual(self.c.get("/api/me", headers=self.person("u41")).json()["left"]["chat"], 3)

    def test_the_test_account_is_limited_by_the_jobs_of_everyone(self):
        self.restart(env={"TAMESHI_DAY_LIMIT": "100", "TAMESHI_JOBS_PER_DAY": "2"}, run=lambda fn: fn())
        t = self.reviewer()
        self.assertEqual(self.c.get("/api/me", headers=t).json()["left"]["sekkei"], 2)
        for left in (1, 0):
            self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=t).status_code, 200)
            self.assertEqual(self.c.get("/api/me", headers=t).json()["left"]["sekkei"], left)
        r = self.job(t, "tesuto", files=design_files())
        self.assertRefused(r, 429, "今日の受け付けは終わりました。明日またどうぞ")
        # the dialogue is not a job
        self.assertEqual(self.chat(t).status_code, 200)

    def test_the_test_account_s_jobs_are_kept_longer(self):
        t, g = self.reviewer(), self.person("u42")
        ids = {w: self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h).json()["id"] for w, h in (("test", t), ("local", g))}

        def age(who, days):
            self.app.state.db.run("UPDATE jobs SET created = ? WHERE id = ?", (time.time() - days * 86400, ids[who]))

        def shown(who, h):
            return self.c.get(f"/api/jobs/{ids[who]}", headers=h).status_code, os.path.isdir(os.path.join(self.tmp.name, "jobs", ids[who]))

        self.assertEqual((shown("test", t), shown("local", g)), ((200, True), (200, True)))
        age("test", 8), age("local", 8)  # a person's job goes after 7 days, the test account's does not
        self.restart(run=lambda fn: fn())
        self.assertEqual((shown("test", t), shown("local", g)), ((200, True), (404, False)))
        age("test", 59)
        self.restart(run=lambda fn: fn())
        self.assertEqual(shown("test", t), (200, True))
        age("test", 61)  # 60 days is the default
        self.restart(run=lambda fn: fn())
        self.assertEqual(shown("test", t), (404, False))

    def test_the_days_the_test_account_s_jobs_are_kept_can_be_set(self):
        t = self.reviewer()
        jid = self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=t).json()["id"]
        self.app.state.db.run("UPDATE jobs SET created = ? WHERE id = ?", (time.time() - 20 * 86400, jid))
        self.restart(env={"TAMESHI_TEST_KEEP_DAYS": "30"}, run=lambda fn: fn())
        self.assertEqual(self.c.get(f"/api/jobs/{jid}", headers=t).status_code, 200)
        self.restart(env={"TAMESHI_TEST_KEEP_DAYS": "10"}, run=lambda fn: fn())
        self.assertEqual(self.c.get(f"/api/jobs/{jid}", headers=t).status_code, 404)

    # ---- the record the owner improves aiai from -----------------------------------------------------------

    def kiroku(self):
        """The lines of the record, of all the days."""
        folder = os.path.join(self.tmp.name, "kiroku")
        lines = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".jsonl"):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    lines += [json.loads(x) for x in f]
        return lines

    def test_what_is_written_and_answered_is_kept_without_the_address(self):
        h = self.person("u1")
        self.chat(h, text="毎朝、同じ表を作っています")
        self.c.post("/api/kaizen", json={"messages": [{"role": "user", "text": "表の並びが毎回ずれます"}]}, headers=h)
        self.c.post("/api/jobs", data={"kind": "sekkei", "note": "店の在庫"}, files=SKILL, headers=h)
        chat, kaizen, job = self.kiroku()
        self.assertEqual((chat["kind"], chat["guide"], chat["turn"]), ("chat", "rireki", 1))
        self.assertEqual((chat["said"], chat["answer"]), ("毎朝、同じ表を作っています", "答え #1"))
        self.assertEqual((kaizen["kind"], kaizen["said"]), ("kaizen", "表の並びが毎回ずれます"))
        self.assertEqual((job["kind"], job["status"], job["note"], job["materials"]), ("sekkei", "done", "店の在庫", ["SKILL.md"]))
        self.assertEqual(sorted(job["results"]), ["docs/design.adoc", "docs/kakunin.adoc", "docs/manual.adoc"])
        self.assertFalse(any("who" in x for x in (chat, kaizen, job)))  # nothing tells who wrote it
        with open(os.path.join(self.tmp.name, "kiroku", sorted(os.listdir(os.path.join(self.tmp.name, "kiroku")))[-1]), encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn(self.id_of("u1"), text)  # not the ID of the sign-in
        self.assertNotIn("u1", text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "kiroku", ".salt")))
        # the turns of one dialogue have one number, made from its first message; another dialogue has another
        self.c.post("/api/chat", json={"guide": "rireki", "messages": [
            {"role": "user", "text": "毎朝、同じ表を作っています"}, {"role": "model", "text": "答え #1"},
            {"role": "user", "text": "表は 3 つです"}]}, headers=h)
        self.chat(self.person("u2"), text="ほかの話です")
        second, other = self.kiroku()[-2:]
        self.assertEqual((second["turn"], second["dialogue"]), (2, chat["dialogue"]))
        self.assertNotEqual(other["dialogue"], chat["dialogue"])

    def test_the_test_account_is_marked_in_the_record(self):
        self.chat(self.reviewer())
        self.assertTrue(self.kiroku()[-1]["test"])
        self.chat(self.person("u1"))
        self.assertNotIn("test", self.kiroku()[-1])

    def test_the_counts_of_uses_are_kept_7_days(self):
        self.chat(self.person("u1"))
        self.app.state.db.run("INSERT INTO uses VALUES ('2000-01-01', 'local', 'id-old', 'chat', 3)")
        self.restart(run=lambda fn: fn())
        self.chat(self.person("u2"))  # a call that signs in purges
        days = {r["day"] for r in self.app.state.db.all("SELECT day FROM uses")}
        self.assertNotIn("2000-01-01", days)
        self.assertTrue(days)

    def test_the_record_is_kept_30_days_or_not_at_all(self):
        h = self.person("u1")
        self.chat(h)
        folder = os.path.join(self.tmp.name, "kiroku")
        today = datetime.datetime.now(zoneinfo.ZoneInfo("Asia/Tokyo")).date()
        old, kept = [(today - datetime.timedelta(days=d)).isoformat() + ".jsonl" for d in (31, 29)]
        for name in (old, kept):
            open(os.path.join(folder, name), "w").close()
        self.restart(run=lambda fn: fn())
        self.c.get("/api/info")
        self.chat(self.person("u2"))  # a call that signs in purges the old files
        self.assertEqual((os.path.exists(os.path.join(folder, old)), os.path.exists(os.path.join(folder, kept))), (False, True))
        before = len(self.kiroku())
        self.restart(env={"TAMESHI_KIROKU_DAYS": "0"}, run=lambda fn: fn())
        self.chat(self.person("u3"))
        self.assertEqual(len(self.kiroku()), before)
        for name in os.listdir(folder):  # no ID of a person in any file of the record
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                text = f.read()
            for sub in ("u1", "u2", "u3"):
                self.assertNotIn(self.id_of(sub), text)

    # ---- registering with an ID and a password, and the owner's approval ----------------------------------

    def register(self, uid="taro", password="himitsu-no-pass"):
        return self.c.post("/api/register", json={"id": uid, "password": password})

    def local(self, uid="taro", password="himitsu-no-pass"):
        r = self.register(uid, password)
        self.assertEqual(r.status_code, 200, r.text)
        return {"Authorization": "Bearer " + r.json()["token"]}

    def test_anyone_may_register_and_is_signed_in_at_once(self):
        h = self.local()
        me = self.c.get("/api/me", headers=h).json()
        self.assertEqual(me, {"provider": "local", "id": "taro", "approved": False, "kaihatsu": False, "left": me["left"]})
        # the ID is put in small letters
        self.assertEqual(self.c.get("/api/me", headers=self.local("Hanako-2")).json()["id"], "hanako-2")

    def test_the_form_of_an_id_and_of_a_password(self):
        for uid in ("ab", "x" * 33, "ta ro", "taro!", "たろう", ""):
            r = self.register(uid)
            self.assertRefused(r, 422, "ID は、3〜32 字の、小文字の英数字と - _ で書いてください")
        for password in ("1234567", "x" * 73, ""):
            self.assertRefused(self.register("taro", password), 422, "パスワードは、8 字以上、72 字までで書いてください")
        self.assertEqual(self.register("a-b_c").status_code, 200)  # - and _ are allowed
        self.assertEqual(self.register("x" * 32, "y" * 72).status_code, 200)  # the longest

    def test_an_id_that_is_used_cannot_be_registered_again(self):
        self.local("taro")
        self.assertRefused(self.register("taro", "another-pass"), 409, "この ID は使われています")
        self.assertRefused(self.register("TARO", "another-pass"), 409, "この ID は使われています")
        # nor the ID of the test account
        self.assertRefused(self.register("shinsa", "another-pass"), 409, "この ID は使われています")

    def test_only_so_many_may_register_a_day(self):
        self.restart(env={"TAMESHI_REGISTER_PER_DAY": "2"}, run=lambda fn: fn())
        self.local("one")
        self.local("two")
        self.assertRefused(self.register("three"), 429, "今日の登録は終わりました。明日またどうぞ")
        # an ID that is used is told so, and a wrong form is, before the number is looked at
        self.assertRefused(self.register("one"), 409, "この ID は使われています")
        self.assertRefused(self.register("x"), 422, "ID は、3〜32 字の、小文字の英数字と - _ で書いてください")

    def test_the_password_is_not_kept_only_its_salted_hash(self):
        self.local("taro", "himitsu-no-pass")
        self.local("jiro", "himitsu-no-pass")
        rows = {r["id"]: r for r in self.app.state.db.all("SELECT * FROM users")}
        for row in rows.values():
            self.assertNotIn("himitsu-no-pass", [row[k] for k in row.keys()])
            self.assertEqual(len(row["salt"]), 32)
            self.assertEqual(row["hash"], server.hash_password("himitsu-no-pass", row["salt"]))
        # the same password gives another value for another person, by the salt
        self.assertNotEqual(rows["taro"]["hash"], rows["jiro"]["hash"])
        self.assertEqual(server.PBKDF2_ROUNDS, 600_000)

    def test_a_registered_person_signs_in_with_the_id_and_the_password(self):
        self.local("taro", "himitsu-no-pass")
        r = self.c.post("/api/login", json={"id": "taro", "password": "himitsu-no-pass"})
        self.assertEqual(r.status_code, 200, r.text)
        me = self.c.get("/api/me", headers={"Authorization": "Bearer " + r.json()["token"]}).json()
        self.assertEqual((me["provider"], me["id"]), ("local", "taro"))
        self.assertEqual(self.c.post("/api/login", json={"id": "TARO", "password": "himitsu-no-pass"}).status_code, 200)
        for body in ({"id": "taro", "password": "chigau-pass"}, {"id": "nobody", "password": "himitsu-no-pass"}, {"id": "taro"}, {}):
            self.assertRefused(self.c.post("/api/login", json=body), 401, "ID かパスワードが違います")
        # the test account comes in by the same way
        self.assertEqual(self.log_in_test().status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers={"Authorization": "Bearer " + self.log_in_test().json()["token"]}).json()["provider"], "test")

    def test_an_id_is_shut_for_the_day_after_too_many_wrong_passwords(self):
        from unittest import mock
        self.local("taro", "himitsu-no-pass")
        with mock.patch.object(server, "FAILED_LOGINS", 2):
            for _ in range(2):
                self.assertEqual(self.c.post("/api/login", json={"id": "taro", "password": "chigau-pass"}).status_code, 401)
            # shut: even the right password does not come in, today
            self.assertRefused(self.c.post("/api/login", json={"id": "taro", "password": "himitsu-no-pass"}), 429, "今日は、この ID では入れません")
            # an ID counts by itself: another ID, and the test account, are not shut
            self.local("jiro", "himitsu-no-pass")
            self.assertEqual(self.c.post("/api/login", json={"id": "jiro", "password": "himitsu-no-pass"}).status_code, 200)
            self.assertEqual(self.log_in_test().status_code, 200)
            # an ID that does not exist is counted too
            for _ in range(2):
                self.c.post("/api/login", json={"id": "nobody", "password": "x"})
            self.assertEqual(self.c.post("/api/login", json={"id": "nobody", "password": "x"}).status_code, 429)
            # the test account is shut the same way
            for _ in range(2):
                self.log_in_test("chigau")
            self.assertRefused(self.log_in_test(), 429, "今日は、この ID では入れません")

    def test_a_person_who_is_not_approved_may_not_ask_gemini(self):
        h = self.local("taro")
        before = len(self.gemini.seen)
        refused = "承認されるまで、Gemini には頼めません"
        self.assertRefused(self.chat(h), 403, refused)
        self.assertRefused(self.c.post("/api/kaizen", json={"messages": [{"role": "user", "text": "困っています"}]}, headers=h), 403, refused)
        self.assertRefused(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h), 403, refused)
        self.assertEqual(len(self.gemini.seen), before)  # Gemini was not called, and nothing was counted
        self.assertEqual(self.c.get("/api/me", headers=h).json()["left"]["chat"], 3)
        # what is not a way to Gemini is open to them: reading the jobs (none), the list, the information
        self.assertEqual(self.c.get("/api/jobs", headers=h).json(), {"jobs": []})
        # a way that does not exist is told first (422) before the approval (403)
        self.assertRefused(self.c.post("/api/jobs", data={"kind": "nani"}, headers=h), 422, "何をするかを選んでください")

    def test_the_approved_file_counts_at_once_and_is_read_each_time(self):
        h = self.local("taro")
        self.assertEqual(self.chat(h).status_code, 403)
        self.approve("# the owner's file", "", "  LOCAL:Taro  # a comment")  # lines are not case-sensitive, and may have comments
        self.assertEqual(self.chat(h).status_code, 200)  # no restart
        me = self.c.get("/api/me", headers=h).json()
        self.assertEqual((me["approved"], me["kaihatsu"]), (True, True))
        self.assertEqual(self.c.post("/api/jobs", data={"kind": "sekkei", "mihon": "1"}, headers=h).status_code, 200)  # an approved person may ask for jobs
        with open(self.env["TAMESHI_APPROVED"], "w", encoding="utf-8") as f:  # the owner takes the line away
            f.write("")
        self.assertEqual(self.chat(h).status_code, 403)
        os.remove(self.env["TAMESHI_APPROVED"])  # no file at all: nobody but the test account
        self.assertEqual(self.chat(h).status_code, 403)
        self.assertEqual(self.chat({"Authorization": "Bearer " + self.log_in_test().json()["token"]}).status_code, 200)

    def test_the_test_account_is_always_approved(self):
        t = {"Authorization": "Bearer " + self.log_in_test().json()["token"]}
        self.assertEqual(self.c.get("/api/me", headers=t).json()["approved"], True)
        self.assertEqual(self.chat(t).status_code, 200)

    def test_the_owner_s_list_shows_who_registered_and_who_is_approved(self):
        self.local("taro")
        self.local("jiro")
        self.approve("local:jiro")
        lines = server.users_report(self.env["DB"], self.env["TAMESHI_APPROVED"])
        table = [x.split("\t") for x in lines]
        self.assertEqual(table[0], ["名前", "種類", "登録した日", "承認", "approved.txt に足す行"])
        by = {row[0]: row for row in table[1:]}
        self.assertEqual((by["taro"][1], by["taro"][3], by["taro"][4]), ("local", "未承認", "local:taro"))
        self.assertEqual((by["jiro"][1], by["jiro"][3]), ("local", "承認済み"))
        self.assertEqual(sorted(by), ["jiro", "taro"])  # only the registered IDs
        self.assertRegex(by["taro"][2], r"^\d{4}-\d{2}-\d{2}$")
        # the command prints the same, from the files the server uses
        import subprocess
        out = subprocess.run([sys.executable, os.path.join(HERE, "server.py"), "users"], capture_output=True, text=True, timeout=60,
                             env=dict(os.environ, DB=self.env["DB"], TAMESHI_APPROVED=self.env["TAMESHI_APPROVED"]))
        self.assertEqual(out.returncode, 0, out.stderr[-300:])
        self.assertEqual(out.stdout.strip().splitlines(), lines)

    def test_what_apple_and_google_sign_in_left_is_deleted_at_start(self):
        h = self.person("u70")
        kept = self.design_of(h)
        db, now = self.app.state.db, time.time()
        # what a server of before 2026-12-07 kept of a person who signed in with Google
        db.run("CREATE TABLE people (provider TEXT, sub TEXT, email TEXT, created REAL, PRIMARY KEY (provider, sub))")
        db.run("INSERT INTO people VALUES ('google', 'g1', 'g1@example.jp', ?)", (now,))
        token = "google-no-session"
        db.run("INSERT INTO sessions VALUES (?, 'google', 'g1', 'g1@example.jp', ?)", (server.ms.digest(token), now + 86400))
        db.run("INSERT INTO codes VALUES ('c1', 'apple', 'a1', 'a1@example.jp', ?)", (now,))
        db.run("INSERT INTO states VALUES ('s1', 'google', 'n1', ?, ?)", (PAGE, now))
        db.run("INSERT INTO jobs VALUES ('gjob', 'google', 'g1', 'sekkei', 'done', '', '[]', ?, ?)", (now, now))
        db.run("INSERT INTO uses VALUES ('2026-12-07', 'google', 'g1', 'sekkei', 1)")
        folder = lambda i: os.path.join(self.tmp.name, "jobs", i)
        os.makedirs(os.path.join(folder("gjob"), "docs"))
        with open(os.path.join(folder("gjob"), "docs", "design.adoc"), "w", encoding="utf-8") as f:
            f.write("= 設計書")
        self.restart(run=lambda fn: fn())
        db = self.app.state.db
        self.assertIsNone(db.one("SELECT 1 FROM sqlite_master WHERE name = 'people'"))
        for table in ("jobs", "uses", "sessions", "codes", "states"):
            self.assertEqual(db.all(f"SELECT * FROM {table} WHERE provider IN ('google', 'apple')"), [], table)
        self.assertFalse(os.path.exists(folder("gjob")))
        self.assertEqual(self.c.get("/api/me", headers={"Authorization": "Bearer " + token}).status_code, 401)
        # a registered person's job stays
        self.assertEqual(self.c.get(f"/api/jobs/{kept}", headers=h).json()["status"], "done")
        self.assertTrue(os.path.isdir(folder(kept)))

    def test_jobs_are_only_for_the_owner_and_the_allowed(self):
        h = self.person("u1")
        jid = self.job(h, "sekkei", files=SKILL).json()["id"]
        other = self.person("u2")
        self.assertEqual(self.c.get(f"/api/jobs/{jid}", headers=other).status_code, 404)
        self.assertEqual(self.job(h, "sekkei", files=[("files", ("a.sh", b"x", "text/plain"))]).status_code, 422)
        # a person the owner has not approved may not start a job
        self.assertRefused(self.job(self.person("u3", approved=False), "sekkei"), 403, "承認されるまで、Gemini には頼めません")


if __name__ == "__main__":
    unittest.main(verbosity=2)
