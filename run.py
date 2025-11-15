#!/usr/bin/env python3
"""Standalone script to download PDFs from Google Pinpoint collections.

Usage:
    python run.py [COLLECTION_URL] [--output-dir DIR] [--headless]

If no URL is provided, uses the default collection URL.
"""

import sys
import asyncio
from pathlib import Path

# Add the package to the path
sys.path.insert(0, str(Path(__file__).parent))

from jeffrey import PinpointPDFDownloader


async def main():
    """Entry point for the standalone script."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Download all PDFs from a Google Pinpoint collection"
    )
    parser.add_argument(
        "url",
        nargs="?",
        default=(
            "https://journaliststudio.google.com/pinpoint/search"
            "?collection=092314e384a58618"
            "&utm_source=collection_share_link"
            "&docid=af46dba6db79bab2_092314e384a58618_0"
            "&page=1"
        ),
        help="URL of the Google Pinpoint collection"
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        default="pinpoint_pdfs",
        help="Directory to save downloaded PDFs (default: pinpoint_pdfs)"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode (no visible window)"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30000,
        help="Page load timeout in milliseconds (default: 30000)"
    )

    args = parser.parse_args()

    downloader = PinpointPDFDownloader(
        collection_url=args.url,
        output_dir=args.output_dir,
        headless=args.headless,
        timeout=args.timeout
    )

    await downloader.run()


if __name__ == "__main__":
    asyncio.run(main())
