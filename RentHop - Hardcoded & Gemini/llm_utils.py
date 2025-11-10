"""
llm_utils.py
Handles Gemini API calls and prompt formatting for LLM-based extraction.
"""

import google.generativeai as genai
import json
import os
from dotenv import load_dotenv
import re
import random

# Load environment variables from .env file
load_dotenv()

# Get all available API keys
api_keys = [
    os.getenv("GEMINI_API_KEY_1"),
    os.getenv("GEMINI_API_KEY_2"), 
    os.getenv("GEMINI_API_KEY_3")
]
# Filter out None values
api_keys = [key for key in api_keys if key]

# Field-specific instructions
FIELD_INSTRUCTIONS = {
    "title": "The building address, followed by the unit number (e.g., '321 West 121st Street #4B').",
    "building_address": "The street address of the building only (no unit number). Also without acronyms for the street name.",
    "unit_number": "The apartment or unit number only (no address). No special characters or 'Apt'. Empty string if not available.",
    "area_name": "Return only the most specific neighborhood name listed. If multiple levels are provided, return only the first.",
    "zip_code": "5-digit zip code.",
    "monthly_rent": "Monthly rent as a number (no $ or commas).",
    "listed_by": "List of agents, landlords, or companies.",
    "bedrooms": "Number of bedrooms (as a number or 'Studio').",
    "bathrooms": "Number of bathrooms (as a number, can be decimal).",
    "sqft": "Square footage as a number, if available.",
    "description": "Main description text.",
    "amenities": "List of amenities, if available.",
    "listing_photos": "List of photo URLs.",
    "time_on_market": "How long the listing has been on the market, if available.",
    "marketplace": "Always set to 'RentHop'.",
    "latitude": "Latitude coordinate as a decimal number (e.g., 40.7984). Look for coordinates in the HTML or map data.",
    "longitude": "Longitude coordinate as a decimal number (e.g., -73.9654). Look for coordinates in the HTML or map data."
}

# Load prompt template and inject field instructions
def load_prompt_template(template_path: str) -> str:
    with open(template_path, 'r', encoding='utf-8') as f:
        prompt = f.read()
    # Add field-specific instructions
    instructions = '\n'.join([f'- {field}: {desc}' for field, desc in FIELD_INSTRUCTIONS.items()])
    prompt = prompt.replace('[FIELD_INSTRUCTIONS]', instructions)
    return prompt

# Main extraction function
def extract_with_gemini(html_snippet: str, prompt_template_path: str) -> dict:
    # Randomly select a new API key for each call
    if api_keys:
        selected_key = random.choice(api_keys)
        genai.configure(api_key=selected_key)
        model = genai.GenerativeModel("gemini-2.0-flash")
    else:
        print("Warning: No API keys found in environment variables")
        return {"error": "No API keys available"}
    
    prompt = load_prompt_template(prompt_template_path)
    prompt = prompt.replace('[HTML SNIPPET HERE]', html_snippet)
    try:
        response = model.generate_content(prompt)
        raw_text = response.text.strip()
        # Try parsing the returned text as JSON
        start_index = raw_text.find('{')
        end_index = raw_text.rfind('}') + 1
        json_str = raw_text[start_index:end_index]
        
        # Clean the JSON string by removing control characters and extra whitespace
        # Remove control characters except newlines and tabs
        json_str = re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', json_str)
        # Clean up extra whitespace and newlines in string values
        json_str = re.sub(r'\n\s*\n', ' ', json_str)  # Replace multiple newlines with space
        json_str = re.sub(r'\s+', ' ', json_str)      # Replace multiple spaces with single space

        return json.loads(json_str)
        
    except Exception as e:
        print("Error parsing Gemini response:", e)
        print("Raw Gemini output:", raw_text)

        return {"error": str(e), "raw_output": raw_text} 