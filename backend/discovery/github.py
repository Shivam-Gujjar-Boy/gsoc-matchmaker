"""
GitHub API integration for finding GSoC project pages.
"""
import logging
from typing import Optional, List, Dict
from github import Github

from config import settings
from models.database import Organization

logger = logging.getLogger(__name__)


class GitHubScraper:
    """Scraper for GitHub repositories and wikis."""

    def __init__(self):
        self.gh: Optional[Github] = None
        if settings.GITHUB_TOKEN:
            self.gh = Github(settings.GITHUB_TOKEN)
            logger.info("GitHub client initialized with token")
        else:
            logger.warning("No GitHub token provided, using unauthenticated access")
            self.gh = Github()

    async def find_projects_page(self, org: Organization) -> Optional[str]:
        """
        Find GSoC project ideas page in GitHub repo/wiki.

        Searches for common paths like:
        - gsoc/2026/ideas.md
        - docs/gsoc-2026.md
        - wiki/gsoc-2026
        - .github/gsoc/ideas.md
        """
        # Extract repo owner/name from contribution guide or known patterns
        repo_path = self._extract_repo_path(org)
        if not repo_path:
            return None

        try:
            repo = self.gh.get_repo(repo_path)

            # Search for GSoC-related directories
            search_paths = [
                'gsoc',
                'docs',
                '.github',
                'wiki',
                'GSoC',
                'GSoC/2026'
            ]

            for path in search_paths:
                try:
                    contents = repo.get_contents(path)
                    if isinstance(contents, list):
                        # Search inside directory
                        for item in contents:
                            if 'gsoc' in item.path.lower() or '2026' in item.path.lower():
                                if item.path.endswith('.md'):
                                    return f"https://github.com/{repo_path}/blob/main/{item.path}"
                except:
                    continue

            # Direct file searches
            gsoc_files = [
                'gsoc/2026/ideas.md',
                'gsoc-2026.md',
                'docs/gsoc-2026.md',
                'GSoC.md',
                'GSoC/ideas.md'
            ]

            for file_path in gsoc_files:
                try:
                    content = repo.get_contents(file_path)
                    return f"https://github.com/{repo_path}/blob/main/{file_path}"
                except:
                    continue

        except Exception as e:
            logger.error(f"GitHub search failed for {org.name}: {e}")

        return None

    async def fetch_repo_content(self, org: Organization) -> Optional[str]:
        """
        Fetch content from GitHub file/URL.

        Returns markdown content as text.
        """
        if not org.projects_url:
            return None

        # Parse GitHub URL
        if 'github.com' not in org.projects_url:
            return None

        # Extract repo path and file path
        parts = org.projects_url.split('/')
        if len(parts) < 7:
            return None

        owner = parts[3]
        repo_name = parts[4]
        file_path = '/'.join(parts[6:])  # Everything after 'blob/branch/'

        try:
            repo = self.gh.get_repo(f"{owner}/{repo_name}")
            content = repo.get_contents(file_path.replace('blob/main/', ''))

            # Decode content
            import base64
            decoded = base64.b64decode(content.content).decode('utf-8')
            return decoded

        except Exception as e:
            logger.error(f"Failed to fetch GitHub content: {e}")
            return None

    def _extract_repo_path(self, org: Organization) -> Optional[str]:
        """Extract GitHub repo path from organization data."""
        # Try contribution guide URL
        if org.contribution_guide_url:
            if 'github.com' in org.contribution_guide_url:
                parts = org.contribution_guide_url.split('/')
                if len(parts) >= 5:
                    return f"{parts[3]}/{parts[4]}"

        # Try known patterns
        if org.known_patterns:
            import json
            patterns = json.loads(org.known_patterns)
            for pattern in patterns:
                if 'github.com' in pattern:
                    parts = pattern.split('/')
                    if len(parts) >= 5:
                        return f"{parts[3]}/{parts[4]}"

        return None

    async def search_gsoc_files(self, query: str) -> List[Dict]:
        """
        Search GitHub for GSoC-related files.

        Uses GitHub code search API.
        """
        results = []

        try:
            search_query = f"{query} language:markdown path:gsoc"
            code_results = self.gh.search_code(search_query)

            for item in code_results[:20]:
                results.append({
                    'repo': item.repository.full_name,
                    'path': item.path,
                    'url': item.html_url
                })

        except Exception as e:
            logger.error(f"GitHub code search failed: {e}")

        return results
