import agentql
import json
import re
import numpy as np
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright

# ——— Utilities ———

def clean_output(unit: str) -> str:
    return re.sub(r'[^A-Za-z0-9 ]', '', unit or '')

RE_STREET = re.compile(
    r'''
    ^(\d+)\s+
    ([A-Z]\w*(?:\s+[A-Z]\w*)*)\s+
    (\d+)\s+
    (STREET|ST)\.?
    ''',
    re.IGNORECASE | re.VERBOSE
)

def fix_ordinal_suffix(addr_street: str) -> str:
    def ordinal(n: str) -> str:
        n = int(n)
        if 10 <= n % 100 <= 20:
            suf = 'TH'
        else:
            suf = {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')
        return f'{n}{suf}'
    m = RE_STREET.match(addr_street.strip())
    if not m:
        return addr_street.upper()
    bldg, prefix, num, suffix = m.groups()
    return f'{bldg} {prefix.upper()} {ordinal(num)} {suffix.upper()}'.upper()

# Abbreviation to full form mapping
ABBR_MAP = {
    "w": "West",
    "e": "East",
    "n": "North",
    "s": "South",
    "st": "Street",
    "ave": "Avenue",
    "blvd": "Boulevard",
    "rd": "Road",
    "dr": "Drive",
    "ln": "Lane",
    "ter": "Terrace",
    "pl": "Place",
    "ct": "Court",
    "pkwy": "Parkway",
    "cir": "Circle",
    "sq": "Square",
    "hwy": "Highway",
    "trl": "Trail",
    "way": "Way",
}

# Compile a regex that matches whole-word abbreviations, case-insensitive
ABBR_REGEX = re.compile(r'\b(' + '|'.join(re.escape(k) for k in ABBR_MAP) + r')\b', flags=re.IGNORECASE)

def expand_abbreviations(text: str) -> str:
    def replacer(match):
        abbr = match.group(0).lower()
        return ABBR_MAP.get(abbr, match.group(0))
    return ABBR_REGEX.sub(replacer, text)

def make_seen_key(street, unit):
    return f"{street.strip().upper()}|{(unit or '').strip().upper()}"

# ——— Loaders ———
def load_seen(path):
    try:
        with open(path, "r") as f:
            return set(json.load(f))
    except FileNotFoundError:
        return set()

def load_existing_listings(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

# ——— Config ———
#BASE_URL = "https://www.elliman.com/rentals/upper-west-side-new-york-ny/locations=153804,105812,153801,322693/de-exclusive"
BASE_URL = "https://www.elliman.com/rentals/south-harlem-manhattan-ny/locations=153804,105812,153801/de-exclusive"
SEEN_IN_PATH = Path("Working scripts WOUT DUPLICATES/seen_keys_postCP.json")
LISTINGS_IN_PATH = Path("Working scripts WOUT DUPLICATES/cummulative_apartments_postCP.json")
#SEEN_IN_PATH = Path("Working scripts WOUT DUPLICATES/seen_keys_postDE.json")
#LISTINGS_IN_PATH = Path("Working scripts WOUT DUPLICATES/cummulative_apartments_postDE.json")
SEEN_OUT_PATH = Path("Working scripts WOUT DUPLICATES/seen_keys_postDE.json")
LISTINGS_OUT_PATH = Path("Working scripts WOUT DUPLICATES/cummulative_apartments_postDE.json")

STEP = 18  # listings per page

LISTING_OVERVIEW_QUERY = """
{
    listings[] {
        url
        building_address
        apartment_number
        price
        number_of_bedrooms(just the number, might be 'Studio')
    }
}
"""

DETAIL_QUERY = """
{
    title(address - just street number, street name, and apartment number if present)
    building_address(address - just street number, street name)
    unit_number
    area_name(under 'about the neighborhood')
    zip_code
    monthly_rent
    listed_by(Real State Company, if unavailable, person making the listing)
    bedrooms(just the number of bedrooms, can also be 'Studio', null if missing) 
    bathrooms(just the number of bedrooms, might have .5)
    sqft
    time_on_market
    fee('No Fee' if you see it, otherwise null)
    description
    amenities[]
    photos_carousel(all photos in the carousel)[]{ url }
}
"""

# ——— Initialize ———
seen = load_seen(SEEN_IN_PATH)
existing_listings = load_existing_listings(LISTINGS_IN_PATH)
new_listings = []

skip = 0
page_num = 1

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 800},
        locale="en-US"
    )
    context.set_extra_http_headers({
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.elliman.com/"
    })

    while True:
        url = BASE_URL if skip == 0 else f"{BASE_URL}/skip={skip}"
        print(f"🌐 Visiting page {page_num}")

        overview_page = agentql.wrap(context.new_page())
        overview_page.goto(url)
        overview_page.wait_for_timeout(np.random.randint(1000, 2000))
        overview_page.wait_for_page_ready_state()
        overview_page.mouse.wheel(0, np.random.randint(500, 1500))
        overview_page.mouse.move(np.random.randint(100, 300), np.random.randint(200, 400))


        results = overview_page.query_data(LISTING_OVERVIEW_QUERY)
        listings = results.get("listings", [])

        if not listings:
            print("🚫 No more listings found. Ending pagination.")
            break


        for listing in listings:
            overview_page.mouse.wheel(0, np.random.randint(500, 1500))
            overview_page.mouse.move(np.random.randint(100, 300), np.random.randint(200, 400))
            building = listing.get("building_address", "")
            unit = listing.get("apartment_number")
            price = listing.get("price")
            num_bedrooms = listing.get("number_of_bedrooms")


            if not building or not building[0].isdigit():
                continue

            try:
                bed_count = float(num_bedrooms) if str(num_bedrooms).isdigit() else 1
                if price / bed_count > 4000:
                    continue
            except:
                continue

            try:
                early_street = fix_ordinal_suffix(expand_abbreviations(building))
                early_unit = (str(unit) or "").strip().upper()
                early_key = make_seen_key(early_street, early_unit)

                if early_key in seen:
                    continue

                detail_page = agentql.wrap(context.new_page())
                detail_page.goto(listing["url"])
                detail_page.wait_for_timeout(1000)
                detail_page.wait_for_page_ready_state()
                detail_page.wait_for_timeout(np.random.randint(1000, 2000))
                detail_page.mouse.wheel(0, np.random.randint(500, 1500))

                detail = detail_page.query_data(DETAIL_QUERY)
                detail_page.close()

                if not detail:
                    continue

                title = detail.get("title")
                if not title:
                    continue

                true_street = clean_output(fix_ordinal_suffix(expand_abbreviations(detail.get("building_address", ""))))
                true_unit = clean_output(detail.get("unit_number"))
                true_key = make_seen_key(true_street, true_unit)

                if true_key in seen:
                    continue

                print(f"🌟 New listing detected: {true_street} #{true_unit or ''}")
                normalized = {
                    "source_url":   listing["url"],
                    "marketplace":  "Douglas Elliman",
                    "title":        title,
                    "addr_street":  true_street,
                    "addr_unit":    true_unit,
                    "addr_city":    "Manhattan",
                    "addr_state":   "New York",
                    "addr_zip":     detail.get("zip_code"),
                    "price":        detail.get("monthly_rent"),
                    "bedrooms":     detail.get("bedrooms"),
                    "bathrooms":    detail.get("bathrooms"),
                    "size_sqft":    detail.get("sqft"),
                    "photos_url":   [img["url"] for img in detail.get("photos_carousel", [])],
                    "listed_by":    detail.get("listed_by"),
                    "area_name":    (detail.get("area_name") or "").split(",")[0].strip(),
                    "description":  detail.get("description"),
                    "created_at":   datetime.today().date().isoformat(),
                    "amenities":    detail.get("amenities", []),
                }

                seen.add(true_key)
                new_listings.append(normalized)

            except Exception as e:
                print(f"❌ Failed to scrape listing at {listing.get('url')}: {e}")

        skip += STEP
        page_num += 1
        overview_page.close()

    context.close()
    browser.close()

# ——— Save results ———
combined = existing_listings + new_listings

print(f"✅ Added {len(new_listings)} new listings. Total now: {len(combined)}")
with open(LISTINGS_OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(combined, f, indent=2, ensure_ascii=False)

with open(SEEN_OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(list(seen), f, indent=2)

print(f"🧠 Updated seen keys with {len(seen)} total entries.")
