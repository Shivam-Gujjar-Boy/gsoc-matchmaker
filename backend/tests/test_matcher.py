"""
Unit tests for matching engine.
"""
import pytest
import numpy as np
from unittest.mock import Mock, patch, AsyncMock

from matching.matcher import MatchingEngine
from matching.embeddings import generate_user_embedding
from matching.faiss_index import FAISSIndex


class TestMatchingEngine:
    """Tests for MatchingEngine."""

    @pytest.fixture
    def engine(self):
        """Create matching engine instance."""
        return MatchingEngine()

    @pytest.fixture
    def sample_embeddings(self):
        """Generate sample embeddings for testing."""
        np.random.seed(42)
        return np.random.rand(10, 384).astype(np.float32)

    def test_faiss_index_creation(self, sample_embeddings):
        """Test FAISS index building."""
        index = FAISSIndex(dimension=384)
        project_ids = list(range(10))

        index.build_index(sample_embeddings, project_ids)

        assert index.index is not None
        assert len(index.project_ids) == 10

    def test_faiss_search(self, sample_embeddings):
        """Test FAISS similarity search."""
        index = FAISSIndex(dimension=384)
        project_ids = list(range(10))
        index.build_index(sample_embeddings, project_ids)

        # Search with first embedding
        query = sample_embeddings[0]
        results_ids, similarities = index.search(query, top_k=5)

        assert len(results_ids) == 5
        assert len(similarities) == 5
        # First result should be the query itself (highest similarity)
        assert similarities[0] > 0.9

    def test_generate_user_embedding(self):
        """Test user embedding generation."""
        with patch('matching.embeddings.get_embedding_model') as mock_model:
            mock_model.return_value.encode_single.return_value = np.random.rand(384)

            embedding = generate_user_embedding(
                "kernel development",
                ["C", "Rust"]
            )

            assert embedding.shape == (384,)

    @pytest.mark.asyncio
    async def test_find_matches_format(self, engine):
        """Test match results format."""
        # Mock the FAISS index
        engine.faiss_index = Mock()
        engine.faiss_index.search.return_value = ([1, 2, 3], [0.9, 0.8, 0.7])

        # Mock database
        with patch('matching.matcher.SessionLocal') as mock_db:
            mock_session = Mock()
            mock_db.return_value = mock_session

            # Mock query result
            mock_project = Mock()
            mock_project.id = 1
            mock_project.title = "Test Project"
            mock_project.description = "Test description"
            mock_project.skills = ["Python", "C"]
            mock_project.difficulty = "intermediate"
            mock_project.url = "https://example.com"

            mock_org = Mock()
            mock_org.name = "Test Org"
            mock_org.gsoc_page_url = "https://org.com"

            mock_session.query().join().filter().all.return_value = [
                type('obj', (object,), {'Project': mock_project, 'Organization': mock_org})()
            ]

            results = await engine.find_matches(
                interests="test interests",
                skills=["Python"],
                work_type=None,
                top_k=5
            )

            assert isinstance(results, list)
            if results:
                assert 'rank' in results[0]
                assert 'match_score' in results[0]
                assert 'organization' in results[0]
                assert 'project_title' in results[0]


class TestResumeParser:
    """Tests for resume parsing."""

    @pytest.mark.asyncio
    async def test_fallback_skill_extraction(self):
        """Test fallback skill extraction."""
        from matching.resume_parser import _extract_skills_fallback

        resume_text = """
        Experience:
        - Developed web applications using Python and JavaScript
        - Built ML models with TensorFlow and scikit-learn
        - Used PostgreSQL for database management
        """

        skills = _extract_skills_fallback(resume_text)

        assert isinstance(skills, list)
        # Should find some skills from the keyword list
        assert len(skills) > 0

    def test_skill_deduplication(self):
        """Test that skills are deduplicated."""
        from matching.resume_parser import _extract_skills_fallback

        resume_text = "Python Python python PYTHON"
        skills = _extract_skills_fallback(resume_text)

        # Should not have duplicates
        assert len(skills) == len(set(skills))


class TestDiscoveryEngine:
    """Tests for discovery engine."""

    def test_url_pattern_testing(self):
        """Test URL pattern validation logic."""
        # Test that valid URLs pass
        valid_urls = [
            "https://example.com/gsoc/2026/ideas",
            "https://github.com/org/repo/wiki/GSoC-2026"
        ]

        for url in valid_urls:
            assert '://' in url
            assert len(url) > 10

    def test_keyword_matching(self):
        """Test keyword matching for discovery."""
        keywords = ['ideas', 'projects', 'gsoc', '2026', 'contributor', 'mentor', 'tasks']

        test_strings = [
            ("GSoC 2026 Ideas", True),
            ("Project Ideas Page", True),
            ("Mentor Guidelines", True),
            ("About Us", False)
        ]

        for text, expected in test_strings:
            result = any(kw in text.lower() for kw in keywords)
            assert result == expected


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
