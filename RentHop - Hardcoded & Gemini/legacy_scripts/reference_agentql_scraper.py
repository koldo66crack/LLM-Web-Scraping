import agentql
import json
import re
from pathlib import Path
from playwright.sync_api import sync_playwright
from datetime import datetime

# ——— Utilities ———
def remove_unit_number(address: str) -> str:
    return address.split('#')[0].strip()

def extract_unit_part(address: str) -> str:
    match = re.search(r"#\s*([A-Za-z0-9\-]+)", address)
    return match.group(1).strip().upper() if match else None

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
BASE_URL = "https://www.renthop.com/search?min_price=0&max_price=7000&bedrooms=0,1,2,3,4&bathrooms=0&areas=3rk3,3p7r,3r0i&page={}&sort=hopscore" # Full URL
#BASE_URL = "https://www.renthop.com/apartments-for-rent/morningside-heights-new-york-ny?min_price=0&max_price=100000&bathrooms=0&page={}&sort=hopscore"
SEEN_IN_PATH = Path("Working scripts WOUT DUPLICATES/seen_keys.json")
LISTINGS_IN_PATH = Path("Working scripts WOUT DUPLICATES/cummulative_apartments.json")

#BASE_URL = "https://www.renthop.com/apartments-for-rent/morningside-heights-new-york-ny?max_price=100000&page={}&sort=hopscore"
#SEEN_IN_PATH = Path("Working scripts WOUT DUPLICATES\seen_keys_postRH.json")
#LISTINGS_IN_PATH = Path("Working scripts WOUT DUPLICATES\cummulative_apartments_postRH.json")
SEEN_OUT_PATH = Path("Working scripts WOUT DUPLICATES\seen_keys_postRH.json")
LISTINGS_OUT_PATH = Path("Working scripts WOUT DUPLICATES\cummulative_apartments_postRH.json")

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
    area_name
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
page_num = 1

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)

    while True:

        overview_page = agentql.wrap(browser.new_page())
        print(f"🔄 Scraping overview page {page_num}")
        overview_page.goto(BASE_URL.format(page_num))
        overview_page.wait_for_timeout(2000)
        overview_page.wait_for_page_ready_state()

        results = overview_page.query_data(LISTING_OVERVIEW_QUERY)
        listings = results.get("listings", [])

        if not listings:
            print("🚫 No more listings found. Ending pagination.")
            break

        for listing in listings:
            building = listing.get("building_address", "")
            unit = str(listing.get("apartment_number"))
            price = listing.get("price")
            num_bedrooms = str(listing.get("number_of_bedrooms"))

            if not building or not building[0].isdigit():
                continue  # Skip vague addresses like "West 110th Street"

            try:
                bed_count = float(num_bedrooms) if num_bedrooms.isdigit() else 1
                if price / bed_count > 4000:
                    continue
            except:
                continue  # skip if price or bed count is malformed

            try:
                early_street = fix_ordinal_suffix(remove_unit_number(building))
                early_unit = (unit or "").strip().upper()
                early_key = make_seen_key(early_street, early_unit)

                if early_key in seen:
                    continue  # Already scraped, skip

                detail_page = agentql.wrap(browser.new_page())
                detail_page.goto(listing["url"])
                detail_page.wait_for_timeout(1000)
                detail_page.wait_for_page_ready_state()

                detail = detail_page.query_data(DETAIL_QUERY)
                detail_page.close()

                if not detail:
                    continue

                title = detail.get("title")
                if not title:
                    continue  # Skip broken listings

                true_street = clean_output(fix_ordinal_suffix(remove_unit_number(title)))
                true_unit = str(clean_output(extract_unit_part(title)))
                true_key = make_seen_key(true_street, true_unit)

                if true_key in seen:
                    continue  # Already added by other source, even if early check missed it

                print(f"🌟 New listing detected: {true_street} #{true_unit or ''}")
                normalized = {
                    "source_url":   listing["url"],
                    "marketplace":  "RentHop",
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
                    "amenities":  detail.get("amenities", []),
                }

                seen.add(true_key)
                new_listings.append(normalized)

            except Exception as e:
                print(f"❌ Failed to scrape listing at {listing.get('url')}: {e}")

        page_num += 1
        overview_page.close()
    browser.close()

# ——— Save results ———
combined = existing_listings + new_listings

print(f"✅ Added {len(new_listings)} new listings. Total now: {len(combined)}")
with open(LISTINGS_OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(combined, f, indent=2, ensure_ascii=False)
    
with open(SEEN_OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(list(seen), f, indent=2)

print(f"🧠 Updated seen keys with {len(seen)} total entries.")
