import google.generativeai as genai
import json

# Initialize Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

model = genai.GenerativeModel("gemini-2.5-flash")

# Define the target schema
SCHEMA = {
    "title": "string",
    "marketplace": "string",
    "building_address": "string",
    "unit_number": "string",
    "zip_code": "string",
    "monthly_rent": "number",
    "listed_by": ["string"],
    "bedrooms": "string or number",
    "bathrooms": "string or number",
    "sqft": "number",
    "description": "string",
    "amenities": ["string"],
    "listing_photos": ["string (URL)"],
    "time_on_market": "string or number"
}

# Prompt template
PROMPT_TEMPLATE = """
You are a data extraction assistant. 
Extract the listing information from the provided HTML and return only a valid JSON object with the following fields. 
If a field is missing, set it to null. Do not add any explanations or extra text.

Schema:
{schema}

HTML:
{html}
"""

def extract_listing_data_from_html(html: str) -> dict:
    prompt = PROMPT_TEMPLATE.format(schema=json.dumps(SCHEMA, indent=2), html=html[:200000])  # truncate if too long
    try:
        response = model.generate_content(prompt)
        raw_text = response.text.strip()

        # Try parsing the returned text as JSON
        start_index = raw_text.find('{')
        end_index = raw_text.rfind('}') + 1
        json_str = raw_text[start_index:end_index]

        return json.loads(json_str)
    except Exception as e:
        print("Error parsing response:", e)
        print("Raw Gemini output:", raw_text)
        return {"error": str(e), "raw_output": raw_text}
    
with open("compass_listing.html", "r", encoding="utf-8") as f:
    html_code = f.read()

data = extract_listing_data_from_html(html_code)
print(json.dumps(data, indent=2))
