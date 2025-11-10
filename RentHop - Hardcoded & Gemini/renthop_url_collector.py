# renthop_url_collector.py
# Collects all listing URLs from RentHop search results (Phase 1). 

from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json
import os
import re

# Config: Set your RentHop search URL here (with {} for page number)
SEARCH_URL = "https://www.renthop.com/search?min_price=0&max_price=7000&bedrooms=0,1,2,3,4&bathrooms=0&areas=3rk3,3p7r,3r0i&page={}&sort=hopscore"
OUTPUT_PATH = os.path.join("data", "urls.json")
RAW_HTML_PATH = os.path.join("data", "raw_html", "renthop_listings.html")


def extract_listing_urls(html):
    """Extract listing URLs from search page HTML, filtering out vague addresses"""
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    
    # Find all listing containers
    listing_containers = soup.find_all("div", class_="search-listing")
    
    for container in listing_containers:
        listing_id = container.get("id", "").replace("listing-", "")
        if not listing_id:
            continue
            
        # Extract URL and title
        title_link = container.find("a", id=f"listing-{listing_id}-title")
        if not title_link:
            continue
            
        url = title_link.get("href", "")
        title = title_link.get_text(strip=True)
        
        # Skip if no URL or title
        if not url or not title:
            continue
            
        # Early filtering: Skip vague addresses that don't start with a number
        if not title[0].isdigit():
            continue
        
        urls.append(url)
    
    return urls


def main():
    all_urls = []
    page_num = 1
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        while True:
            page = browser.new_page()
            url = SEARCH_URL.format(page_num)
            # print(f"Fetching: {url}")
            page.goto(url)
            page.wait_for_timeout(2000)  # Wait for content to load
            html = page.content()
            # Optionally save the first page's HTML for reference
            if page_num == 1:
                with open(RAW_HTML_PATH, "w", encoding="utf-8") as f:
                    f.write(html)
                print(f"Saved HTML to {RAW_HTML_PATH}")
            urls = extract_listing_urls(html)
            print(f"Page {page_num}: Found {len(urls)} valid listings.")
            if not urls:
                print("No more listings found. Stopping pagination.")
                break
            all_urls.extend(urls)
            page_num += 1
            page.close()
        browser.close()

    # Remove duplicates while preserving order
    seen_urls = set()
    unique_urls = []
    for url in all_urls:
        if url not in seen_urls:
            unique_urls.append(url)
            seen_urls.add(url)

    print(f"Total unique listings found: {len(unique_urls)}")
    print(f"Filtered out {len(all_urls) - len(unique_urls)} duplicate URLs")

    # Save to data/urls.json
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(unique_urls, f, indent=2)
    print(f"Saved URLs to {OUTPUT_PATH}")


if __name__ == "__main__":
    main() 