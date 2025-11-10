import sys
import os

# Add the project root to sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import json
from utils import expand_abbreviations, fix_ordinal_suffix, reorder_listing_fields

def trim_title(title: str) -> str:
    """
    Keep only the address and unit number (first two comma-separated parts) in the title.
    """
    parts = title.split(',')
    return ','.join(parts[:2]).strip() if len(parts) >= 2 else title.strip()

def unique_photos(photos):
    """
    Return a list of unique photo URLs, preserving order.
    """
    seen = set()
    unique = []
    for url in photos:
        if url not in seen:
            seen.add(url)
            unique.append(url)
    return unique

def normalize_corcoran():
    """
    Normalize Corcoran listings: filter, clean, and save to data/normalized/corcoran_normalized.json.
    """
    input_path = os.path.join('data', 'original', 'corcoran_original.json')
    output_dir = os.path.join('data', 'normalized')
    output_path = os.path.join(output_dir, 'corcoran_normalized.json')

    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)

    with open(input_path, 'r', encoding='utf-8') as f:
        listings = json.load(f)

    normalized = []
    for listing in listings:
        street = listing.get('addr_street', '')
        # Filter: must start with a number
        if not street or not street[0].isdigit():
            continue
        # Normalize title and addr_street
        trimmed_title = trim_title(listing['title'])
        listing['title'] = fix_ordinal_suffix(expand_abbreviations(trimmed_title))
        listing['addr_street'] = fix_ordinal_suffix(expand_abbreviations(street))
        # Ensure addr_unit exists
        if 'addr_unit' not in listing:
            listing['addr_unit'] = None
        # Ensure unique photo URLs
        if 'photos_url' in listing and isinstance(listing['photos_url'], list):
            listing['photos_url'] = unique_photos(listing['photos_url'])
        normalized.append(reorder_listing_fields(listing))

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(normalized, f, indent=2, ensure_ascii=False)

    print(f"Normalized {len(normalized)} Corcoran listings saved to {output_path}")

if __name__ == '__main__':
    normalize_corcoran() 