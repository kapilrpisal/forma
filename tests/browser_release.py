"""Optional Chrome release checks using synthetic inputs. Run from the repository root."""

import argparse
import json
import re
from pathlib import Path

from openpyxl import load_workbook
from playwright.sync_api import Frame, Page, sync_playwright

from src.ingestion import read_uploaded_dataset
from tests.test_supplier import MAPPING, supplier_book

p: Frame
page: Page


def see(txt):
    p.get_by_text(txt, exact=True).last.wait_for()


def wait(t):
    p.get_by_text(re.compile(re.escape(t))).filter(visible=True).first.wait_for()


def button(t):
    return p.get_by_role("button", name=re.compile(re.escape(t) + "$")).last


def click(t):
    button(t).click()


def nav(t):
    if (
        page.viewport_size
        and page.viewport_size["width"] < 700
        and not p.locator(".st-key-nav").is_visible()
    ):
        p.locator("[data-testid=stExpandSidebarButton]").click()
    p.locator(".st-key-nav").get_by_text(t, exact=True).click()
    p.locator("h1").filter(
        has_text={"Overview": "Quality overview", "Upload": "Upload a catalogue"}.get(
            t, t
        )
    ).wait_for()
    print("page", t)


def dl(t, n):
    with page.expect_download(timeout=35000) as dl:
        click(t)
    f = folder / n
    dl.value.save_as(f)
    print("download", n, f.stat().st_size)
    return f


def shot(n):
    page.wait_for_timeout(420)
    assert not p.locator("[data-testid=stException]").count()
    widths = p.evaluate("()=>[document.documentElement.scrollWidth,innerWidth]")
    assert widths[0] <= widths[1] + 2, widths
    page.screenshot(path=folder / (n + ".png"))


def start(width=1366):
    global p, page
    page = b.new_page(viewport={"width": width, "height": 768 if width > 600 else 844})
    page.set_default_timeout(18000 if cloud else 8500)
    page.on("pageerror", lambda e: print("browser error", str(e)[:150]))
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    if not cloud:
        page.wait_for_load_state("networkidle", timeout=45000)
    for _ in range(85 if cloud else 12):
        for p in page.frames:
            if p.get_by_text("Upload a catalogue", exact=True).count():
                see("Download sample CSV")
                assert p.locator("input[type=file]").count() == 1
                assert not p.locator(".metrics").count()
                print("Empty workspace", width)
                return
        page.wait_for_timeout(600)
    raise AssertionError("No empty upload page")


def add(f, i=0):
    p.locator("input[type=file]").nth(i).set_input_files(f)


def load():
    click("Load catalogue")
    see("Frequent issues")
    print(p.locator(".metrics").inner_text())


def sample():
    start()
    shot("upload")
    f = dl("Download sample CSV", "sample.csv")
    add(f)
    see("Match your columns")
    shot("mapping")
    load()
    see("8")
    see("6")
    shot("overview")
    nav("Quality Report")
    see("Scoring evidence")
    shot("quality")
    nav("Cleaning Studio")
    click("Preview changes")
    see("Apply changes")
    shot("preview")
    print(p.locator(".st-key-panel_before").inner_text())
    click("Apply changes")
    see("Transformation history")
    nav("Export")
    click("Prepare workbook")
    see("Download workbook")
    book = dl("Download workbook", "sample.xlsx")
    csv = dl("Current catalogue · CSV", "sample-clean.csv")
    raw = read_uploaded_dataset(f.read_bytes(), f.name)
    w = load_workbook(book)
    assert w.sheetnames[0] == "Cleaned Data" and len(w.sheetnames) == 11
    for out in (csv, book):
        d = read_uploaded_dataset(out.read_bytes(), out.name)
        assert list(d) == list(raw) and len(d) == 8 and d.iloc[0, 0] == "00017"
        assert (
            d.iloc[0, 1] == "Travel mug"
            and float(d.iloc[0, 4]) == 18.50
            and d.iloc[0, 5] == "CAD"
        )
        assert (
            d.iloc[2, 4] == "€24.95"
            and d.iloc[6, 4] == "12,50"
            and d.iloc[5, 4] is None
        )
        assert d.iloc[:, 8].tolist() == raw.iloc[:, 8].tolist()
    assert w["Original Uploaded"]["B2"].value == "  Travel mug  "
    assert w["Unresolved Findings"].max_row == 6
    assert w["Transformation Audit"].max_row == 16
    print(
        "Sample passed",
        len(w.sheetnames),
        w["Transformation Audit"].max_row - 1,
        "audit events",
    )
    shot("export")


