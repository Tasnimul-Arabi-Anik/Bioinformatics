"""Exercise private chat in the disposable browser stack, with synthetic data."""

import os
import json
import datetime
import secrets
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def synthetic_bridge(tmp):
    """One empty synthetic thread, isolated from every real operator session."""
    root = Path(tmp)
    thread = str(uuid.uuid4())
    now = datetime.datetime.now(datetime.timezone.utc)
    session = root / ".codex/sessions" / now.strftime("%Y/%m/%d")
    session.mkdir(parents=True)
    (root / ".codex/auth.json").symlink_to(Path.home() / ".codex/auth.json")
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    rollout = session / (
        "rollout-" + now.strftime("%Y-%m-%dT%H-%M-%S") + "-" + thread + ".jsonl"
    )
    rollout.write_text(
        json.dumps(
            dict(
                timestamp=timestamp,
                type="session_meta",
                payload=dict(
                    id=thread,
                    timestamp=timestamp,
                    cwd=tmp,
                    originator="bioresearch",
                    cli_version="0.179.0",
                    source="cli",
                    model_provider="openai",
                ),
            )
        )
        + "\n"
    )
    bridge = root / ".local/share/bioresearch/chat"
    bridge.mkdir(parents=True)
    pins = bridge.parent / "threads.json"
    pins.write_text(json.dumps({"Metagenomics": thread}))
    pins.chmod(0o600)
    proc = subprocess.Popen(
        ["python3", "scripts/codex-chat.py"],
        env=dict(os.environ, HOME=tmp, CODEX_HOME=str(root / ".codex")),
    )
    return thread, bridge, proc


def main(tmp):
    origin = "http://127.0.0.1:3110"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        destination = Path(tempfile.mkdtemp(prefix="bio-chat-"))
        print(destination)
        page.on("pageerror", lambda e: print("Page error:", e))
        button = lambda name: page.get_by_role("button", name=name, exact=True).first
        thread, _, proc = synthetic_bridge(tmp)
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
            expect(page.locator("h1")).to_have_text("What would you like to do?")
            user = page.request.get(origin + "/api/projects").json()["user"]
            assert user["email"] == email
            assert not page.request.get(origin + "/api/projects").json()["tasks"]
            env = dict(
                os.environ,
                BIOWEB_CODEX_OWNER=user["id"],
                BIOWEB_PROJECTS_ROOT="/mnt/storage/projects/.bioresearch-smoke",
                BIOWEB_TAIL_ORIGIN=origin,
                HOME=tmp,
                DOCKER_CONFIG=os.getenv("DOCKER_CONFIG", str(Path.home() / ".docker")),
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
                    "thread": thread,
                    "note": "Use short paragraphs.",
                },
            )
            assert resp.ok, resp.status
            page.reload()
            page.wait_for_load_state("networkidle")
            button("Account").click()
            button("Administration").click()
            button("Approve guidance").click()
            expect(
                page.get_by_text("Metagenomics · published", exact=True).first
            ).to_be_visible()
            button("Account").click()
            button("Private chat").click()
            page.get_by_label("Chat model").select_option("codex")
            expect(
                page.get_by_label("Include reviewed note", exact=False)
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
            button("Account").click()
            button("Administration").click()
            expect(page.locator("main")).to_contain_text("Example website feedback")
            expect(page.locator("main")).to_contain_text("Demo answer feedback")
            button("Home").click()
            page.locator(".choices button").first.click()
            page.locator('input[name="title"]').fill("Synthetic project")
            button("Continue to upload").click()
            page.locator("input[type=file]").set_input_files(
                {
                    "name": "never-send.csv",
                    "mimeType": "text/csv",
                    "buffer": b"never-send-column,other\n1,2\n2,3\n",
                }
            )
            button("Select Analysis").click()
            page.locator(".areaTile button").filter(has_text="Metagenomics").click()
            page.get_by_placeholder("Search cards or sources").fill("Summary table")
            page.locator(".studyCard").first.click()
            page.locator("select[name=fields]").select_option("never-send-column")
            expect(page.get_by_label("Task assistant")).to_have_value("codex")
            button("Continue to run").click()
            page.locator(".requestAction .primary").click()
            dialog = page.get_by_role("dialog")
            expect(dialog).to_contain_text("original Metagenomics thread")
            expect(button("Approve and send")).to_be_disabled()
            assert "never-send" not in dialog.inner_text()
            dialog.get_by_role("checkbox").check()
            button("Approve and send").click()
            expect(
                page.locator(".stage").get_by_text("completed", exact=True)
            ).to_be_visible(timeout=30000)
            expect(button("Helpful")).to_be_visible(timeout=240000)
            assert (
                "unavailable" not in page.locator("article p").last.inner_text().lower()
            )
            button("Manuscript").click()
            button("Generate Manuscript").click()
            expect(dialog).to_contain_text("1.5")
            assert "never-send" not in dialog.inner_text()
            dialog.get_by_role("checkbox").check()
            button("Approve and send").click()
            expect(page.locator(".stage .callout")).to_contain_text(
                "1.5", timeout=240000
            )
            with page.expect_download() as download:
                page.get_by_text("Download study draft with figures (.docx)").click()
            assert not download.value.failure()
            button("Account").click()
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
            button("Account").click()
            button("Private chat").click()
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
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        main(tmp)
