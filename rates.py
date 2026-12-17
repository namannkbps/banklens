"""Live risk-free rates from the Reserve Bank of India's home page.

The RBI shows the latest Treasury bill cut-off yields (from the last weekly auction) and Government
security yields. The 91-day T-bill is the usual risk-free rate for Sharpe ratios. If the RBI site
cannot be reached, the last rates fetched are used, then a saved copy.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

URL = "https://www.rbi.org.in/"
SAVED = Path(__file__).parent / "data" / "rates_snapshot.json"
DEFAULT = "91-day T-bill"


def _clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", text, flags=re.S))).strip()


def parse(page):
    """{name: yield in %} for the T-bills and government bonds, plus the date the bond yields are 'as on'."""
    start = page.find("Government Securities Market")
    if start < 0:
        raise ValueError("RBI page has no rates box")
    box = page[start:start + 6000]
    rates = {}
    for name, value in re.findall(r"<th>(.*?)</th>\s*<td>(.*?)</td>", box, flags=re.S):
        name, value = _clean(name), _clean(value)
        number = re.search(r"(\d+\.\d+)\s*%", value)
        if not number:
            continue
        bill = re.match(r"(\d+) day T-bills", name)
        bond = re.match(r"[\d.]+% GS (\d{4})", name)
        if bill:
            rates[f"{bill.group(1)}-day T-bill"] = float(number.group(1))
        elif bond:
            rates[f"Govt bond to {bond.group(1)}"] = float(number.group(1))
    when = re.search(r"as on\s*(?:<!--.*?-->)?\s*([A-Z][a-z]+ \d{1,2}, \d{4})", box, flags=re.S)
    if DEFAULT not in rates or not 0 < rates[DEFAULT] < 25:
        raise ValueError("RBI page has no 91-day T-bill rate")
    return {"rates": rates, "as_on": when.group(1) if when else "", "fetched": date.today().isoformat()}


def download():
    import requests

    page = requests.get(URL, headers={"User-Agent": "Mozilla/5.0 (BankLens student project)"}, timeout=15).text
    found = parse(page)
    try:  # keep a copy for offline use; fine if the folder is read-only
        SAVED.write_text(json.dumps(found, indent=1))
    except OSError:
        pass
    return found


def load_saved():
    return json.loads(SAVED.read_text())


if __name__ == "__main__":
    print(download())