def select(label, value):
    c = p.get_by_role("combobox", name=label, exact=True).last
    c.evaluate("e=>e.scrollIntoView({block:'center'})")
    page.wait_for_timeout(350)
    c.click()
    p.get_by_role("option", name=value, exact=True).last.click()
    page.wait_for_timeout(350)


def reuse(conf):
    p.get_by_text("Reuse mapping and rules · JSON", exact=True).click()
    add(conf, 1)


def multi():
    global page, p
    start()
    f = folder / "supplier.xlsx"
    f.write_bytes(supplier_book())
    add(f)
    wait("Add at least one data row")
    select("Worksheet", "Shipment")
    see("Match your columns")
    for label, val in [
        ("SKU / product ID", "Ref No"),
        ("Title / product name", "Display label"),
        ("Category", "Dept"),
        ("Price", "List"),
        ("Currency", "Denom"),
    ]:
        select(label, val)
    load()
    nav("Rules")
    select("Condition", "Compare numbers")
    see("Compare with")
    p.get_by_role("textbox", name="Rule name").fill("Check offers")
    select("Target column", "Offer")
    select("Compare with", "List")
    click("Save rule")
    wait("Rule saved.")
    shot("builder")
    conf = dl("Download configuration", "shipment.json")
    js = json.loads(conf.read_bytes())
    assert js["mapping"] == MAPPING, js
    assert js["rules"][-1]["columns"] == ["Offer", "List"], js
    nav("Export")
    issues = dl("Unresolved issues · CSV", "issues.csv")
    nav("Upload")
    add(f)
    select("Worksheet", "Shipment")
    see("Match your columns")
    reuse(conf)
    wait("Matched saved headers")
    load()
    nav("Export")
    new = dl("Unresolved issues · CSV", "restored.csv")
    assert new.read_bytes() == issues.read_bytes()
    print("Configuration round trip passed")
    nav("Cleaning Studio")
    click("Preview changes")
    see("Apply changes")
    click("Apply changes")
    see("Transformation history")
    nav("Review Queue")
    see("Record inspector")
    shot("review")
    q = p.get_by_role("textbox", name="Search findings")
    q.fill("USD 3")
    q.press("Enter")
    wait("Price currency conflicts")
    wait("Original  USD 3")
    p.get_by_role("textbox", name="Verified replacement").fill("7")
    click("Save correction")
    wait("Updated record 2")
    click("Undo last action")
    wait("Last action undone.")
    see("Record inspector")
    click("Reset to original")
    wait("Original values restored")
    click("Undo last action")
    wait("Last action undone.")
    nav("Data Explorer")
    see("Column profile")
    shot("explorer")
    nav("Export")
    click("Prepare workbook")
    see("Download workbook")
    book = dl("Download workbook", "full.xlsx")
    flat = dl("Current catalogue · XLSX", "cleaned.xlsx")
    csv = dl("Current catalogue · CSV", "cleaned.csv")
    for out in (book, flat, csv):
        d = read_uploaded_dataset(out.read_bytes(), out.name)
        assert list(d) == js["columns"] and len(d) == 3 and d.iloc[0, 0] == "00017"
        assert (
            d.iloc[0, 1] == "Lamp" and d.iloc[0, 4] == "CAD" and d.iloc[1, 2] == "USD 3"
        )
        assert d.iloc[1, 5] == "  Keep  "
        assert d.iloc[0, -1] == ("'" if out == csv else "") + "=literal"
    w = load_workbook(book)
    assert w["Cleaned Data"]["J2"].data_type == "s"
    assert w["Original Uploaded"]["B2"].value == "  Lamp  "
    assert w["Transformation Audit"].max_row >= 7
    print("Manual correction, undo, reset, re-undo, exact CSV and XLSX checks passed")
    nav("Upload")
    add(book)
    see("Match your columns")
    reuse(conf)
    wait("Matched saved headers")
    load()
    nav("Export")
    again = dl("Current catalogue · CSV", "after-restore.csv")
    assert again.read_bytes() == csv.read_bytes()
    nav("Upload")
    bad = folder / "bad.csv"
    bad.write_bytes(b"A,A\n1,2")
    add(bad)
    wait("Rename duplicate headers")
    click("Return to active catalogue")
    see("Frequent issues")
    nav("Upload")
    missing = folder / "changed.csv"
    missing.write_bytes(b"Ref No,Offer\n001,12")
    add(missing)
    see("Match your columns")
    reuse(conf)
    wait("Missing or renamed supplier columns")
    print("Missing columns detected")
    click("Return to active catalogue")
    see("Frequent issues")
    nav("Export")
    same = dl("Current catalogue · CSV", "preserved.csv")
    assert same.read_bytes() == csv.read_bytes()
    print("Invalid upload recovery passed")
    old = page, p
    start()
    nav("Review Queue")
    wait("Upload a supplier file and confirm")
    click("Upload catalogue")
    see("Download sample CSV")
    page.close()
    page, p = old
    assert (
        dl("Current catalogue · CSV", "still-there.csv").read_bytes()
        == csv.read_bytes()
    )
    click("Clear workspace")
    click("Clear and start over")
    see("Download sample CSV")
    p.locator(".st-key-nav").get_by_text("Overview", exact=True).click()
    wait("Upload a supplier file and confirm")
    print("Session isolation and clear passed")


