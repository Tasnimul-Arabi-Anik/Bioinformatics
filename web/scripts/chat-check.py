"""Exercise private chat in the disposable browser stack, with synthetic data."""

import os
import secrets
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def main():
    origin = "http://127.0.0.1:3110"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        destination = Path(tempfile.mkdtemp(prefix="bio-chat-"))
        print(destination)
        page.on("pageerror", lambda e: print("Page error:", e))
        button = lambda name: page.get_by_role("button", name=name, exact=True).first
        try:
            page.goto(origin)
            page.wait_for_load_state("networkidle")
            invitation = subprocess.check_output(
                [
                    "docker",
                    "exec",
                    "bioresearch-browser-api",
                    "python",
                    "-c",
                    "from core import connect; from accounts import issue; db=connect(); print(issue(db,None,'administrator',None)); db.commit()",
                ],
                text=True,
            ).strip()
            button("I have an invitation code").click()
            email = secrets.token_hex(6) + "@example.org"
            for k, v in dict(
                name="Demo",
                email=email,
                invitation=invitation,
                **{"password": secrets.token_hex(16)},
            ).items():
                page.locator(f'input[name="{k}"]').fill(v)
            button("Create account").click()
            expect(page.locator("h1")).to_have_text("Dashboard")
            user = page.request.get(origin + "/api/projects").json()["user"]
            assert user["email"] == email
            assert not page.request.get(origin + "/api/projects").json()["tasks"]
            env = dict(
                os.environ,
                BIOWEB_CODEX_OWNER=user["id"],
                BIOWEB_PROJECTS_ROOT="/mnt/storage/projects/.bioresearch-smoke",
                BIOWEB_TAIL_ORIGIN=origin,
            )
            compose = ["docker", "compose", "-p", "bioresearch-browser"]
            subprocess.run(
                ["docker", "rm", "-f", "bioresearch-browser-api"], check=True
            )
            subprocess.run(
                compose
                + [
                    "run",
                    "--name",
                    "bioresearch-browser-api",
                    "-d",
                    "api",
                    "uvicorn",
                    "main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8110",
                    "--no-access-log",
                ],
                env=env,
                check=True,
            )
            subprocess.run(compose + ["up", "-d", "worker"], env=env, check=True)
            time.sleep(4)
            resp = page.request.post(
                origin + "/api/admin/sessions",
                headers={"x-bioresearch": "1", "origin": origin},
                data={
                    "area": "Metagenomics",
                    "thread": str(uuid.uuid4()),
                    "note": "Use short paragraphs.",
                },
            )
            assert resp.ok, resp.status
            page.reload()
            page.wait_for_load_state("networkidle")
            button("Review linked session guidance").click()
            button("Approve guidance").click()
            expect(
                page.get_by_text("Metagenomics · published", exact=True).first
            ).to_be_visible()
            button("AI Assistant").click()
            page.get_by_label("Chat model").select_option("codex")
            expect(
                page.get_by_label("Use linked session guidance", exact=False)
            ).to_be_checked()
            page.screenshot(path=str(destination / "chat.png"))
            question = page.get_by_label("Your question")
            question.fill("Respond with just the single word ready.")
            question.press("Enter")
            button("Approve and send").click()
            expect(button("Helpful")).to_be_visible(timeout=180000)
            answer = page.locator("article p").last.inner_text()
            assert "ready" in answer.lower(), answer[:100]
            button("Helpful").click()
            expect(button("Edit feedback")).to_be_visible()
            button("Edit feedback").click()
            page.locator("article textarea").fill("Demo answer feedback")
            button("Send feedback").click()
            expect(page.locator("article textarea")).to_have_count(0)
            page.get_by_label("Assistant profile").select_option("Phage Genomics")
            expect(page.locator("article")).to_have_count(0)
            page.get_by_label("Chat model").select_option("qwen4:35b-a3b-q4_K_M")
            question.fill("Respond with just the word ready.")
            question.press("Enter")
            expect(button("Helpful")).to_be_visible(timeout=180000)
            assert "ready" in page.locator("article p").last.inner_text().lower()
            page.screenshot(path=str(destination / "local.png"))
            button("Feedback").click()
            page.locator("form[role=dialog] textarea").fill("Example website feedback")
            button("Submit feedback").click()
            expect(page.get_by_role("dialog")).to_have_count(0)
            button("Administration").click()
            expect(page.locator("main.center")).to_contain_text(
                "Example website feedback"
            )
            expect(page.locator("main.center")).to_contain_text("Demo answer feedback")
            button("New Analysis").click()
            page.locator('input[name="title"]').fill("Synthetic project")
            button("Create project").click()
            page.locator("input[type=file]").set_input_files(
                {
                    "name": "never-send.csv",
                    "mimeType": "text/csv",
                    "buffer": b"never-send-column,other\n1,2\n2,3\n",
                }
            )
            button("Choose analysis").click()
            page.locator(".studyCard").filter(
                has_text="Summary table"
            ).first.get_by_role("button").click()
            page.locator("select[name=fields]").select_option("never-send-column")
            page.get_by_label("Report assistant").select_option("codex")
            button("Review plan").click()
            button("Approve & run").click()
            button("Preview for Codex").click(timeout=30000)
            dialog = page.get_by_role("dialog")
            expect(dialog).to_contain_text("1.5")
            assert "never-send" not in dialog.inner_text()
            button("Approve and send").click()
            expect(page.locator("main.center")).to_contain_text(
                "Assistant · done", timeout=240000
            )
            page.locator("nav").get_by_role("button", name="Research Reports").click()
            expect(page.locator("main.center .callout")).to_contain_text("1.5")
            with page.expect_download() as download:
                page.get_by_text("Download study draft with figures (.docx)").click()
            assert not download.value.failure()
            button("Settings").click()
            page.get_by_label("Text size on this device").select_option("large")
            page.reload()
            page.wait_for_load_state("networkidle")
            assert (
                page.locator("body").evaluate("el=>getComputedStyle(el).fontSize")
                == "18px"
            )
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload()
            page.wait_for_load_state("networkidle")
            button("Toggle navigation").click()
            button("AI Assistant").click()
            expect(page.get_by_label("Your question")).to_be_visible()
            page.screenshot(path=str(destination / "mobile.png"))
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            print("Private Codex, Qwen 4, guidance, feedback and font settings passed")
        except Exception:
            page.screenshot(path=str(destination / "failed.png"))
            print(page.locator("[role=alert]").all_text_contents())
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
