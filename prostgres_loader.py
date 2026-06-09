import json
import psycopg2

# Database connection parameters
DB_PARAMS = {
    "dbname": "puppy_analytics",
    "user": "postgres",
    "password": "password",  # Change this to your password
    "host": "localhost",
    "port": "5432",
}


def load_json_to_postgres():
    # 1. Load your raw scraped JSON data
    with open("raw_data.json", "r", encoding="utf-8") as f:
        puppy_data = json.load(f)

    print(f"Loaded {len(puppy_data)} records from JSON file.")

    # 2. Connect to PostgreSQL
    conn = psycopg2.connect(**DB_PARAMS)
    cursor = conn.cursor()

    try:
        print("Pushing raw payloads into Bronze Staging Table...")

        # 3. Insert each JSON item as a single raw block
        for record in puppy_data:
            # psycopg2 automatically converts Python dictionaries into Postgres JSONB format
            cursor.execute(
                "INSERT INTO staging_puppy_listings (raw_data) VALUES (%s)",
                (json.dumps(record),),
            )

        conn.commit()
        print("🎉 Success! Bronze layer populated.")

    except Exception as e:
        conn.rollback()
        print(f"Error loading to database: {e}")

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    load_json_to_postgres()