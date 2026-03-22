"""
Matching engine for GSoC project recommendations.
"""
import logging
import time
from typing import List, Optional, Dict, Any
import numpy as np

from config import settings
from matching.embeddings import generate_user_embedding, get_embedding_model
from matching.faiss_index import get_faiss_index, build_faiss_index_from_db
from models.database import SessionLocal, Project, Organization
from cache.redis_client import cache_get, cache_set

logger = logging.getLogger(__name__)


class MatchingEngine:
    """Main matching engine for project recommendations."""

    def __init__(self):
        self.initialized = False
        self.faiss_index = get_faiss_index()
        self.embedding_model = get_embedding_model()

    async def initialize(self):
        """Initialize the matching engine."""
        logger.info("Initializing matching engine...")

        # Load embedding model
        self.embedding_model.load()

        # Try to load existing FAISS index
        if not self.faiss_index.load():
            logger.warning("No existing FAISS index found. Building from database...")
            build_faiss_index_from_db()

        self.initialized = True
        logger.info("Matching engine initialized")

    async def close(self):
        """Cleanup resources."""
        logger.info("Matching engine closed")

    async def find_matches(
        self,
        interests: str,
        skills: List[str],
        work_type: Optional[str],
        top_k: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Find matching projects for a user.

        Args:
            interests: User interests description
            skills: List of user skills
            work_type: Optional work type filter
            top_k: Number of results to return

        Returns:
            List of matched projects with scores
        """
        start_time = time.time()

        # Generate user embedding
        user_embedding = generate_user_embedding(interests, skills)

        # FAISS search - get top 100 candidates
        project_ids, similarities = self.faiss_index.search(
            user_embedding,
            top_k=settings.MATCHING_TOP_K
        )

        # Fetch projects from database
        db = SessionLocal()
        try:
            projects = (
                db.query(Project, Organization)
                .join(Organization)
                .filter(Project.id.in_(project_ids))
                .all()
            )

            # Create project lookup
            project_map = {p.Project.id: (p.Project, p.Organization) for p in projects}

            # Calculate skill overlap and rerank
            results = []
            for proj_id, similarity in zip(project_ids, similarities):
                if proj_id not in project_map:
                    continue

                project, org = project_map[proj_id]

                # Filter by work_type if specified
                if work_type:
                    # Simple keyword matching in title/description
                    work_keywords = {
                        'backend': ['backend', 'server', 'api', 'database'],
                        'frontend': ['frontend', 'ui', 'react', 'vue', 'css'],
                        'systems': ['kernel', 'systems', 'low-level', 'c', 'rust'],
                        'mobile': ['mobile', 'ios', 'android', 'flutter'],
                        'data': ['data', 'ml', 'pipeline', 'etl'],
                        'ml': ['ml', 'machine learning', 'deep learning', 'nlp']
                    }

                    keywords = work_keywords.get(work_type, [])
                    text = f"{project.title} {project.description or ''}".lower()
                    if not any(kw in text for kw in keywords):
                        continue

                # Calculate skill overlap
                project_skills = set(project.skills or [])
                user_skills = set(skills)
                skill_overlap = len(project_skills & user_skills) / max(len(project_skills), 1)

                # Final score: weighted combination
                final_score = 0.7 * similarity + 0.3 * skill_overlap

                # Find matched skills
                matched_skills = list(project_skills & user_skills)

                results.append({
                    'project': project,
                    'organization': org,
                    'similarity': similarity,
                    'skill_overlap': skill_overlap,
                    'final_score': final_score,
                    'matched_skills': matched_skills
                })

            # Sort by final score and take top_k
            results.sort(key=lambda x: x['final_score'], reverse=True)
            results = results[:top_k]

            # Format response
            formatted_results = []
            for i, r in enumerate(results):
                proj = r['project']
                org = r['organization']

                formatted_results.append({
                    'rank': i + 1,
                    'match_score': round(r['final_score'] * 100, 1),
                    'organization': org.name,
                    'project_title': proj.title,
                    'description': proj.description[:300] if proj.description else '',
                    'skills': proj.skills or [],
                    'matched_skills': r['matched_skills'],
                    'url': proj.url or org.gsoc_page_url or '',
                    'difficulty': proj.difficulty,
                    'project_id': proj.id
                })

            elapsed_ms = (time.time() - start_time) * 1000
            logger.info(f"Found {len(formatted_results)} matches in {elapsed_ms:.2f}ms")

            return formatted_results

        finally:
            db.close()

    async def rebuild_index(self):
        """Force rebuild of FAISS index."""
        logger.info("Rebuilding FAISS index...")
        build_faiss_index_from_db()
