"""
LLM-based extraction for finding project URLs and parsing project ideas.
"""
import json
import logging
from typing import List, Dict, Optional
from openai import AsyncOpenAI

from config import settings

logger = logging.getLogger(__name__)


class LLMExtractor:
    """Extract structured data using LLM."""

    def __init__(self):
        self.client: Optional[AsyncOpenAI] = None
        if settings.OPENAI_API_KEY:
            self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            logger.info("OpenAI client initialized")
        else:
            logger.warning("No OpenAI API key provided")

    async def extract_projects_url(
        self,
        org_name: str,
        page_content: str
    ) -> Optional[str]:
        """
        Use LLM to find the most likely project ideas page URL.

        Analyzes page content and suggests URL pattern.
        """
        if not self.client:
            return None

        prompt = f"""Analyze this GSoC organization page and suggest the most likely URL for their 2026 project ideas page.

Organization: {org_name}

Page content (first 3000 chars):
{page_content[:3000]}

Return ONLY the most likely URL path for project ideas (e.g., "/gsoc/2026/ideas" or a full URL).
If no likely URL can be determined, return null.

Base URL should be inferred from the content. Look for links containing:
- "ideas", "projects", "gsoc", "2026", "mentor", "contributor"
"""

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "Extract the project ideas URL. Return only the URL or null."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=100
            )

            result = response.choices[0].message.content.strip()

            if result and result.lower() != 'null':
                # Clean up the result
                url = result.strip('"\'')
                logger.info(f"LLM extracted URL: {url}")
                return url

        except Exception as e:
            logger.error(f"LLM URL extraction failed: {e}")

        return None

    async def extract_projects(
        self,
        org_name: str,
        content: str
    ) -> List[Dict]:
        """
        Extract all GSoC project ideas from scraped content.

        Returns structured list of projects.
        """
        if not self.client:
            logger.warning("No LLM client available, using fallback extraction")
            return self._extract_projects_fallback(content)

        prompt = f"""Extract all GSoC 2026 project ideas from this content.

Organization: {org_name}

Content:
{content[:8000]}  # Truncate to avoid token limits

Return a JSON array where each project has:
- title: string (project name)
- description: string (detailed description, max 500 chars)
- skills: array of strings (required technologies/skills)
- difficulty: "beginner", "intermediate", "advanced", or null
- mentors: array of strings (mentor names if available)
- url: string (direct link to project details, or null)

If information is missing, use null. Capture ALL projects from the content.

Return ONLY the JSON array, no other text.
"""

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": "Extract projects as JSON array. Be thorough."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=2000
            )

            result = response.choices[0].message.content.strip()

            # Parse JSON
            projects = json.loads(result)

            logger.info(f"Extracted {len(projects)} projects for {org_name}")
            return projects

        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}")
            return self._extract_projects_fallback(content)
        except Exception as e:
            logger.error(f"LLM project extraction failed: {e}")
            return []

    def _extract_projects_fallback(self, content: str) -> List[Dict]:
        """
        Fallback project extraction using pattern matching.

        Used when LLM is unavailable.
        """
        from bs4 import BeautifulSoup

        projects = []
        soup = BeautifulSoup(content, 'html.parser')

        # Look for headings that might indicate projects
        headings = soup.find_all(['h2', 'h3', 'h4'])

        for heading in headings:
            text = heading.get_text().strip()
            if any(kw in text.lower() for kw in ['project', 'idea', 'task', 'feature']):
                # Get content after heading
                content_div = heading.find_next_sibling()
                if content_div:
                    description = content_div.get_text()[:500]

                    projects.append({
                        'title': text,
                        'description': description,
                        'skills': [],
                        'difficulty': None,
                        'mentors': [],
                        'url': None
                    })

        logger.info(f"Fallback extraction found {len(projects)} projects")
        return projects
