import re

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
    """
    Replace common street abbreviations with their full forms.
    """
    def replacer(match: re.Match) -> str:
        abbr = match.group(0).lower()
        return ABBR_MAP.get(abbr, match.group(0)) or match.group(0)
    return ABBR_REGEX.sub(replacer, text)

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
    """
    Ensure correct ordinal suffixes for street numbers (e.g., 121st instead of 121th).
    """
    def ordinal(n: int) -> str:
        if 10 <= n % 100 <= 20:
            suf = 'TH'
        else:
            suf = {1: 'ST', 2: 'ND', 3: 'RD'}.get(n % 10, 'TH')
        return f'{n}{suf}'
    m = RE_STREET.match(addr_street.strip())
    if not m:
        return addr_street.upper()
    bldg, prefix, num, suffix = m.groups()
    return f'{bldg} {prefix.upper()} {ordinal(int(num))} {suffix.upper()}'.upper()

def clean_unit_number(unit: str) -> str:
    """
    Remove special characters from the unit number.
    """
    return re.sub(r'[^A-Za-z0-9 ]', '', unit or '')

def make_seen_key(street: str, unit: str) -> str:
    """
    Create a unique key for a listing based on address and unit.
    Used for deduplication tracking.
    """
    return f"{street.strip().upper()}|{(unit or '').strip().upper()}"

def reorder_listing_fields(listing: dict) -> dict:
    """
    Return a new dict with keys in the desired order for output JSON.
    addr_unit is placed after addr_street, photos_url and amenities are moved to the end.
    """
    # Keys that should be at the end
    end_keys = ["photos_url", "amenities"]
    
    # Get all keys from the listing
    all_keys = list(listing.keys())
    
    # Separate end keys from other keys
    other_keys = [k for k in all_keys if k not in end_keys]
    end_keys_present = [k for k in end_keys if k in listing]
    
    # Reorder other_keys to put addr_unit after addr_street
    if 'addr_unit' in other_keys and 'addr_street' in other_keys:
        # Remove addr_unit from its current position
        other_keys.remove('addr_unit')
        # Find addr_street position and insert addr_unit after it
        street_index = other_keys.index('addr_street')
        other_keys.insert(street_index + 1, 'addr_unit')
    
    # Combine: other keys first, then end keys
    ordered_keys = other_keys + end_keys_present
    
    return {k: listing.get(k) for k in ordered_keys if k in listing} 