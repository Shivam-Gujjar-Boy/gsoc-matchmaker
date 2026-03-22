"""
Pytest configuration and fixtures.
"""
import pytest
import os
import asyncio


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_db_url():
    """Test database URL."""
    return "postgresql://test_user:test_pass@localhost:5432/test_gsoc"


@pytest.fixture
def mock_org_data():
    """Sample organization data for testing."""
    return {
        "org_name": "Test Organization",
        "gsoc_page_url": "https://summerofcode.withgoogle.com/organizations/test",
        "contribution_guide_url": "https://test.org/gsoc",
        "known_patterns": ["/gsoc/2026/ideas"],
        "platform_type": "custom_website"
    }


@pytest.fixture
def mock_project_data():
    """Sample project data for testing."""
    return {
        "title": "Test Project",
        "description": "A test project for GSoC",
        "skills": ["Python", "JavaScript", "React"],
        "difficulty": "intermediate",
        "mentors": ["John Doe", "Jane Smith"],
        "url": "https://test.org/project"
    }


@pytest.fixture
def sample_resume_text():
    """Sample resume text for testing."""
    return """
    John Doe
    Software Engineer

    Experience:
    - Developed web applications using Python, JavaScript, and React
    - Built ML models with TensorFlow and scikit-learn
    - Managed PostgreSQL databases

    Education:
    BS Computer Science

    Skills:
    Programming: Python, Java, C++, Rust, JavaScript, TypeScript
    Frameworks: React, Django, Flask, FastAPI
    ML: TensorFlow, PyTorch, scikit-learn
    Databases: PostgreSQL, MySQL, MongoDB, Redis
    """
