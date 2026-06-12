import json
import os
import sqlite3
import pandas as pd

def export_to_csv(json_file=os.path.join("data_files", "raw_data.json"), csv_output=os.path.join("data_files", "raw_data_export.csv")):
    """Export JSON data to CSV format."""
    try:
        #  Load JSON data
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        #  Create a DataFrame from the JSON list
        df = pd.DataFrame(data)

        # Export to CSV
        os.makedirs(os.path.dirname(csv_output), exist_ok=True)
        df.to_csv(csv_output, index=False, encoding='utf-8')
        print(f"Successfully converted {len(data)} profiles to {csv_output}")
    except Exception as e:
        print(f"Error exporting to CSV: {e}")