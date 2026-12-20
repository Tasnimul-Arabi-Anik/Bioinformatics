"""Integration suite. Run against an isolated Compose project with BIOWEB_TEST=1."""

import io
import os
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import compute
from accounts import issue
from analysis import EXAMPLE, EXAMPLE_COLS, calculate
from core import AREAS, ROOT, connect, token
from docx import Document
from fastapi.testclient import TestClient
from main import app
from openpyxl import Workbook
from PIL import Image
from worker import context


class NumericTests(unittest.TestCase):
    def test_fixture(self):
        def run(key, *fields):
            return calculate(key, EXAMPLE_COLS, EXAMPLE, ["measure", *fields])["rows"]

        summary = run("summary")[0]
        self.assertEqual(summary[:4], [4, 1, 2.5, 2.5])
        self.assertAlmostEqual(summary[4], (5 / 3) ** 0.5)
        self.assertEqual(
            [r[:4] for r in run("comparison", "group")],
            [["A", 2, 0, 1.5], ["B", 2, 1, 3.5]],
        )
        self.assertAlmostEqual(run("correlation", "second")[0][-1], 1.0)
        self.assertAlmostEqual(run("heatmap", "second")[0][2], 1.0)
        self.assertEqual([r[-1] for r in run("distribution")], [2, 2])
        self.assertEqual(run("report"), run("summary"))


