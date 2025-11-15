"""Script to download all PDFs from a Google Pinpoint collection.

This script uses Playwright to navigate the dynamic JavaScript-rendered Google Pinpoint
interface and extract PDF download links from the collection.
"""

import asyncio
import json
import re
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse, parse_qs

import requests
from playwright.async_api import async_playwright, Page, Browser, TimeoutError as PlaywrightTimeout
from tqdm import tqdm


class PinpointPDFDownloader:
    """Downloads PDFs from Google Pinpoint collections."""

    def __init__(
        self,
        collection_url: str,
        output_dir: str = "downloaded_pdfs",
        headless: bool = True,
        timeout: int = 30000
    ):
        """Initialize the PDF downloader.

        Args:
            collection_url: URL of the Google Pinpoint collection
            output_dir: Directory to save downloaded PDFs
            headless: Whether to run browser in headless mode
            timeout: Page load timeout in milliseconds
        """
        self.collection_url = collection_url
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.headless = headless
        self.timeout = timeout
        self.downloaded_files: List[str] = []

    async def extract_pdf_links(self, page: Page) -> List[Dict[str, str]]:
        """Extract PDF links from the current page.

        Args:
            page: Playwright page object

        Returns:
            List of dictionaries with 'url' and 'title' keys
        """
        # Wait for the page to load and render
        await page.wait_for_load_state("networkidle")

        # Try multiple selectors to find PDF links or document elements
        pdf_info = []

        # Strategy 1: Look for direct PDF links
        pdf_links = await page.query_selector_all('a[href$=".pdf"]')
        for link in pdf_links:
            url = await link.get_attribute("href")
            title = await link.text_content() or "untitled"
            if url:
                pdf_info.append({"url": url, "title": title.strip()})

        # Strategy 2: Look for document cards/items and extract download links
        # This is common in Google's material design interfaces
        doc_items = await page.query_selector_all('[data-document-id], .document-item, .search-result')

        for item in doc_items:
            # Try to find download buttons or links within each document item
            download_btn = await item.query_selector('button[aria-label*="download"], a[download]')
            if download_btn:
                onclick = await download_btn.get_attribute("onclick")
                href = await download_btn.get_attribute("href")

                # Extract URL from onclick or href
                url = None
                if href:
                    url = href
                elif onclick:
                    # Extract URL from onclick JavaScript
                    match = re.search(r'https?://[^\s\'"]+\.pdf', onclick)
                    if match:
                        url = match.group(0)

                if url:
                    # Try to get document title
                    title_elem = await item.query_selector('.document-title, .title, h3, h4')
                    title = await title_elem.text_content() if title_elem else "untitled"
                    pdf_info.append({"url": url, "title": title.strip()})

        # Strategy 3: Intercept network requests for PDFs
        # This captures PDF URLs loaded dynamically
        pdf_requests = []

        def handle_request(request):
            if request.url.endswith('.pdf') or 'application/pdf' in request.resource_type:
                pdf_requests.append(request.url)

        page.on("request", handle_request)

        # Scroll to load lazy-loaded content
        await self._scroll_page(page)

        # Add captured network PDFs
        for url in pdf_requests:
            pdf_info.append({"url": url, "title": Path(url).name})

        return pdf_info

    async def _scroll_page(self, page: Page) -> None:
        """Scroll through the page to trigger lazy loading.

        Args:
            page: Playwright page object
        """
        previous_height = await page.evaluate("document.body.scrollHeight")

        while True:
            # Scroll to bottom
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(1)

            # Check if new content loaded
            new_height = await page.evaluate("document.body.scrollHeight")
            if new_height == previous_height:
                break
            previous_height = new_height

    async def navigate_pagination(self, page: Page) -> List[str]:
        """Navigate through all pages and collect page URLs.

        Args:
            page: Playwright page object

        Returns:
            List of page URLs to process
        """
        page_urls = [page.url]

        # Look for pagination controls
        while True:
            # Try to find "Next" button
            next_button = await page.query_selector(
                'button[aria-label*="Next"], button:has-text("Next"), a:has-text("Next")'
            )

            if not next_button:
                # Try numeric pagination
                next_button = await page.query_selector('.pagination .next, [aria-label*="next page"]')

            if not next_button:
                break

            # Check if button is disabled
            is_disabled = await next_button.get_attribute("disabled")
            if is_disabled:
                break

            # Click next and wait for navigation
            try:
                await next_button.click()
                await page.wait_for_load_state("networkidle", timeout=self.timeout)
                page_urls.append(page.url)
            except PlaywrightTimeout:
                print("Timeout waiting for next page, stopping pagination")
                break

        return page_urls

    def download_pdf(self, url: str, filename: str) -> bool:
        """Download a PDF file.

        Args:
            url: URL of the PDF
            filename: Name to save the file as

        Returns:
            True if download successful, False otherwise
        """
        try:
            response = requests.get(url, stream=True, timeout=60)
            response.raise_for_status()

            filepath = self.output_dir / filename
            total_size = int(response.headers.get('content-length', 0))

            with open(filepath, 'wb') as f, tqdm(
                desc=filename,
                total=total_size,
                unit='B',
                unit_scale=True,
                unit_divisor=1024,
                leave=False
            ) as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    pbar.update(len(chunk))

            self.downloaded_files.append(str(filepath))
            return True
        except Exception as e:
            print(f"Error downloading {filename}: {e}")
            return False

    def sanitize_filename(self, title: str, index: int) -> str:
        """Create a safe filename from a title.

        Args:
            title: Document title
            index: Index number for uniqueness

        Returns:
            Sanitized filename
        """
        # Remove or replace invalid characters
        safe_title = re.sub(r'[^\w\s-]', '', title)
        safe_title = re.sub(r'[-\s]+', '_', safe_title)
        safe_title = safe_title[:100]  # Limit length

        return f"{index:04d}_{safe_title}.pdf"

    async def run(self) -> None:
        """Main execution method to download all PDFs."""
        async with async_playwright() as p:
            browser: Browser = await p.chromium.launch(headless=self.headless)
            page: Page = await browser.new_page()

            print(f"Navigating to: {self.collection_url}")
            await page.goto(self.collection_url, wait_until="networkidle", timeout=self.timeout)

            # Navigate through all pages and collect URLs
            print("Discovering all pages...")
            page_urls = await self.navigate_pagination(page)
            print(f"Found {len(page_urls)} pages to process")

            # Collect PDF links from all pages
            all_pdfs = []
            for i, page_url in enumerate(page_urls, 1):
                print(f"Processing page {i}/{len(page_urls)}: {page_url}")
                await page.goto(page_url, wait_until="networkidle", timeout=self.timeout)
                pdfs = await self.extract_pdf_links(page)
                all_pdfs.extend(pdfs)
                print(f"  Found {len(pdfs)} PDFs on this page")

            await browser.close()

            # Remove duplicates
            unique_pdfs = {pdf['url']: pdf for pdf in all_pdfs}.values()
            print(f"\nTotal unique PDFs found: {len(unique_pdfs)}")

            # Download all PDFs
            if unique_pdfs:
                print(f"\nDownloading to: {self.output_dir.absolute()}")
                for i, pdf in enumerate(tqdm(list(unique_pdfs), desc="Downloading PDFs"), 1):
                    filename = self.sanitize_filename(pdf['title'], i)
                    self.download_pdf(pdf['url'], filename)
            else:
                print("\nNo PDFs found. The page structure may have changed or require authentication.")
                print("Please verify the URL is accessible and contains PDF documents.")

            # Summary
            print(f"\n{'='*60}")
            print(f"Download complete!")
            print(f"Successfully downloaded: {len(self.downloaded_files)} PDFs")
            print(f"Output directory: {self.output_dir.absolute()}")
            print(f"{'='*60}")


async def main():
    """Entry point for the script."""
    # Collection URL from the user
    collection_url = (
        "https://journaliststudio.google.com/pinpoint/search"
        "?collection=092314e384a58618"
        "&utm_source=collection_share_link"
        "&docid=af46dba6db79bab2_092314e384a58618_0"
        "&page=1"
    )

    downloader = PinpointPDFDownloader(
        collection_url=collection_url,
        output_dir="pinpoint_pdfs",
        headless=False,  # Set to False to see browser (useful for debugging)
        timeout=30000
    )

    await downloader.run()


if __name__ == "__main__":
    asyncio.run(main())
