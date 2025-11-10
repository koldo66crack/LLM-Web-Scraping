import sys
import os
import re

# Add the project root to sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import json
from utils import expand_abbreviations, fix_ordinal_suffix, reorder_listing_fields

def extract_unit_from_address(addr_street: str):
    """
    Extract unit number from a normalized addr_street and return (building_address, unit_number).
    Only looks for canonical street suffixes (e.g., STREET, AVENUE, BOULEVARD, etc.).
    """
    # Canonical street suffixes (after normalization)
    street_suffixes = ['STREET', 'AVENUE', 'BOULEVARD', 'ROAD', 'DRIVE', 'LANE', 'TERRACE', 'PLACE', 'COURT', 'PARKWAY', 'CIRCLE', 'SQUARE', 'HIGHWAY', 'TRAIL', 'WAY']
    pattern = r'^(.+?)\s+(' + '|'.join(street_suffixes) + r')\s+(.+)$'
    match = re.match(pattern, addr_street, re.IGNORECASE)
    if match:
        building_part = match.group(1) + ' ' + match.group(2)
        unit_part = match.group(3).strip()
        return building_part, unit_part
    else:
        return addr_street, None

def normalize_douglas_elliman():
    """
    Normalize Douglas Elliman listings: filter, clean, and save to data/normalized/douglas_elliman_normalized.json.
    """
    input_path = os.path.join('data', 'original', 'douglas_elliman_original.json')
    output_dir = os.path.join('data', 'normalized')
    output_path = os.path.join(output_dir, 'douglas_elliman_normalized.json')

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
        # Normalize addr_street first
        normalized_street = fix_ordinal_suffix(expand_abbreviations(street))
        # Extract unit number from normalized addr_street
        building_address, unit_number = extract_unit_from_address(normalized_street)
        # Normalize title (optional: you may want to do the same for title)
        listing['title'] = fix_ordinal_suffix(expand_abbreviations(listing['title']))
        listing['addr_street'] = building_address
        listing['addr_unit'] = unit_number
        normalized.append(reorder_listing_fields(listing))

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(normalized, f, indent=2, ensure_ascii=False)

    print(f"Normalized {len(normalized)} Douglas Elliman listings saved to {output_path}")

if __name__ == '__main__':
    normalize_douglas_elliman() 