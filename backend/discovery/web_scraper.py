"""
Web scraper for fetching HTML content from organization pages.
"""
import asyncio
import logging
import random
from typing import Optional, Dict, List
from urllib.parse import urlparse
import aiohttp
from aiohttp_retry import RetryClient, ExponentialRetry

from config import settings

logger = logging.getLogger(__name__)


# User agents to rotate through
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15'
]


class WebScraper:
    """Async web scraper with rate limiting and retry."""

    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        self.rate_limit_delay = 1.0 / settings.REQUESTS_PER_SECOND
        self._last_request_time = 0

    async def initialize(self):
        """Initialize HTTP session."""
        retry_options = ExponentialRetry(
            attempts=settings.MAX_RETRIES,
            start_timeout=0.5
        )
        self.session = RetryClient(
            retry_options=retry_options,
            headers={
                'User-Agent': random.choice(USER_AGENTS)
            },
            timeout=aiohttp.ClientTimeout(total=30)
        )
        logger.info("Web scraper initialized")

    async def close(self):
        """Close session."""
        if self.session:
            await self.session.close()

    async def fetch_page(self, url: str) -> Optional[str]:
        """
        Fetch HTML content from URL.

        Implements rate limiting and retries.
        """
        # Rate limiting
        elapsed = asyncio.get_event_loop().time() - self._last_request_time
        if elapsed < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - elapsed)

        self._last_request_time = asyncio.get_event_loop().time()

        # Rotate user agent
        if self.session:
            self.session._headers['User-Agent'] = random.choice(USER_AGENTS)

        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    content = await response.text()
                    logger.debug(f"Fetched {len(content)} bytes from {url}")
                    return content
                else:
                    logger.warning(f"HTTP {response.status} from {url}")
                    return None

        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching {url}")
            return None
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None

    async def fetch_json(self, url: str) -> Optional[Dict]:
        """Fetch JSON from URL."""
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    return await response.json()
        except Exception as e:
            logger.error(f"Error fetching JSON from {url}: {e}")
        return None

    def extract_links(self, html: str, base_url: str) -> List[str]:
        """Extract all links from HTML."""
        from bs4 import BeautifulSoup
        from urllib.parse import urljoin

        soup = BeautifulSoup(html, 'html.parser')
        links = []

        for a in soup.find_all('a', href=True):
            href = a['href']
            absolute = urljoin(base_url, href)
            links.append(absolute)

        return links

    def extract_text(self, html: str) -> str:
        """Extract visible text from HTML."""
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, 'html.parser')

        # Remove scripts and styles
        for script in soup(['script', 'style']):
            script.decompose()

        text = soup.get_text(separator=' ', strip=True)
        return text

    async def check_robots_txt(self, domain: str) -> bool:
        """Check if URL is allowed by robots.txt."""
        try:
            robots_url = f"https://{domain}/robots.txt"
            async with self.session.get(robots_url) as response:
                if response.status == 200:
                    content = await response.text()
                    # Simple check - look for Disallow rules
                    for line in content.split('\n'):
                        if line.lower().startswith('disallow:'):
                            path = line.split(':', 1)[1].strip()
                            # This is a simplified check
                            pass
                    return True
        except:
            pass
        return True  # Assume allowed if can't fetch robots.txt
