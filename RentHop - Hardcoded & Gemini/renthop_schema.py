# renthop_schema.py
# Defines the data schema for parsed RentHop listing details. 

from dataclasses import dataclass, field
from typing import List, Union, Optional

@dataclass
class RentHopListing:
    """
    Data schema for a RentHop rental listing.
    """
    title: str  # Listing title
    building_address: str  # Street address of the building
    unit_number: str  # Apartment/unit number
    area_name: str  # Area name
    zip_code: str  # Zip code
    monthly_rent: float  # Monthly rent amount
    bedrooms: Union[str, float, int]  # Number of bedrooms (string or number)
    bathrooms: Union[str, float, int]  # Number of bathrooms (string or number)
    sqft: float  # Square footage
    description: str  # Listing description
    time_on_market: Union[str, float, int]  # Time on market (string or number)
    listed_by: List[str] = field(default_factory=list)  # List of agents/landlords
    amenities: List[str] = field(default_factory=list)  # List of amenities
    listing_photos: List[str] = field(default_factory=list)  # List of photo URLs 
    marketplace: str = "RentHop"  # Marketplace name
    latitude: Optional[float] = None  # Latitude coordinate
    longitude: Optional[float] = None  # Longitude coordinate
    