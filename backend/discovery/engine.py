"""
Discovery engine for finding GSoC project ideas pages.
"""
import asyncio
import hashlib
import json
import logging
import time
from pathlib import Path
from typing import List, Optional, Dict, Any
from urllib.parse import urlparse, urljoin

import aiohttp
from aiohttp_retry import RetryClient, ExponentialRetry
from bs4 import BeautifulSoup

from config import settings
from models.database import SessionLocal, Organization, Project
from cache.redis_client import get_redis_client
from discovery.github import GitHubScraper
from discovery.web_scraper import WebScraper
from discovery.llm_extractor import LLMExtractor

logger = logging.getLogger(__name__)


class DiscoveryEngine:
    """
    Discovers project ideas pages for GSoC organizations.

    Uses priority-based discovery:
    1. Known patterns (fastest)
    2. Cached results
    3. Contribution guide parsing
    4. GitHub API
    5. LLM extraction (last resort)
    """

    def __init__(self):
        self.session: Optional[aiohttp.ClientSession] = None
        self.github_scraper = GitHubScraper()
        self.web_scraper = WebScraper()
        self.llm_extractor = LLMExtractor()
        self.redis = None

    async def initialize(self):
        """Initialize HTTP session and Redis."""
        retry_options = ExponentialRetry(
            attempts=settings.MAX_RETRIES,
            start_timeout=0.5
        )
        self.session = aiohttp.ClientSession(
            headers={
                'User-Agent': 'Mozilla/5.0 (compatible; GSoC-Matchmaker/1.0)'
            },
            timeout=aiohttp.ClientTimeout(total=30)
        )
        self.redis = await get_redis_client()
        logger.info("Discovery engine initialized")

    async def close(self):
        """Cleanup resources."""
        if self.session:
            await self.session.close()
        logger.info("Discovery engine closed")

    async def discover_organization(self, org: Organization) -> Optional[str]:
        """
        Discover project ideas page URL for an organization.

        Returns the discovered URL or None if discovery failed.
        """
        org_name = org.name
        contribution_url = org.contribution_guide_url
        known_patterns = json.loads(org.known_patterns or '[]')

        logger.info(f"Discovering projects for {org_name}")

        # Priority 1: Check cache
        cache_key = f"discovery:{org.id}"
        cached_url = await self.redis.get(cache_key)
        if cached_url:
            logger.info(f"Cache hit for {org_name}: {cached_url}")
            return cached_url

        # Priority 2: Try known patterns
        if known_patterns and contribution_url:
            domain = urlparse(contribution_url).netloc
            for pattern in known_patterns:
                candidate_url = f"https://{domain}{pattern}"
                if await self._test_url(candidate_url):
                    logger.info(f"Found via known pattern: {candidate_url}")
                    await self._cache_discovery(org.id, candidate_url)
                    return candidate_url

        # Priority 3: Parse contribution guide for links
        if contribution_url:
            found_url = await self._parse_contribution_guide(contribution_url)
            if found_url:
                logger.info(f"Found via contribution guide parsing: {found_url}")
                await self._cache_discovery(org.id, found_url)
                return found_url

        # Priority 4: GitHub API (if platform is github_wiki or github_repo)
        if org.platform_type in ['github_wiki', 'github_repo']:
            github_url = await self.github_scraper.find_projects_page(org)
            if github_url:
                logger.info(f"Found via GitHub API: {github_url}")
                await self._cache_discovery(org.id, github_url)
                return github_url

        # Priority 5: LLM extraction
        if contribution_url:
            try:
                content = await self.web_scraper.fetch_page(contribution_url)
                if content:
                    llm_url = await self.llm_extractor.extract_projects_url(
                        org_name, content
                    )
                    if llm_url and await self._test_url(llm_url):
                        logger.info(f"Found via LLM: {llm_url}")
                        await self._cache_discovery(org.id, llm_url)
                        return llm_url
            except Exception as e:
                logger.warning(f"LLM extraction failed for {org_name}: {e}")

        logger.warning(f"Could not discover projects page for {org_name}")
        return None

    async def _test_url(self, url: str) -> bool:
        """Test if URL returns valid content."""
        try:
            async with self.session.get(url) as response:
                return response.status == 200
        except:
            return False

    async def _parse_contribution_guide(self, url: str) -> Optional[str]:
        """Parse contribution guide HTML for project ideas links."""
        keywords = ['ideas', 'projects', 'gsoc', '2026', 'contributor', 'mentor', 'tasks']

        try:
            content = await self.web_scraper.fetch_page(url)
            if not content:
                return None

            soup = BeautifulSoup(content, 'html.parser')

            # Find all links
            for link in soup.find_all('a', href=True):
                href = link['href']
                text = link.get_text().lower()

                # Check if link contains relevant keywords
                if any(kw in text or kw in href.lower() for kw in keywords):
                    # Make absolute URL
                    absolute_url = urljoin(url, href)
                    if await self._test_url(absolute_url):
                        return absolute_url

            # Also check for URLs in content text
            import re
            urls = re.findall(r'https?://[^\s<>"{}|\\^`\[\]]+', content)
            for found_url in urls:
                if any(kw in found_url.lower() for kw in keywords):
                    if await self._test_url(found_url):
                        return found_url

        except Exception as e:
            logger.error(f"Error parsing contribution guide: {e}")

        return None

    async def _cache_discovery(self, org_id: int, url: str):
        """Cache discovery result."""
        await self.redis.setex(
            f"discovery:{org_id}",
            settings.DISCOVERY_CACHE_TTL_SECONDS,
            url
        )

        # Update database
        db = SessionLocal()
        try:
            org = db.query(Organization).filter(Organization.id == org_id).first()
            if org:
                org.projects_url = url
                org.discovery_success = 1
                org.discovered_at = time.time()
                db.commit()
        finally:
            db.close()

    async def run_full_discovery(self, org_ids: Optional[List[int]] = None):
        """
        Run discovery for all organizations or specific IDs.

        Args:
            org_ids: Optional list of organization IDs to process
        """
        db = SessionLocal()
        try:
            if org_ids:
                orgs = db.query(Organization).filter(Organization.id.in_(org_ids)).all()
            else:
                orgs = db.query(Organization).all()

            logger.info(f"Starting discovery for {len(orgs)} organizations")

            # Process in batches
            batch_size = settings.DISCOVERY_BATCH_SIZE
            for i in range(0, len(orgs), batch_size):
                batch = orgs[i:i + batch_size]
                tasks = [self.discover_organization(org) for org in batch]
                await asyncio.gather(*tasks, return_exceptions=True)

                logger.info(f"Completed batch {i // batch_size + 1}/{(len(orgs) + batch_size - 1) // batch_size}")

            logger.info("Full discovery completed")

        finally:
            db.close()

    async def scrape_and_extract_projects(self, org: Organization) -> List[Dict]:
        """
        Scrape projects page and extract project ideas.

        Returns list of projects with title, description, skills, etc.
        """
        if not org.projects_url:
            logger.warning(f"No projects URL for {org.name}")
            return []

        logger.info(f"Scraping projects for {org.name} from {org.projects_url}")

        # Choose scraper based on platform
        if org.platform_type in ['github_wiki', 'github_repo']:
            content = await self.github_scraper.fetch_repo_content(org)
        else:
            content = await self.web_scraper.fetch_page(org.projects_url)

        if not content:
            logger.warning(f"No content fetched for {org.name}")
            return []

        # Use LLM to extract structured projects
        projects = await self.llm_extractor.extract_projects(
            org.name, content
        )

        # Store in database
        db = SessionLocal()
        try:
            for proj_data in projects:
                project = Project(
                    org_id=org.id,
                    title=proj_data.get('title', ''),
                    description=proj_data.get('description', ''),
                    skills=proj_data.get('skills', []),
                    difficulty=proj_data.get('difficulty'),
                    mentors=proj_data.get('mentors', []),
                    url=proj_data.get('url', org.projects_url)
                )
                db.add(project)

            db.commit()
            logger.info(f"Stored {len(projects)} projects for {org.name}")

        except Exception as e:
            db.rollback()
            logger.error(f"Error storing projects: {e}")
        finally:
            db.close()

        return projects
