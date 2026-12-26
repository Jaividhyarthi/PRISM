"""Optional actual-browser walkthrough: run a fresh demo server, then this script.
Install: pip install playwright; playwright install chromium.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
BASE=os.getenv("PRISM_TEST_URL","http://127.0.0.1:8765")
OUT=Path(os.getenv("PRISM_SCREENSHOTS","screenshots"));OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch()
    page=b.new_page(viewport={"width":1440,"height":960},device_scale_factor=1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(BASE);page.get_by_role("button",name="Administrator",exact=True).click()
    page.locator("#loginform button").click()
    page.get_by_role("heading",name="Accessibility overview").wait_for()
    page.screenshot(path=str(OUT/"overview.png"),full_page=True)
    page.locator("#heroOpen").click();page.get_by_role("heading",name="Measurement worksheet").wait_for()
    page.locator("#saveMeasures").click();page.get_by_role("heading",name="Evidence-linked screening").wait_for()
    page.screenshot(path=str(OUT/"findings.png"),full_page=True)
    page.locator("#compare").click();page.get_by_text("Route blocked / unverified",exact=False).first.wait_for()
    page.locator("#selectAll").click();page.get_by_text("Route available",exact=False).first.wait_for()
    page.locator("#iso").click();page.get_by_text("Route available",exact=False).first.wait_for()
    page.screenshot(path=str(OUT/"spatial-studio.png"),full_page=True)
    page.locator('[data-page="User administration"]').click();page.get_by_role("button",name="Manage",exact=True).first.wait_for()
    page.screenshot(path=str(OUT/"admin.png"),full_page=True)
    page.locator('[data-page="Reports"]').click()
    with page.expect_download() as dl:page.locator("#csv").click()
    print("CSV:",dl.value.suggested_filename)
    page.set_viewport_size({"width":390,"height":844});page.locator('[data-page="Overview"]').click()
    page.screenshot(path=str(OUT/"mobile.png"),full_page=True)
    assert not errors,errors
    b.close()
