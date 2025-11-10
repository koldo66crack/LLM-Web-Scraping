# renthop_detail_scraper.py
# Scrapes detailed information from each RentHop listing URL (Phase 2). 

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json
import os
import re
from renthop_schema import RentHopListing

# Load URLs to scrape
URLS_PATH = os.path.join("data", "urls.json")
OUTPUT_PATH = os.path.join("data", "listings.json")
RAW_HTML_DIR = os.path.join("data", "raw_html")


def extract_main_info_block(soup):
    # Find the first span with the price, then get its parent div
    price_span = soup.find('span', class_='listing-details-price')
    if price_span:
        # Print ancestors and their children
        ancestor = price_span
        for i in range(5):
            ancestor = ancestor.parent
            print(f"Ancestor level {i+1}: tag={ancestor.name}, class={ancestor.get('class')}", flush=True)
            for idx, child in enumerate(ancestor.find_all(recursive=False)):
                print(f"  Child {idx}: tag={child.name}, class={child.get('class')}", flush=True)
                print(child.prettify()[:500], flush=True)  # Print first 500 chars for brevity
        info_block = price_span.find_parent('div')
        print("Found info_block via price_span:", info_block, flush=True)
        return info_block
    print("Could not find info_block via price_span", flush=True)
    return None


def extract_listing_details(soup):
    info_block = extract_main_info_block(soup)
    print('info_block:', info_block, flush=True)
    if not info_block:
        print('Main info block not found! Printing soup h1 and some context...')
        h1 = soup.find('h1', class_='font-size-16')
        print('h1:', h1)
        print('Soup title:', soup.title)
        # Optionally print a larger chunk of HTML for context
        print(soup.prettify()[:2000])
        raise ValueError("Main info block not found")

    # Title, address, unit
    h1 = info_block.find('h1', class_='font-size-16')
    title = h1.get_text(strip=True) if h1 else None
    address = h1.find('a').get_text(strip=True) if h1 and h1.find('a') else None
    unit_number = None
    if h1:
        match = re.search(r'#\s*([\w\-]+)', h1.get_text())
        if match:
            unit_number = match.group(1)

    # Zip code
    zip_code = None
    zip_div = info_block.find('div', class_='overflow-ellipsis')
    if zip_div:
        match = re.search(r'(\d{5})', zip_div.get_text())
        if match:
            zip_code = match.group(1)

    # Monthly rent
    price_span = info_block.find('span', class_='listing-details-price')
    monthly_rent = None
    if price_span:
        price_text = price_span.get_text(strip=True).replace('$', '').replace(',', '')
        try:
            monthly_rent = float(price_text)
        except Exception:
            monthly_rent = None

    # Listed by
    listed_by = []
    listed_by_div = info_block.find('div', class_='font-size-9 d-block d-lg-none')
    if listed_by_div:
        # e.g., 'Listing by <a>Agent</a>, Company'
        agent = listed_by_div.find('a')
        company = listed_by_div.get_text().split(',')[-1].strip() if ',' in listed_by_div.get_text() else None
        if agent:
            listed_by.append(agent.get_text(strip=True))
        if company:
            listed_by.append(company)

    # Bedrooms, bathrooms
    bedrooms = None
    bathrooms = None
    bed_img = info_block.find('img', alt='bedrooms')
    print('bed_img:', bed_img)
    if bed_img:
        bed_div = bed_img.find_next_sibling('div')
        print('bed_div:', bed_div)
        if bed_div:
            bedrooms = bed_div.get_text(strip=True)
    bath_img = info_block.find('img', alt='bathrooms')
    print('bath_img:', bath_img)
    if bath_img:
        bath_div = bath_img.find_next_sibling('div')
        print('bath_div:', bath_div)
        if bath_div:
            bathrooms = bath_div.get_text(strip=True)

    # Sqft (robust extraction)
    sqft = None
    sqft_img = info_block.find('img', alt='square feet')
    print('sqft_img:', sqft_img)
    if sqft_img:
        sqft_div = sqft_img.find_next_sibling('div')
        print('sqft_div:', sqft_div)
        if sqft_div:
            match = re.search(r'(\d{3,5})', sqft_div.get_text())
            if match:
                sqft = float(match.group(1))
    print('info_block HTML:', info_block.prettify() if info_block else 'None')

    # Description
    description = None
    desc_header = soup.find('div', class_='b font-size-12', string=lambda s: s and 'DESCRIPTION' in s)
    if desc_header:
        desc_div = desc_header.find_next_sibling('div', class_='font-size-9')
        if desc_div:
            description = desc_div.get_text(separator=' ', strip=True)

    # Amenities
    amenities = []
    amenities_header = soup.find('div', class_='b font-size-12', string=lambda s: s and 'AMENITIES' in s)
    if amenities_header:
        amenities_div = amenities_header.find_next_sibling('div')
        if amenities_div:
            amenities = [div.get_text(strip=True) for div in amenities_div.find_all('div', class_='col-6 mt-2')]

    # Listing photos
    photos = []
    for img in soup.select('#photo-carousel .carousel-item-photo'):
        if img.has_attr('src'):
            photos.append(img['src'])

    # Time on market
    time_on_market = None
    time_div = info_block.find('div', class_='font-size-9', style=lambda s: s and 'margin-top: 5px' in s)
    if time_div:
        time_on_market = time_div.get_text(strip=True)

    # Area name
    area_name = ''
    # Try to extract area name from breadcrumbs or a relevant div
    breadcrumb = soup.find('ol', class_='breadcrumb')
    if breadcrumb:
        crumbs = breadcrumb.find_all('li')
        if len(crumbs) > 2:
            area_name = crumbs[2].get_text(strip=True)

    # Build the dataclass (fallback to None for missing fields)
    listing = RentHopListing(
        title=title or '',
        building_address=address or '',
        unit_number=unit_number or '',
        area_name=area_name or '',
        zip_code=zip_code or '',
        monthly_rent=monthly_rent or 0.0,
        bedrooms=bedrooms or '',
        bathrooms=bathrooms or '',
        sqft=sqft if sqft is not None else 0.0,
        description=description or '',
        time_on_market=time_on_market or '',
        listed_by=listed_by,
        amenities=amenities,
        listing_photos=photos
    )
    return listing


def main():
    with open(URLS_PATH, 'r') as f:
        urls = json.load(f)
    listings = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        for url in urls:
            print(f"Scraping: {url}")
            page = browser.new_page()
            page.goto(url, timeout=60000)
            page.wait_for_timeout(2000)  # Wait 2 seconds for the page to load
            html = page.content()
            # Save raw HTML
            listing_id = url.rstrip('/').split('/')[-1]
            raw_path = os.path.join(RAW_HTML_DIR, f"{listing_id}.html")
            with open(raw_path, 'w', encoding='utf-8') as f:
                f.write(html)
            soup = BeautifulSoup(html, 'html.parser')
            try:
                print("About to extract details for:", url, flush=True)
                listing = extract_listing_details(soup)
                print("Extracted details for:", url, flush=True)
                listings.append(listing.__dict__)
            except Exception as e:
                print(f"Failed to scrape {url}: {e}")
            page.close()

            break #for testing
        browser.close()
    # Save all listings
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(listings, f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main() 