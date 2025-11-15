# Jeffrey - Google Pinpoint PDF Downloader

A Python script to download all PDFs from Google Pinpoint collections using Playwright for browser automation.

## Features

- Automatically navigates through paginated collections
- Extracts PDF links from dynamically-loaded JavaScript content
- Downloads all PDFs with progress bars
- Sanitizes filenames and handles duplicates
- Supports both headless and visible browser modes

## Installation

### Prerequisites

- Python 3.12+
- uv (Python package installer)

### Setup

1. Install dependencies:
```bash
uv sync
```

2. Install Playwright browser:
```bash
uv run playwright install chromium
```

## Usage

### Quick Start

Run with the default collection URL:
```bash
uv run python run.py
```

### Custom Collection

Download from a different collection:
```bash
uv run python run.py "https://journaliststudio.google.com/pinpoint/search?collection=YOUR_COLLECTION_ID"
```

### Options

```bash
# Specify output directory
uv run python run.py --output-dir my_pdfs

# Run in headless mode (no browser window)
uv run python run.py --headless

# Adjust timeout (in milliseconds)
uv run python run.py --timeout 60000

# Combine options
uv run python run.py --output-dir my_pdfs --headless
```

### Using as a Python Module

```python
import asyncio
from jeffrey import PinpointPDFDownloader

async def download():
    downloader = PinpointPDFDownloader(
        collection_url="https://journaliststudio.google.com/pinpoint/search?collection=...",
        output_dir="my_pdfs",
        headless=True,
        timeout=30000
    )
    await downloader.run()

asyncio.run(download())
```

## How It Works

1. **Browser Automation**: Uses Playwright to render the JavaScript-heavy Google Pinpoint interface
2. **Link Extraction**: Employs multiple strategies to find PDF links:
   - Direct PDF links in the HTML
   - Download buttons and links in document cards
   - Network request interception for dynamically loaded PDFs
3. **Pagination**: Automatically clicks through all pages to collect PDFs from the entire collection
4. **Download**: Uses requests to download each unique PDF with progress tracking
5. **File Naming**: Sanitizes document titles and creates unique, safe filenames

## Troubleshooting

### Authentication Required

If the collection requires authentication:
- Run in non-headless mode: `uv run python run.py` (without --headless)
- The browser window will appear - log in manually
- The script will continue once authenticated

### No PDFs Found

If the script reports no PDFs found:
- Verify the URL is correct and accessible
- Check that you have permission to access the collection
- Try running without --headless to see what the browser displays
- The page structure may have changed - check the browser console for errors

### Timeouts

If pages are loading slowly:
- Increase the timeout: `uv run python run.py --timeout 60000`
- Check your internet connection
- The collection may be very large - be patient

## Project Structure

```
jeffrey/
├── jeffrey/
│   ├── __init__.py       # Main downloader class
│   └── __main__.py       # Package entry point
├── run.py                # Standalone script
├── pyproject.toml        # Project dependencies
└── README.md             # This file
```

## Dependencies

- `playwright`: Browser automation for JavaScript-rendered pages
- `requests`: HTTP library for downloading PDFs
- `tqdm`: Progress bars for downloads

## Notes

- The script is designed for Google Pinpoint collections specifically
- Large collections may take significant time to process
- PDFs are downloaded sequentially to avoid overwhelming the server
- Downloaded files are saved with sanitized names based on document titles