def mobile():
    start(390)
    shot("mobile")
    add(dl("Download sample CSV", "mobile.csv"))
    see("Match your columns")
    shot("mobile-map")
    load()
    shot("mobile-overview")
    click("Edit rules")
    see("Add or edit a rule")
    shot("mobile-rules")
    click("Preview cleaning")
    click("Preview changes")
    see("Apply changes")
    shot("mobile-studio")
    click("Apply changes")
    see("Transformation history")
    click("Review queue")
    see("Record inspector")
    shot("mobile-review")
    click("Export results")
    see("Prepare workbook")
    shot("mobile-export")
    out = dl("Current catalogue · CSV", "mobile-clean.csv")
    assert read_uploaded_dataset(out.read_bytes(), out.name).iloc[0, 1] == "Travel mug"
    page.reload()
    page.wait_for_timeout(1000)
    wait("Upload a supplier file and confirm")
    print("Mobile passed")


def editor():
    start()
    add(
        {
            "name": "catalogue.csv",
            "mimeType": "text/csv",
            "buffer": b"SKU,Item Code,Size,Price\n00017,ABC,S,10\n00017,XYZ,M,20",
        }
    )
    wait("Multiple possible matches")
    assert not button("Load catalogue").count()
    select("SKU / product ID", "SKU")
    p.get_by_text("I confirm my choices, including skipped matches", exact=True).click()
    see("Start blank")
    p.get_by_text("Start blank", exact=True).click()
    load()
    wait("Score unavailable")
    nav("Rules")
    select("Condition", "Numeric range")
    p.get_by_role("textbox", name="Rule name").fill("Minimum list")
    select("Target column", "Price")
    p.get_by_label("Minimum", exact=True).first.fill("15")
    click("Save rule")
    wait("1 current violations")
    select("Choose a rule", "Minimum list")
    see("Remove rule")
    p.get_by_text("Enabled", exact=True).filter(visible=True).first.click()
    click("Save rule")
    wait("0 current violations")
    wait("Score unavailable")
    select("Choose a rule", "Minimum list")
    click("Remove rule")
    wait("Rule removed.")
    wait("No rules yet")
    for cond, txt in [
        ("Text length", "Maximum"),
        ("Expected type", "Expected type"),
        ("Unique key", "Key columns"),
        ("Required when", "Equals"),
        ("Allowed values", "Allowed values, one per line"),
        ("Text prefix", "Starts with"),
    ]:
        select("Condition", cond)
        wait(txt)
    print(
        "Ambiguity, blank rules, create, edit, disable, remove and form controls passed"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "scenario", choices=("sample", "multi", "editor", "mobile", "cloud")
    )
    scenario = parser.parse_args().scenario
    cloud = scenario == "cloud"
    url = "https://forma-data.streamlit.app/" if cloud else "http://127.0.0.1:8783/"
    folder = Path(".qa") / ("hosted" if cloud else "local-test")
    folder.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True)
        try:
            {
                "multi": multi,
                "editor": editor,
                "mobile": mobile,
                "sample": sample,
                "cloud": sample,
            }[scenario]()
        finally:
            b.close()
