#!/usr/bin/env python3
"""
Complete pipeline: Normalize → Combine → Deduplicate
This script runs all normalizers, then combines and deduplicates the results.
"""

import os
import json
import sys
import traceback
from typing import List, Dict
from utils import make_seen_key

# Add the project root to sys.path
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

DATA_DIR = 'data/normalized'  # Changed to use normalized data
OUTPUT_FILE = 'listings.json'

# Platform priority for deduplication (first = highest priority)
PLATFORM_PRIORITY = [
    ('Compass', 'compass_normalizer'),
    ('Corcoran', 'corcoran_normalizer'),
    ('Douglas Elliman', 'douglas_elliman_normalizer'),
    ('Real NY', 'real_ny_normalizer'),
    ('HotPads', 'hotpads_normalizer'),
]

def run_normalizers():
    """
    Run all available normalizers to create normalized data files.
    """
    print("Step 1: Running normalizers...")
    print("=" * 50)
    
    normalizers = PLATFORM_PRIORITY
    
    successful = 0
    failed = 0
    
    for platform_name, module_name in normalizers:
        try:
            print(f"\nProcessing {platform_name}...")
            
            # Import the normalizer module
            module = __import__(f'normalizers.{module_name}', fromlist=['normalize_compass', 'normalize_corcoran', 'normalize_douglas_elliman', 'normalize_hotpads', 'normalize_real_ny'])
            
            # Get the normalize function
            if platform_name == 'Compass':
                normalize_func = module.normalize_compass
            elif platform_name == 'Corcoran':
                normalize_func = module.normalize_corcoran
            elif platform_name == 'Douglas Elliman':
                normalize_func = module.normalize_douglas_elliman
            elif platform_name == 'HotPads':
                normalize_func = module.normalize_hotpads
            elif platform_name == 'Real NY':
                normalize_func = module.normalize_real_ny
            else:
                print(f"  ⚠️  Unknown platform: {platform_name}")
                failed += 1
                continue
            
            # Run the normalizer
            normalize_func()
            print(f"  ✅ {platform_name} completed successfully")
            successful += 1
            
        except FileNotFoundError as e:
            print(f"  ❌ {platform_name} failed: Input file not found")
            print(f"     Error: {e}")
            failed += 1
        except Exception as e:
            print(f"  ❌ {platform_name} failed: {e}")
            print(f"     Traceback: {traceback.format_exc()}")
            failed += 1
    
    print(f"\nNormalization complete: ✅ {successful}, ❌ {failed}")
    return failed == 0

def load_json_files(data_dir: str) -> List[Dict]:
    """Load all JSON files from the normalized data directory."""
    listings = []
    if not os.path.exists(data_dir):
        print(f"❌ Normalized data directory not found: {data_dir}")
        print("   Run normalizers first or check the data/normalized/ directory.")
        return listings
    
    for filename in os.listdir(data_dir):
        if filename.endswith('.json'):
            filepath = os.path.join(data_dir, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    listings.extend(data)
                print(f"  📄 Loaded {len(data)} listings from {filename}")
            except Exception as e:
                print(f"  ❌ Error loading {filename}: {e}")
    
    return listings

def enrich_with_coordinates(existing_listing: Dict, new_listing: Dict) -> Dict:
    """
    Add missing lat/lon coordinates from new_listing to existing_listing if they're missing.
    """
    enriched = existing_listing.copy()
    
    # Check if existing listing is missing coordinates
    if not existing_listing.get('addr_lat') and new_listing.get('addr_lat'):
        enriched['addr_lat'] = new_listing['addr_lat']
    
    if not existing_listing.get('addr_lon') and new_listing.get('addr_lon'):
        enriched['addr_lon'] = new_listing['addr_lon']
    
    return enriched

def process_listings_in_priority_order() -> List[Dict]:
    """
    Process listings in priority order with cumulative deduplication.
    Returns the final combined and deduplicated listings.
    """
    print(f"\nStep 3: Processing listings in priority order...")
    
    cumulative_listings = []
    seen_keys = set()
    key_to_index = {}  # O(1) lookup mapping from key to index in cumulative_listings
    
    # Process each platform in priority order
    for platform_name, module_name in PLATFORM_PRIORITY:
        try:
            # Load normalized data for this platform
            normalized_file = f"data/normalized/{platform_name.lower().replace(' ', '_')}_normalized.json"
            
            if not os.path.exists(normalized_file):
                print(f"  ⚠️  Skipping {platform_name}: {normalized_file} not found")
                continue
            
            with open(normalized_file, 'r', encoding='utf-8') as f:
                platform_listings = json.load(f)
            
            print(f"  📄 Processing {platform_name}: {len(platform_listings)} listings")
            
            new_listings = 0
            enriched_listings = 0
            
            for listing in platform_listings:
                street = listing.get('addr_street', '')
                unit = listing.get('addr_unit', '')
                key = make_seen_key(street, unit)
                
                # Set on_streeteasy field based on platform
                if platform_name == 'HotPads':
                    listing['on_streeteasy'] = True
                else:
                    listing['on_streeteasy'] = False
                
                if key not in seen_keys:
                    # New listing - add it
                    cumulative_listings.append(listing)
                    seen_keys.add(key)
                    key_to_index[key] = len(cumulative_listings) - 1
                    new_listings += 1
                else:
                    # Duplicate found - enrich existing listing with coordinates if missing
                    existing_index = key_to_index[key]
                    existing = cumulative_listings[existing_index]
                    
                    enriched = enrich_with_coordinates(existing, listing)
                    
                    # Update on_streeteasy field if this is a HotPads listing
                    if platform_name == 'HotPads':
                        enriched['on_streeteasy'] = True
                    
                    if enriched != existing:
                        cumulative_listings[existing_index] = enriched
                        enriched_listings += 1
            
            print(f"    ✅ Added {new_listings} new listings, enriched {enriched_listings} existing")
            
        except Exception as e:
            print(f"  ❌ Error processing {platform_name}: {e}")
            continue
    
    print(f"  📊 Final count: {len(cumulative_listings)} unique listings")
    
    # Save seen_keys for future reference
    with open('seen_keys.json', 'w', encoding='utf-8') as f:
        json.dump(list(seen_keys), f, indent=2, ensure_ascii=False)
    print(f"  💾 Saved {len(seen_keys)} seen keys to seen_keys.json")
    
    return cumulative_listings

def main():
    """
    Main pipeline: Normalize → Combine → Deduplicate
    """
    print("🏠 Real Estate Data Pipeline")
    print("=" * 50)
    
    # Step 1: Run normalizers
    if not run_normalizers():
        print("\n❌ Normalization failed. Stopping pipeline.")
        return False
    
    # Step 2: Load and combine normalized data
    print(f"\nStep 2: Loading normalized data from {DATA_DIR}...")
    listings = load_json_files(DATA_DIR)
    
    if not listings:
        print("❌ No listings found. Check if normalizers created output files.")
        return False
    
    print(f"  📊 Total listings loaded: {len(listings)}")
    
    # Step 3: Process in priority order and deduplicate
    unique_listings = process_listings_in_priority_order()
    
    # Step 4: Save combined and deduplicated results
    print(f"\nStep 4: Saving {len(unique_listings)} listings to {OUTPUT_FILE}...")
    
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(unique_listings, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Pipeline complete! Results saved to {OUTPUT_FILE}")
    return True

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1) 