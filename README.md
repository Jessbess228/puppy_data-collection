Scraping (scraper.py): Uses Playwright to navigate search results dynamically, interact with detail popups, and extract raw text and image assets into a structured raw_data.json file.

Processing & Cleaning (processor.py): Ingests the raw JSON data, extracts key values (name, age, size, breeder, coat, etc.) from unstructured text segments, and applies a score to each puppy.

Storage (processor.py): Saves the structured data into a local SQLite database (puppies.db) and exports a spreadsheet dataset to puppy_data.csv for business evaluation in Excel.

To run: headless (where scraper action not shown):
```
python main.py
```

To run with a visible browser scraping (recommended):
```
python main.py false
```
OR
```
python main.py play
```

