"""Only synthetic structural fixtures and numerical examples."""

import gzip
import json
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import compute
from accounts import issue
from core import AREAS, CACHE, MODEL, connect, token
from fastapi import HTTPException
from fastapi.testclient import TestClient
from inspection import inspect_file
from main import app
from tables import file_info
from worker import context


class Inspection(unittest.TestCase):
    def test_fasta_blank_lines_preserve_layout(self):
        info = inspect_file(io.BytesIO(b"\n>A\nNNNN\n\n"), "input.fasta")
        self.assertEqual(
            (info["records"], info["symbols"], info["lf"], info["lines"]), (1, 4, 4, 1)
        )
        with self.assertRaises(HTTPException):
            inspect_file(io.BytesIO(b">A\n\n"), "empty.fa")

    def test_structural_metrics(self):
        payload = gzip.compress(b"@abc\nNNN\n+\n!!!\n@xyz\nNNN\n+\nIII\n")
        result = inspect_file(io.BytesIO(payload), "test.fq.gz")
        self.assertEqual(result["mean_q33"], 20)
        self.assertEqual(result["records"], 2)
        self.assertNotIn("abc", str(result))
        for name, data in [
            ("x.fa", b">1\n>2\nN"),
            ("x.fastq", b"@1\nNN\n+\n!"),
            ("x.fa.gz", b"x"),
            ("x.fq.gz", payload[:-4]),
        ]:
            with self.assertRaises(HTTPException):
                inspect_file(io.BytesIO(data), name)


