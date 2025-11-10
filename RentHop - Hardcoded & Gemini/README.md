# RentHop Scraper (Gemini-based)

**Part of VeloCity** — A startup project by Ramon Ciutad and Riddhi Dinesh Oza (Columbia University) to discover affordable, high-quality apartments for students by scraping and analyzing listings from multiple marketplaces.

## Overview

This scraper extracts rental listings from RentHop using a two-phase hybrid approach:
1. **Phase 1 (Hardcoded)**: Collects all listing URLs from search results via pagination
2. **Phase 2 (Hybrid)**: Extracts structured data by combining targeted HTML parsing with Gemini LLM

## Architecture

### Core Scripts

**`main.py`** — Entry point that orchestrates both phases sequentially

**`renthop_url_collector.py`** — Phase 1: URL Collection
- Navigates through RentHop search results pages using Playwright
- Extracts listing URLs using BeautifulSoup with pattern matching
- Filters out vague addresses (must start with a digit)
- Deduplicates URLs and saves to `data/urls.json`
- Configurable search parameters (price, bedrooms, location)

**`renthop_detail_scraper.py`** — Phase 2: Data Extraction
- Loads each URL and extracts the `#details-block` HTML
- Calls `extract_relevant_snippet()` to strip unnecessary sections (transit, schools, similar listings)
- Passes cleaned HTML to Gemini via `extract_with_gemini()`
- Validates and deduplicates listings based on `building_address + unit_number`
- Implements exponential backoff retry logic for failed page loads
- Appends new listings to `data/listings.json` and tracks seen keys in `data/seen_keys.json`

**`llm_utils.py`** — Gemini API Integration
- Configures Gemini 2.0 Flash with support for multiple API keys (round-robin selection)
- Loads prompt template from `prompts/renthop_detail_prompt.txt`
- Injects field-specific instructions for consistent extraction
- Cleans and parses JSON responses from the LLM
- Returns structured data matching the schema

**`renthop_schema.py`** — Data Schema Definition
- Defines `RentHopListing` dataclass with all required fields
- Specifies types for each field (str, float, int, List, Optional)
- Documents expected values for title, address, rent, bedrooms, bathrooms, sqft, amenities, photos, etc.

**`utils.py`** — Shared utilities (currently minimal, reserved for future helpers)

### Configuration

**`env_example.txt`** — Template for environment variables
- Copy to `.env` and add your Gemini API key(s)
- Supports up to 3 API keys for load balancing (`GEMINI_API_KEY_1`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`)

**`prompts/renthop_detail_prompt.txt`** — LLM prompt template
- Instructs Gemini to extract structured JSON from HTML snippets
- Uses placeholders for schema and field-specific instructions

### Data Files

```
data/
├── urls.json              # Collected listing URLs (Phase 1 output)
├── listings.json          # Extracted structured data (Phase 2 output)
├── seen_keys.json         # Deduplication tracker (building_address|unit_number)
└── raw_html/              # Sample HTML files for debugging
    └── renthop_listings.html  # First search results page
```

## Features

- **Smart Deduplication**: Tracks listings by normalized `building_address + unit_number` to avoid duplicates across runs
- **Incremental Updates**: Appends only new listings to existing data
- **Robust Error Handling**: Exponential backoff for failed page loads, JSON parsing error recovery
- **Multi-API Key Support**: Distributes requests across multiple Gemini API keys to avoid rate limits
- **Efficient HTML Processing**: Strips unnecessary sections before sending to LLM to reduce tokens
- **Address Filtering**: Skips vague addresses (e.g., "Upper West Side") by requiring numeric street addresses

## Usage

1. **Install dependencies**:
   ```bash
   pip install playwright beautifulsoup4 google-generativeai python-dotenv
   playwright install chromium
   ```

2. **Configure environment**:
   - Copy `env_example.txt` to `.env`
   - Add your Gemini API key(s)

3. **Run the scraper**:
   ```bash
   python main.py
   ```

4. **Output**:
   - `data/urls.json` — List of listing URLs
   - `data/listings.json` — Structured listing data with fields: title, building_address, unit_number, monthly_rent, bedrooms, bathrooms, sqft, description, amenities, listing_photos, latitude, longitude, etc.

## Schema

Each listing in `data/listings.json` contains:
- `title` — Building address + unit number
- `building_address` — Street address (no unit)
- `unit_number` — Apartment/unit identifier
- `area_name` — Neighborhood
- `zip_code` — 5-digit postal code
- `monthly_rent` — Rent amount (numeric)
- `bedrooms` — Number of bedrooms (or "Studio")
- `bathrooms` — Number of bathrooms (decimal allowed)
- `sqft` — Square footage
- `description` — Full listing description
- `amenities` — List of amenities
- `listing_photos` — List of photo URLs
- `time_on_market` — Days since listing
- `latitude` / `longitude` — Coordinates
- `marketplace` — Always "RentHop"
- `source_url` — Original listing URL

## Project Context

This scraper was developed as part of **VeloCity**, a startup aimed at helping Columbia students find affordable housing by aggregating and analyzing listings from multiple marketplaces (RentHop, Compass, Douglas Elliman, Corcoran, HotPads, etc.). The goal is to identify "hidden gems" — high-quality apartments at below-market prices.