@unittest.skipUnless(os.getenv("BIOWEB_TEST") == "1", "requires a test database")
class Integration(unittest.TestCase):
    def test_flow(self):
        with TestClient(app, headers={"x-bioresearch": "1"}) as client:
            code = token()

            def post(path, body, status=200):
                res = client.post(path, json=body)
                self.assertEqual(res.status_code, status, (path, res.text[:300]))
                return res.json()

            def login(name):
                post(
                    "/auth/login",
                    dict(email=name + "@example.org", **{"password": code}),
                )

            def register(name, invite):
                post(
                    "/auth/register",
                    dict(
                        name=name,
                        email=name + "@example.org",
                        **{"password": code},
                        invitation=invite,
                    ),
                )

            with connect() as db:
                invitation = issue(db, None, "administrator", None)
            register("alpha", invitation)
            register_path = "/auth/register"
            post(
                register_path,
                dict(
                    email="z@example.org",
                    name="z",
                    **{"password": code},
                    invitation=invitation,
                ),
                400,
            )
            user = client.get("/projects").json()["user"]
            self.assertTrue((ROOT / user["id"] / "profile").is_dir())
            invite = post(
                "/auth/invite", dict(email="beta@example.org", role="researcher")
            )
            task = post("/projects", {"title": "Test A"})["id"]
            self.assertTrue((ROOT / user["id"] / task / "figures/manuscript").is_dir())
            path = "/storage/" + task

            def upload(name, data, status=200):
                res = client.post(path, files={"file": (name, data)})
                self.assertEqual(res.status_code, status, res.text[:200])
                return res.json()

            data = b"measure,second,group\n1,2,A\n2,4,A\n3,6,B\n4,8,B\n,,B\n"
            f = upload("a.csv", data)
            self.assertTrue(upload("b.csv", data)["duplicate"])
            self.assertEqual(upload("a.csv", data + b"5,10,B\n")["version"], 2)
            upload("../bad.csv", data, 422)
            upload("a.xlsx", b"invalid", 422)
            book = Workbook()
            book.active.append(EXAMPLE_COLS)
            book.active.append([1, 2, "A"])
            buf = io.BytesIO()
            book.save(buf)
            xl = upload("test.xlsx", buf.getvalue())
            self.assertEqual(
                client.get(path + "/" + xl["id"] + "/preview").json()["total"], 1
            )
            self.assertEqual(
                client.get(path + "/" + f["id"] + "/preview?sort=measure").json()[
                    "total"
                ],
                5,
            )
            cards = client.get("/library").json()["cards"]
            self.assertEqual(len(cards), 18)
            for c in cards:
                plan = post(
                    "/analysis/plans/" + task,
                    dict(
                        files=[f["id"]],
                        card=c["id"],
                        fields=c["body"]["fields"],
                        model="none",
                    ),
                )
                post(f"/runs/{task}/{plan['id']}/approve", {})
                with connect() as db:
                    self.assertTrue(compute.process(db))
                result = client.get("/runs/" + task).json()[0]
                self.assertEqual(result["state"], "completed", result["message"])
                if c["key"] == "summary":
                    rid = result["artifacts"]["outputs"][0]
            fig = post(
                "/figures/" + task,
                dict(
                    output=rid,
                    collection="manuscript",
                    number="1",
                    caption="Test caption",
                    color="#122288",
                    xlabel="Statistic",
                    ylabel="Value",
                    width=4,
                    height=3,
                ),
            )
            for ext in ("png", "pdf", "svg"):
                resp = client.get(f"/figures/{task}/{fig['id']}/{ext}")
                self.assertEqual(resp.status_code, 200)
                if ext == "png":
                    self.assertEqual(
                        Image.open(io.BytesIO(resp.content)).size, (1200, 900)
                    )
            section = dict(section="Results", text="Mean 2.5.", evidence=[rid])
            rev = post("/manuscript/" + task, section)
            post("/manuscript/" + task, section, 409)
            review = dict(
                submission="Journal",
                round=1,
                reviewer="R1",
                section="Results",
                original="Report the mean.",
                response="Added it.",
                revision=rev["id"],
                evidence=[rid],
                resolved=True,
            )
            post("/reviews/" + task, review)
            post("/references/" + task, dict(title="Test", doi="10.1234/abcd"))
            post("/references/" + task, dict(title="Other", doi="10.1234/ABCD"), 409)
            post(
                "/references/" + task + "/import",
                dict(
                    format="BibTeX",
                    text="@article{one, title={Paper one}, year={2020}}",
                ),
            )
            post(
                "/references/" + task + "/import",
                dict(format="RIS", text="TY  - JOUR\nTI  - Paper two\nER  - \n"),
            )
            archive = client.get(f"/outputs/{task}/publication/package")
            with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
                for name, expected in [
                    ("Manuscript", "Mean 2.5."),
                    ("Response_to_Reviewers", "Resolved"),
                ]:
                    doc = Document(io.BytesIO(z.read(name + ".docx")))
                    self.assertIn(expected, " ".join(p.text for p in doc.paragraphs))
                self.assertIn("Paper one", z.read("References.ris").decode())
                self.assertIn("Paper two", z.read("References.bib").decode())
                self.assertIn(f"Figures/Figure-{fig['id']}.png", z.namelist())
            chat = "/chat/" + task
            job = post(chat, dict(question="Explain", area=AREAS[0], evidence=rid))
            with connect() as db:
                self.assertIn(f"Table {rid}", str(context(db, job)))
            self.assertEqual(client.get(chat, params={"area": AREAS[1]}).json(), [])
            dashboard = client.get("/admin").json()
            item = next(
                x for x in dashboard["library"] if x["key"] == "starter-Writing"
            )
            self.assertEqual(item["status"], "pending")
            with connect() as db:
                self.assertNotIn(item["body"]["text"], str(context(db, job)))
            post("/admin/library/" + str(item["id"]), {"action": "publish"})
            with connect() as db:
                self.assertIn(item["body"]["text"], str(context(db, job)))
            post(
                "/admin/library/" + str(item["id"]),
                {"action": "revise", "text": "New note"},
            )
            post("/admin/library/" + str(item["id"]), {"action": "retire"})
            with connect() as db:
                self.assertNotIn(item["body"]["text"], str(context(db, job)))
            post("/admin/users/" + user["id"], dict(suspended=False, quota=1))
            upload("over.csv", b"x,y\n1,2\n", 413)
            self.assertEqual(
                client.post(
                    "/projects",
                    json={"title": "bad"},
                    headers={"origin": "https://invalid.example"},
                ).status_code,
                403,
            )
            self.assertEqual(client.get("/tools").status_code, 404)
            register("beta", invite["invitation"])
            beta = client.get("/projects").json()
            self.assertEqual(beta["tasks"], [])
            other = post("/projects", dict(title="Independent"))["id"]
            self.assertEqual(client.get("/admin").status_code, 403)
            post("/manuscript/" + other, section, 404)
            for url in (
                path + "/" + f["id"],
                chat + "?area=Metagenomics",
                "/projects/" + task,
            ):
                self.assertEqual(client.get(url).status_code, 404)
            login("alpha")

            def share(permission):
                post(
                    "/projects/" + task + "/share",
                    dict(email="beta@example.org", permission=permission),
                )

            share("commenter")
            login("beta")
            post(
                "/manuscript/" + task + "/comments",
                dict(section="Results", text="Great"),
            )
            post("/manuscript/" + task, section, 403)
            self.assertEqual(client.get(path + "/" + f["id"]).content, data)
            login("alpha")
            share("editor")
            login("beta")
            post("/manuscript/" + task, dict(**section, base=1))
            question = post(chat, dict(question="Read", area=AREAS[0]))
            login("alpha")
            share("remove")
            with connect() as db:
                self.assertIsNone(context(db, question))
            post("/admin/users/" + beta["user"]["id"], dict(suspended=True, quota=0))
            post(
                "/auth/login", dict(email="beta@example.org", **{"password": code}), 401
            )
            post("/auth/logout", {})
            self.assertEqual(
                client.get(
                    "/projects", headers={"x-bioweb-user-id": user["id"]}
                ).status_code,
                401,
            )