@unittest.skipUnless(os.getenv("BIOWEB_TEST") == "1", "isolated database required")
class Studies(unittest.TestCase):
    def setUp(self):
        self.a = TestClient(app, headers={"x-bioresearch": "1"})
        self.a.__enter__()
        self.addCleanup(self.a.__exit__, None, None, None)
        self.b = TestClient(app, headers={"x-bioresearch": "1"})
        for c in (self.a, self.b):
            with connect() as db:
                invite = issue(db, None, "administrator", None)
            r = c.post(
                "/auth/register",
                json={
                    "email": token()[:12] + "@example.org",
                    "invitation": invite,
                    "name": "Test",
                    "password": token(),
                },
            )
            self.assertEqual(r.status_code, 200)
        self.task = self.post("/projects", {"title": "Study"})["id"]
        self.user = self.a.get("/projects").json()["user"]
        self.path = "/storage/" + self.task
        self.cards = self.a.get("/analysis/cards").json()["cards"]
        self.url = "/runs/" + self.task
        self.plans = "/analysis/plans/" + self.task

    def post(self, url, body=None, code=200):
        r = self.a.post(url, json=body or {})
        self.assertEqual(r.status_code, code, (url, r.text[:150]))
        return r.json()

    def upload(self, name, data):
        r = self.a.post(self.path, files={"file": (name, data)})
        self.assertEqual(r.status_code, 200, r.text[:150])
        return r.json()["id"]

    def propose(self, key, files, fields=None, **kwargs):
        card = next(c for c in self.cards if c["key"] == key)
        return self.post(
            self.plans,
            dict(card=card["id"], files=files, fields=fields or [], **kwargs),
        )

    def run_job(self, plan):
        url = self.url + "/" + str(plan["id"]) + "/approve"
        self.post(url)
        self.post(url, code=409)
        with connect() as db:
            self.assertTrue(compute.process(db))
        return self.a.get(self.url).json()[0]

    def test_transfer_resume_and_validation(self):
        start = self.path + "/transfers"
        body = {"name": "synthetic.fa", "size": 8}
        self.post(start, dict(body, name="../bad.fa"), 422)
        self.post(start, dict(body, size=20 * 10**9 + 1), 413)
        with patch("tables.CHUNK", 4):
            x = self.post(start, body)
            path = start + "/" + x["id"]
            self.post(path + "/finish", code=409)

            def chunk(offset, value):
                return self.a.post(
                    path + "/chunk?offset=" + str(offset),
                    files={"file": ("blob", value)},
                )

            self.assertEqual(chunk(1, b">1\nN").status_code, 409)
            self.assertEqual(chunk(0, b">1\nN").status_code, 200)
            self.assertEqual(self.post(start, body)["received"], 4)
            self.assertEqual(self.b.post(path + "/discard", json={}).status_code, 404)
            self.assertEqual(chunk(4, b"NNN\n").status_code, 200)
            saved = self.post(path + "/finish")
            self.assertEqual(saved["inspection"]["symbols"], 4)
            self.assertEqual(self.upload("other.fa", b">1\nNNNN\n"), saved["id"])
            self.assertEqual(
                self.a.get("/projects/" + self.task).json()["transfers"], []
            )
        unfinished = self.post(start, dict(body, size=100))
        self.post(start + "/" + unfinished["id"] + "/discard")

    def test_file_choices_and_separate_plan_review(self):
        raw = b">fixture\n" + b"N" * 200 + b"\n"
        blob = gzip.compress(raw)
        fid = self.upload("fixture.fa.gz", blob)
        for area in AREAS:
            self.assertTrue(
                {"storage", "layout", "length"}
                <= {
                    c["key"]
                    for c in self.cards
                    if c["area"] == area and "FASTA" in c["formats"]
                }
            )
        plan = self.propose("storage", [fid], model=MODEL)
        q = dict(
            plan_id=plan["id"],
            model=MODEL,
            area=plan["plan"]["profile"],
            question="Check the size labels.",
        )
        url = f"{self.url}/{plan['id']}/approve"
        self.post(url, dict(consultation=dict(q, plan_id=-1)), 422)
        self.post(url, dict(consultation=q))
        self.post(url, dict(consultation=q), 409)
        with connect() as db:
            self.assertTrue(compute.process(db))
            jobs = db.execute(
                "select * from conversations where task=%s", (self.task,)
            ).fetchall()
            self.assertEqual(len(jobs), 1)
            self.assertIn("File size and compression", str(context(db, jobs[0])))
        run = self.a.get(self.url).json()[0]
        self.assertIsNone(run["assistant"])
        self.assertIn(
            f"Stored bytes {len(blob)}, Expanded bytes {len(raw)}",
            run["report"]["Results"],
        )

    def test_layout_and_verified_sources(self):
        fid = self.upload("example.fa", b">1\r\nNNN\nNN\n")
        ref = self.post(
            "/references/" + self.task, dict(title="Fixture study", verified=True)
        )
        run = self.run_job(
            self.propose("layout", [fid], model="none", references=[ref["id"]])
        )
        self.assertEqual(run["state"], "completed", run["message"])
        self.assertIn("Fixture study", run["report"]["References"])
        self.assertIn("LF 2, CRLF 1", run["report"]["Results"])
        self.assertEqual(run["artifacts"]["databases_used"], [])

    def test_revoked_approval(self):
        fid = self.upload("example.fa", b">1\nNNN\n")
        plan = self.propose("length", [fid], model="none")
        self.post(self.url + "/" + str(plan["id"]) + "/approve")
        self.post("/projects/" + self.task, dict(title="Study", archived=True))
        with connect() as db:
            self.assertTrue(compute.process(db))
        self.assertEqual(self.a.get(self.url).json()[0]["state"], "failed")
        self.assertFalse(self.a.get("/projects/" + self.task).json()["records"])

    def test_jobs_and_revisions(self):
        ids = [
            self.upload("a.fa", b">1\nNNNN\n"),
            self.upload("b.fna.gz", gzip.compress(b">1\nNN\n>2\nNNN\n")),
        ]
        self.post(
            "/samples/" + self.task + "/" + ids[0],
            dict(sample="private sample", cohort="A"),
        )
        proposal = self.propose("files", ids, model="none")
        self.assertEqual(proposal["state"], "proposed")
        self.assertEqual(self.b.get(self.url).status_code, 404)
        self.assertEqual(
            self.b.post(
                self.url + "/" + str(proposal["id"]) + "/approve", json={}
            ).status_code,
            404,
        )
        self.assertFalse(self.a.get("/projects/" + self.task).json()["records"])
        run = self.run_job(proposal)
        self.assertEqual(run["state"], "completed", run["message"])
        out = run["artifacts"]["outputs"][0]
        fig = run["artifacts"]["figures"][0]
        word = self.a.get(f"/reports/{self.task}/{run['id']}/word")
        self.assertEqual(word.content[:2], b"PK")
        self.assertIn("2.5", self.a.get(f"/outputs/{self.task}/{out}").text)
        self.assertEqual(self.a.get(f"/figures/{self.task}/{fig}/png").status_code, 200)
        self.assertEqual(
            self.b.get(f"/reports/{self.task}/{run['id']}").status_code, 404
        )
        review = self.post(
            "/reviews/" + self.task,
            dict(
                submission="A",
                round=1,
                reviewer="R",
                section="Results",
                original="Clarify.",
                run=run["id"],
                figure=fig,
                evidence=[out],
            ),
        )
        again = self.propose(
            "files", ids, review=review["id"], parent=run["id"], model=MODEL
        )
        second = self.run_job(again)
        self.assertIsNone(second["assistant"])
        payload = dict(
            area=second["plan"]["profile"],
            model=MODEL,
            question="Draft the results.",
            study=second["id"],
            evidence=second["artifacts"]["outputs"][0],
        )
        draft = self.post("/chat/" + self.task, payload)
        self.post("/chat/" + self.task, payload, 409)
        second = self.a.get(self.url).json()[0]
        self.assertEqual(second["assistant"], draft["id"])
        self.assertNotEqual(second["artifacts"]["outputs"][0], out)
        self.assertEqual(self.a.get(self.url).json()[1]["report"], run["report"])
        with connect() as db:
            job = db.execute(
                "select * from conversations where id=%s", (second["assistant"],)
            ).fetchone()
            self.assertIn("Run evidence", str(context(db, job)))
        cancel = self.propose("length", ids)
        self.post(self.url + "/" + str(cancel["id"]) + "/cancel")
        self.post(self.url + "/" + str(cancel["id"]) + "/approve", code=409)

    def test_private_preview_and_reviewed_guidance(self):
        with patch("chat.CODEX_OWNER", self.user["id"]):
            self.post(
                "/admin/sessions",
                dict(area=AREAS[2], thread=str(uuid4()), note="Explain missing pairs."),
            )
            self.post("/admin/studies", dict(area=AREAS[2]), 409)
            link = next(
                r
                for r in self.a.get("/library").json()["connections"]
                if r["area"] == AREAS[2]
            )
            CACHE.set("codex-pins", json.dumps({AREAS[2]: link["thread"]}), ex=300)
            self.addCleanup(CACHE.delete, "codex-pins")
            self.post("/admin/library/" + str(link["id"]), dict(action="publish"))
            draft = self.post("/admin/studies", dict(area=AREAS[2]))
            self.post("/admin/library/" + str(draft["id"]), dict(action="publish"))
            fid = self.upload("private-name.csv", b"privatecol,other\n2,1\n5,6\n")
            proposal = self.post(
                self.plans,
                dict(
                    card=draft["id"],
                    files=[fid],
                    fields=["privatecol", "other"],
                    model="codex",
                ),
            )
            run = self.run_job(proposal)
            self.assertIsNone(run["assistant"])
            self.assertEqual(run["state"], "completed", run["message"])
            self.assertIn("Mean absolute difference 1", run["report"]["Results"])
            body = dict(
                model="codex",
                area=AREAS[2],
                question="Explain.",
                study=run["id"],
                evidence=run["artifacts"]["outputs"][0],
            )
            path = "/chat/" + self.task
            preview = self.post(path + "/preview", body)
            self.assertNotIn("private", str(preview))
            self.assertNotIn(fid, str(preview))
            body.update(approval=preview["approval"], cloud_consent=True)
            self.post(path, body, 400)
            body["history_consent"] = True
            self.post(path, dict(body, question="Modified."), 409)
            job = self.post(path, body)
            self.post(path, body, 409)
            with connect() as db:
                job = db.execute(
                    "select * from conversations where id=%s", (job["id"],)
                ).fetchone()
                self.assertEqual(context(db, job), preview["messages"])
                db.execute(
                    "update conversations set state='done', answer='Secret text' where id=%s",
                    (job["id"],),
                )
            self.assertIn("Secret text", self.a.get(self.url).text)
            project = "/projects/" + self.task
            self.post(project + "/view", dict(step=4, instructions="Hidden draft"))
            self.post(
                project + "/share",
                dict(
                    email=self.b.get("/projects").json()["user"]["email"],
                    permission="editor",
                ),
            )
            self.post(path + "/preview", body, 403)
            with connect() as db:
                self.assertIsNone(context(db, job))
            for client in [self.a, self.b]:
                for url in [project, self.url, path + "?area=" + AREAS[2]]:
                    self.assertNotIn("Secret text", client.get(url).text)
                from docx import Document

                word = Document(
                    io.BytesIO(
                        client.get(f"/reports/{self.task}/{run['id']}/word").content
                    )
                )
                self.assertNotIn("Secret text", str([p.text for p in word.paragraphs]))
            self.assertIsNone(self.b.get(project).json()["view"])
            self.assertEqual(self.a.get(project).json()["view"]["step"], 4)
            self.post("/feedback", dict(message=job["id"], rating="helpful"), 404)
            self.post(
                project + "/share",
                dict(
                    email=self.b.get("/projects").json()["user"]["email"],
                    permission="remove",
                ),
            )
            self.post("/admin/library/" + str(link["id"]), dict(action="retire"))
            with connect() as db:
                self.assertIsNone(context(db, job))
            self.assertNotIn(
                draft["id"],
                [c["id"] for c in self.a.get("/analysis/cards").json()["cards"]],
            )

    def test_table_cohort_and_integrity(self):
        ids = [
            self.upload("a.csv", b"value\n1\n2\n"),
            self.upload("b.csv", b"value\n3\n4\n"),
        ]
        run = self.run_job(self.propose("cohort", ids, ["value"], model="none"))
        self.assertIn("Mean 3.5", run["report"]["Results"])
        profile = self.run_job(
            self.propose("profile", ids[:1], ["value"], model="none")
        )
        self.assertEqual(len(profile["artifacts"]["figures"]), 2)
        plan = self.propose("cohort", ids, ["value"])
        with connect() as db:
            _, path = file_info(db, {"id": self.task, "owner": self.user["id"]}, ids[0])
            path.write_bytes(b"value\n9\n")
        self.assertEqual(self.run_job(plan)["state"], "failed")
