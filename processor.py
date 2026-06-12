
import json
import re
import os
import sqlite3
import pandas as pd


INPUT_JSON_FILE = os.path.join("data_files", "raw_data.json")
DATABASE_FILE = os.path.join("data_files", "puppies.db")
OUTPUT_CSV_FILE = os.path.join("data_files", "puppy_data.csv")

def parse_raw_content(raw_content):
    # Robust parsing of the raw pipe-separated content into structured fields.
    defaults = {
        "name": None,
        "age": None,
        "color": None,
        "size": "standard",
        "weight": None,
        "coat": None,
        "breeder": None,
    }

    if not raw_content:
        return defaults

    parts = [p.strip() for p in raw_content.split('|') if p.strip()]

    data = defaults.copy()

    # 1) Try to find the name: often appears immediately before a gender token
    for i, part in enumerate(parts):
        if part.lower() in ("male", "female"):
            if i - 1 >= 0:
                data["name"] = parts[i - 1]
            break

    # Fallback name positions
    if not data["name"] and len(parts) > 1:
        data["name"] = parts[1]
    if not data["name"] and len(parts) > 0:
        data["name"] = parts[0]

    # 2) Age detection (e.g. '7 weeks old' or '7 weeks')
    age_match = re.search(r"(\d+)\s*weeks", raw_content, re.I)
    if age_match:
        data["age"] = f"{age_match.group(1)} weeks"

    # 3) Scan labeled fields in the parts list for reliable values
    lower_parts = [p.lower() for p in parts]
    for i, part in enumerate(lower_parts):
        if part == "color" and i + 1 < len(parts):
            data["color"] = parts[i + 1]
        if part == "size" and i + 1 < len(parts):
            data["size"] = parts[i + 1]
        if "expected adult weight" in part and i + 1 < len(parts):
            data["weight"] = parts[i + 1]
        if part == "coat type" and i + 1 < len(parts):
            data["coat"] = parts[i + 1]
        if part == "raised by" and i + 1 < len(parts):
            data["breeder"] = parts[i + 1]

    # Normalize some values
    if data["size"] and data["size"].lower() == "miniature":
        data["size"] = "Miniature"

    # Treat common missing tokens as empty
    missing_tokens = {"n/a", "na", "none", "-", "—", "?"}
    for k, v in list(data.items()):
        if isinstance(v, str) and v.strip().lower() in missing_tokens:
            data[k] = None

    return data


def calculate_score(puppy_data):
    #Calculates rating score out of 3.
    score = 0
    
    #  Miniature 
    size = (puppy_data.get("size") or "").lower()
    if "miniature" in size:
        score += 1
        
    # Coat Color 
    color = (puppy_data.get("color") or "").lower()
    if "dapple" in color or "beige" in color or "cream" in color:
        score += 1
        
    # Coat Type 
    coat = (puppy_data.get("coat") or "").lower()
    if "longhaired" in coat or "long hair" in coat:
        score += 1
        
    return score


def convert_weight_to_kg(weight_str: str | None) -> str | None:
    """Convert weight text in pounds (e.g. '8 lbs. - 12 lbs.') to kilograms.
    Returns a formatted string like '3.6 - 5.4 kg' or single value '4.5 kg'."""
    if not weight_str:
        return None

    # Extract numbers (handles ranges)
    nums = re.findall(r"(\d+(?:\.\d+)?)", weight_str)
    if not nums:
        return None

    try:
        lbs = [float(n) for n in nums]
    except ValueError:
        return None

    kgs = [n * 0.45359237 for n in lbs]
    if len(kgs) == 1:
        return f"{kgs[0]:.1f} kg"
    else:
        # only show first two numbers if more found
        return f"{kgs[0]:.1f} - {kgs[1]:.1f} kg"

def process_data():
    """Main execution block to load raw JSON, clean into SQL, and output clean CSV."""
    try:
        with open(INPUT_JSON_FILE, "r", encoding="utf-8") as f:
            raw_puppies = json.load(f)
    except FileNotFoundError:
        print(f"Error: {INPUT_JSON_FILE} not found. Make sure scraper.py has run first.")
        return False

    # Ensure output directory exists
    os.makedirs(os.path.dirname(DATABASE_FILE), exist_ok=True)

    # Database Initialization
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    
    # handle replication
    cursor.execute("DROP TABLE IF EXISTS clean_puppies")
    
    cursor.execute('''
        CREATE TABLE clean_puppies (
            id INTEGER PRIMARY KEY,
            name TEXT,
            age TEXT,
            color TEXT,
            size TEXT,
            weight TEXT,
            coat TEXT,
            breeder TEXT,
            match_score INTEGER,
            first_photo_url TEXT
        )
    ''')

    cleaned_count = 0
    
    for item in raw_puppies:
        # Parse out the messy text string
        parsed_fields = parse_raw_content(item.get("raw_content", ""))
        # Convert weight from lbs to kg for standardized output
        parsed_fields["weight"] = convert_weight_to_kg(parsed_fields.get("weight"))
        
        # Calculate points score
        score = calculate_score(parsed_fields)

        # Handle empty fields
        def out(v):
            return v if (v is not None and str(v).strip() != "") else "n/a"

        # Save to local SQL database
        cursor.execute('''
            INSERT INTO clean_puppies (id, name, age, color, size, weight, coat, breeder, match_score, first_photo_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            item.get("id"),
            out(parsed_fields.get("name")),
            out(parsed_fields.get("age")),
            out(parsed_fields.get("color")),
            out(parsed_fields.get("size")),
            out(parsed_fields.get("weight")),
            out(parsed_fields.get("coat")),
            out(parsed_fields.get("breeder")),
            score,
            out(item.get("first_photo_url"))
        ))
        cleaned_count += 1

    conn.commit()

    # Convert Structured SQL to CSV via pandas dataframe
    # Select only the requested columns and enforce order
    df = pd.read_sql_query(
        "SELECT id, name, age, color, size, weight, coat, breeder, match_score, first_photo_url FROM clean_puppies ORDER BY match_score DESC, name ASC",
        conn,
    )
    df.to_csv(OUTPUT_CSV_FILE, index=False, encoding="utf-8")
    
    conn.close()
    print(f"Successfully processed {cleaned_count} puppies and saved to {OUTPUT_CSV_FILE}")
    return True