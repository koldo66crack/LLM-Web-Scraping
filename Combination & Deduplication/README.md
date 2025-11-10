# Combination & Deduplication

This project combines and deduplicates rental listings from multiple real estate platforms (e.g., RentHop, Compass, StreetEasy) into a single, standardized JSON file.

## How it works
1. Place normalized JSON files from each platform in the `data/` directory.
2. The script validates each file against the shared schema.
3. Listings are deduplicated based on address and unit number, with platform priority resolving conflicts.
4. The combined, deduplicated listings are output to a single file.

## Usage
- Add your normalized input files to the `data/` folder.
- Run `combine.py` to generate the combined output.

## Requirements
- Python 3.8+
- See `requirements.txt` for dependencies.

## Schema
The shared schema is defined in `schemas/listing_schema.py`. 