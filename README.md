Scraping (scraper.py): Uses Playwright to navigate search results dynamically, interact with detail popups, and extract raw text and image assets into a structured raw_data.json file.

Processing & Cleaning Data (processor.py): Ingests the raw JSON data, extracts key values (name, age, size, breeder, coat, etc.) from unstructured text segments, and applies a score to each puppy.

Storage (processor.py): Saves the structured data into a local SQLite database (`data_files/puppies.db`) and a spreadsheet dataset to `data_files/puppy_data.csv` for business evaluation in Excel.

To Run this program the scraping software 'Playwright' is required:
```
pip install playwright pandas beautifulsoup4
python -m playwright install
```

To run this program headless (where scraper action not shown):
```
python main.py
```

To run with visible playwright browser scraping:
(recommended for dog lovers)
```
python main.py false
```
OR
```
python main.py play
```