@unittest.skipUnless(os.getenv("BIOWEB_TEST") == "1", "requires a test database")
class ChatTests(unittest.TestCase):
    def setUp(self):
        self.a = TestClient(app, headers={"x-bioresearch": "1"})
        self.b = TestClient(app, headers={"x-bioresearch": "1"})
        self.a.__enter__()
        self.addCleanup(self.a.__exit__, None, None, None)
        for client in (self.a, self.b):
            with connect() as db:
                invite = issue(db, None, "administrator", None)
            result = client.post(
                "/auth/register",
                json=dict(
                    name="Chat",
                    email=token()[:16] + "@example.org",
                    invitation=invite,
                    **{"password": token()},
                ),
            )
            self.assertEqual(result.status_code, 200)
        from unittest.mock import patch

        self.author = self.a.get("/projects").json()["user"]["id"]
        self.owner = patch("chat.CODEX_OWNER", self.author)
        self.owner.start()
        self.addCleanup(self.owner.stop)
        self.data = dict(question="Synthetic question", area=AREAS[0])

    def test_private_scope_and_feedback(self):
        job = self.a.post("/chat/personal", json=self.data).json()
        with connect() as db:
            db.execute(
                "update conversations set state='done',answer='Private response' where id=%s",
                (job["id"],),
            )
        for client, area, n in (
            (self.a, AREAS[0], 1),
            (self.b, AREAS[0], 0),
            (self.a, AREAS[2], 0),
        ):
            self.assertEqual(
                len(client.get("/chat/personal", params={"area": area}).json()), n
            )
        payload = dict(rating="helpful", message=job["id"])
        self.assertEqual(self.b.post("/feedback", json=payload).status_code, 404)
        self.assertEqual(self.a.post("/feedback", json=payload).status_code, 200)
        self.assertEqual(
            self.a.post("/feedback", json=dict(payload, note="Formatting")).status_code,
            200,
        )
        self.assertNotIn("Private response", self.b.get("/admin").text)
        self.assertEqual(
            self.a.post(
                "/chat/personal", json=dict(self.data, section="Results")
            ).status_code,
            422,
        )
        b_job = self.b.post("/chat/personal", json=self.data).json()
        with connect() as db:
            self.assertNotIn("Private response", str(context(db, b_job)))

    def test_codex_authorization_and_session_guidance(self):
        from uuid import uuid4

        args = dict(self.data, model="codex")
        self.assertEqual(self.a.post("/chat/personal", json=args).status_code, 400)
        args["cloud_consent"] = True
        self.assertEqual(self.b.post("/chat/personal", json=args).status_code, 403)
        self.assertEqual(
            self.b.post(
                "/chat/personal", json=dict(args, model="arbitrary")
            ).status_code,
            422,
        )
        link = dict(area=AREAS[0], thread=str(uuid4()), note="Use numbered headings.")
        self.assertEqual(self.b.post("/admin/sessions", json=link).status_code, 403)
        self.assertEqual(self.a.post("/admin/sessions", json=link).status_code, 200)
        d = self.a.get("/library").json()
        self.assertNotIn(link["thread"], self.b.get("/library").text)
        self.assertNotIn(link["thread"], self.b.get("/admin").text)
        route = "/admin/library/" + str(
            next(c["id"] for c in d["connections"] if c["area"] == link["area"])
        )

        def approved(**opts):
            body = dict(args, **opts)
            preview = self.a.post("/chat/personal/preview", json=body).json()
            return self.a.post(
                "/chat/personal", json=dict(body, approval=preview["approval"])
            ).json()

        self.assertEqual(self.a.post("/chat/personal", json=args).status_code, 409)
        j = approved()
        self.assertIsNone(j["session_guidance"])
        self.assertEqual(
            self.a.post(route, json={"action": "publish"}).status_code, 200
        )
        j = approved()
        with connect() as db:
            j = db.execute(
                "select * from conversations where id=%s", (j["id"],)
            ).fetchone()
            self.assertIn(link["note"], str(context(db, j)))
        off = approved(use_session=False)
        with connect() as db:
            self.assertNotIn(link["note"], str(context(db, off)))
        self.a.post(route, json={"action": "retire"})
        with connect() as db:
            self.assertNotIn(link["note"], str(context(db, j)))
