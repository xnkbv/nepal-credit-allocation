import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SEARCH_URL = "https://www.nrb.org.np/"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip, deflate"}
RAW_DIR = Path("data/raw/nrb")

# Fiscal year (AD) -> how that year is written at the end of NRB's link
# (the 2013/14 report uses the Nepali year 2070/71)
EDITIONS = {
    "2013/14": "2070-71",
    "2016/17": "2016-17",
    "2019/20": "2019-20",
    "2022/23": "2022-23",
}

# What NRB's server says the file is -> the file extension to save it with
FILE_TYPES = {
    "application/vnd.ms-excel": ".xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}


def get(url, params=None, tries=4):
    """Download a URL, waiting and retrying if NRB's server drops the connection."""
    for attempt in range(1, tries + 1):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=90)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            print(f"   attempt {attempt} failed ({type(error).__name__}), waiting 5 s...")
            time.sleep(5)
    raise RuntimeError(f"Could not download {url}")


def find_tables_link(fy_ad, year_in_url):
    """Search NRB for the 'Tables' report of one fiscal year and return its link."""
    response = get(SEARCH_URL, params={"s": f"Annual Data of {fy_ad}"})
    soup = BeautifulSoup(response.text, "html.parser")
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/red/" in href and "tables" in href.lower() and href.rstrip("/").endswith(year_in_url):
            return href
    return None


RAW_DIR.mkdir(parents=True, exist_ok=True)

for fy_ad, year_in_url in EDITIONS.items():
    print(f"\nFY {fy_ad}")
    name = "nrb_cmefs_tables_annual_" + fy_ad.replace("/", "-")

    # Skip years we already have, so re-running the script is safe
    existing = list(RAW_DIR.glob(name + ".*"))
    if existing:
        print("   already downloaded:", existing[0].name)
        continue

    link = find_tables_link(fy_ad, year_in_url)
    if link is None:
        print("   no Tables link found, check the NRB site by hand")
        continue
    print("   found:", link)

    # Opening the report link downloads the Excel file directly
    response = get(link)
    content_type = response.headers.get("content-type", "").split(";")[0]
    extension = FILE_TYPES.get(content_type)
    if extension is None:
        print("   not an Excel file, got:", content_type)
        continue

    path = RAW_DIR / (name + extension)
    path.write_bytes(response.content)
    print(f"   saved {path} ({len(response.content) / 1_000_000:.1f} MB)")
    time.sleep(3)                      # pause between downloads to go easy on NRB's server

print("\nFiles now in", RAW_DIR)
for file in sorted(RAW_DIR.iterdir()):
    print("  ", file.name)