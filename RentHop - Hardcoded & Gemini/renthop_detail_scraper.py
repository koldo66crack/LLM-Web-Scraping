"""
renthop_detail_scraper.py
Phase 2: Loads each RentHop listing, extracts the relevant HTML snippet, calls Gemini LLM, and saves structured results.
"""

import os
import json
import time
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from llm_utils import extract_with_gemini

URLS_PATH = os.path.join("data", "urls.json")
OUTPUT_PATH = os.path.join("data", "listings.json")
SEEN_KEYS_PATH = os.path.join("data", "seen_keys.json")
RAW_HTML_DIR = os.path.join("data", "raw_html")
PROMPT_PATH = os.path.join("prompts", "renthop_detail_prompt.txt")


def make_seen_key(building_address, unit_number):
    """Create a unique key for deduplication using Gemini's clean fields"""
    return f"{building_address.strip().upper()}|{unit_number}"

def load_seen_keys(path):
    """Load existing seen keys"""
    try:
        with open(path, "r") as f:
            return set(json.load(f))
    except FileNotFoundError:
        return set()

def load_existing_listings(path):
    """Load existing listings"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def extract_relevant_snippet(html: str) -> str:
    """Extract only the essential parts for faster LLM processing while keeping full photo carousel"""
    
    soup = BeautifulSoup(html, "html.parser")
    main_block = soup.find("div", id="details-block")
    
    if not main_block:
        return ""
    
    # Convert to string and use simple text replacement to remove large sections
    html_str = str(main_block)
    
    # Remove large sections that aren't essential for the core listing data
    sections_to_remove = [
        'id="nearby-transit"', 'id="nearby-schools"', 'id="similar-nearby-listings"',
        'id="popular-homes-for-sale"', 'id="listing-details-report"'
    ]
    
    # Simple approach: find and remove entire sections
    for section_id in sections_to_remove:
        # Find the start of the section
        start_marker = f'<div {section_id}'
        start_idx = html_str.find(start_marker)
        if start_idx != -1:
            # Find the closing div for this section
            # Count opening and closing divs to find the right closing tag
            div_count = 0
            end_idx = start_idx
            for i in range(start_idx, len(html_str)):
                if html_str[i:i+4] == '<div':
                    div_count += 1
                elif html_str[i:i+5] == '</div':
                    div_count -= 1
                    if div_count == 0:
                        end_idx = i + 5
                        break
            
            if end_idx > start_idx:
                html_str = html_str[:start_idx] + html_str[end_idx:]
    
    # Remove area description sections
    while 'class="inline-area-profile"' in html_str:
        start_marker = 'class="inline-area-profile"'
        start_idx = html_str.find(start_marker)
        if start_idx != -1:
            # Find the opening div
            div_start = html_str.rfind('<div', 0, start_idx)
            if div_start != -1:
                # Find the closing div
                div_count = 0
                end_idx = div_start
                for i in range(div_start, len(html_str)):
                    if html_str[i:i+4] == '<div':
                        div_count += 1
                    elif html_str[i:i+5] == '</div':
                        div_count -= 1
                        if div_count == 0:
                            end_idx = i + 5
                            break
                
                if end_idx > div_start:
                    html_str = html_str[:div_start] + html_str[end_idx:]
    
    return html_str


def main():
    # Load existing data
    seen_keys = load_seen_keys(SEEN_KEYS_PATH)
    existing_listings = load_existing_listings(OUTPUT_PATH)
    new_listings = []
    
    with open(URLS_PATH, 'r') as f:
        urls = json.load(f)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        for url in urls:
            # print(f"Scraping: {url}")
            page = browser.new_page()
            
            # Retry logic for page loading
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    page.goto(url, timeout=60000)
                    page.wait_for_timeout(1000)
                    html = page.content()
                    break  # Success, exit retry loop
                except Exception as e:
                    print(f"Attempt {attempt + 1} failed: {e}")
                    if attempt < max_retries - 1:
                        wait_time = (2 ** attempt) * 5  # Exponential backoff: 5s, 10s, 20s
                        print(f"Retrying in {wait_time} seconds...")
                        time.sleep(wait_time)
                        page.close()
                        page = browser.new_page()
                    else:
                        print(f"Failed to load {url} after {max_retries} attempts. Skipping.")
                        page.close()
                        continue
            
            # Extract the main info block (details-block)
            soup = BeautifulSoup(html, "html.parser")
            main_info_block = soup.find("div", id="details-block")
            if main_info_block is None:
                print(f"[ERROR] Could not find <div id='details-block'> for {url}. Skipping.")
                page.close()
                continue
            
            # Extract and clean the relevant snippet
            snippet = extract_relevant_snippet(html)
            # Call Gemini LLM
            result = extract_with_gemini(snippet, PROMPT_PATH)
            
            # Check for errors in result
            if "error" in result:
                print(f"Error extracting data: {result['error']}")
                page.close()
                continue
            
            # Create seen key for deduplication using Gemini's clean fields
            building_address = result.get("building_address", "")
            unit_number = result.get("unit_number", "")
            
            # Check if building address starts with a number (filter out vague addresses)
            if not building_address or not building_address[0].isdigit():
                # print(f"Skipping vague address: {building_address}")
                page.close()
                continue
            
            true_key = make_seen_key(building_address, unit_number)
                
            if true_key in seen_keys:
                print(f"Already seen: {building_address} #{unit_number}")
                page.close()
                continue
            
            print(f"🌟 New listing detected: {building_address} #{unit_number}")
            seen_keys.add(true_key)
            # Add the source URL to the result
            result["source_url"] = url
            new_listings.append(result)
            
            page.close() 
            #break  # Uncomment for testing single listing
        browser.close()
    
    # Combine existing and new listings
    combined_listings = existing_listings + new_listings
    
    # Save all listings
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(combined_listings, f, indent=2, ensure_ascii=False)
    
    # Save seen keys
    with open(SEEN_KEYS_PATH, 'w', encoding='utf-8') as f:
        json.dump(list(seen_keys), f, indent=2)
    
    print(f"Added {len(new_listings)} new listings. Total now: {len(combined_listings)}")
    print(f"Updated seen keys with {len(seen_keys)} total entries.")

if __name__ == "__main__":
    main()
