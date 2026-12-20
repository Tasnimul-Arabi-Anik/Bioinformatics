"""Use only with scripts/browser-stack.sh and the disposable browser database."""

import secrets
import subprocess
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def run():
    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.set_default_timeout(10000)
        page.on("pageerror", lambda error: print("page error", error))
        page.on(
            "response",
            lambda r: print("HTTP", r.status, r.url) if r.status >= 400 else None,
        )
        page.goto("http://127.0.0.1:3110/")
        page.wait_for_load_state("networkidle")
        print(page.locator("body").inner_text()[:200])
        destination = Path(tempfile.mkdtemp(prefix="bioresearch-check-"))
        print("Screenshots", destination)

        def shot(name):
            page.screenshot(path=str(destination / (name + ".png")))

        def button(text):
            return page.get_by_role("button", name=text, exact=True).first

        def click(text):
            button(text).click()

        def field(name, text):
            page.locator('[name="' + name + '"]').first.fill(text)

        def tab(name):
            if name == "Administration":
                click("Account")
                click(name)
            elif name == "Reviewer Comments":
                click(name)
            else:
                page.locator(".steps button").filter(has_text=name).click()

        try:
            shot("login")
            passphrase = secrets.token_hex(16)
            code = subprocess.check_output(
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
            click("I have an invitation code")
            field("invitation", code)
            field("name", "Demo researcher")
            field("email", "browser" + secrets.token_hex(5) + "@example.org")
            field("password", passphrase)
            click("Create account")
            expect(page.locator("h1")).to_have_text("What would you like to do?")
            shot("home")
            page.locator(".choices button").first.click()
            field("title", "Survey of completed results")
            click("Continue to upload")
            expect(page.locator("h1")).to_have_text("Upload Data")
            shot("upload")
            page.locator("input[type=file]").set_input_files(
                {
                    "name": "example.csv",
                    "mimeType": "text/csv",
                    "buffer": b"value,group\n1,A\n2,A\n3,B\n4,B\n",
                }
            )
            expect(page.locator("tbody tr")).to_have_count(4)
            click("Select Analysis")
            shot("areas")
            page.locator(".areaTile button").filter(
                has_text="Statistics & Visualization"
            ).click()
            expect(page.locator(".studies")).to_be_visible()
            expect(page.locator(".studyCard")).to_have_count(3)
            shot("analysis")
            click("Next cards")
            click("Previous cards")
            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.locator(".studyCard")).to_have_count(1)
            shot("phone")
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            page.set_viewport_size({"width": 1440, "height": 960})
            expect(page.locator(".studyCard")).to_have_count(3)
            card = page.locator(".studyCard").filter(has_text="Summary table").first
            card.click()
            shot("plan")
            page.locator("select[name=fields]").select_option("value")
            click("Continue to run")
            expect(page.locator("h1")).to_have_text("Run Analysis")
            page.get_by_label("Ask Qwen", exact=False).uncheck()
            page.locator(".requestAction .primary").click()
            expect(
                page.locator("main").get_by_text("completed", exact=True)
            ).to_be_visible(timeout=30000)
            shot("completed")
            tab("Outputs & Figures")
            expect(page.locator("tbody")).to_contain_text("2.5")
            click("View figures")
            expect(page.locator("img")).to_be_visible()
            page.locator("img").evaluate("async el=>await el.decode()")
            shot("figure")
            page.get_by_text("Edit labels and collection").first.click()
            page.locator("select[name=collection]").select_option("manuscript")
            field("caption", "Mean and range")
            click("Save figure")
            expect(page.get_by_text("Mean and range", exact=True).first).to_be_visible()
            tab("Manuscript")
            expect(page.locator("main")).to_contain_text("Mean 2.5")
            expect(page.locator("article")).to_have_count(0)
            page.get_by_label("Abstract", exact=True).check()
            click("Generate Manuscript")
            expect(page.locator(".stage .callout")).to_contain_text(
                "2.5", timeout=420000
            )
            shot("manuscript")
            page.get_by_label("Edit Results").fill("The average was 2.5.")
            page.locator(".editor input[type=checkbox]").first.check()
            expect(page.locator(".editor")).to_contain_text("Saved · v")
            shot("editor")
            tab("Outputs & Figures")
            click("Interpret")
            click("Send question")
            expect(
                page.locator("article").last.get_by_text("Review in editor")
            ).to_be_visible(timeout=450000)
            page.locator("article").last.get_by_text("Review in editor").click()
            expect(page.locator(".editor .callout")).to_be_visible()
            assert "2.5" in page.locator(".editor .callout").inner_text()
            click("Accept draft")
            page.wait_for_timeout(1900)
            with page.expect_download() as result:
                page.get_by_text("Publication ZIP").click()
            assert not result.value.failure()
            page.reload()
            page.wait_for_load_state("networkidle")
            tab("Manuscript")
            assert len(page.get_by_label("Edit Results").input_value()) > 30
            tab("Upload Data")
            page.locator("input[type=file]").set_input_files(
                [
                    {
                        "name": "one.fa",
                        "mimeType": "text/plain",
                        "buffer": b">one\nNNNN\n",
                    },
                    {
                        "name": "two.fa",
                        "mimeType": "text/plain",
                        "buffer": b">other\nNN\n>more\nNNN\n",
                    },
                ]
            )
            expect(page.get_by_text("2 files checked")).to_be_visible()
            click("Select Analysis")
            page.locator(".areaTile button").filter(
                has_text="Comparative Genomics"
            ).click()
            page.locator(".studyCard").filter(has_text="Compare file summaries").click()
            click("Continue to run")
            page.get_by_label("Ask Qwen", exact=False).uncheck()
            page.locator(".requestAction .primary").click()
            expect(
                page.locator("main").get_by_text("completed", exact=True)
            ).to_have_count(1, timeout=30000)
            page.locator("main").get_by_role(
                "button", name="Outputs", exact=True
            ).last.click()
            expect(page.locator("tbody")).to_contain_text("2.5")
            click("Home")
            page.locator(".choices button").last.click()
            page.locator(".taskList .line").first.click()
            expect(page.locator("h1")).to_have_text("Outputs & Figures")
            tab("Reviewer Comments")
            field("submission", "Example")
            field("reviewer", "R1")
            field("original", "Explain differences in counts")
            page.locator("select[name=run]").select_option(index=1)
            click("Add comment")
            page.get_by_text("Example · Round 1", exact=False).first.click()
            click("Plan follow-up from comment")
            expect(
                page.get_by_label("Additional reporting instructions")
            ).to_have_value("Explain differences in counts")
            shot("follow-up")
            tab("Upload Data")
            # Cross the single-request limit without saving fixture files in Git.
            large = destination / "large.fa"
            with large.open("wb") as handle:
                handle.write(b">example\n")
                for _ in range(34):
                    handle.write(b"N" * 1024**2 + b"\n")
            page.locator("input[type=file]").set_input_files(str(large))
            expect(page.get_by_text("1 file checked", exact=True)).to_be_visible(
                timeout=60000
            )
            expect(page.get_by_text("35,651,584", exact=True)).to_have_count(2)
            large.unlink()

            tab("Administration")
            expect(page.locator("main")).to_contain_text("Publication registry (19)")
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload()
            page.wait_for_load_state("networkidle")
            shot("mobile")
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            click("Account")
            click("Sign out")
            expect(page.locator("h1")).to_have_text("Welcome back")
            print("Browser flow passed")
        except Exception:
            shot("failure")
            print(page.locator("[role=alert]").all_text_contents())
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    run()
