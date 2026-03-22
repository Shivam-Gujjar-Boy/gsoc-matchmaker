"""
Resume parsing and skill extraction using LLM.
"""
import logging
import tempfile
from typing import List
from pypdf import PdfReader
import docx2txt
from openai import AsyncOpenAI

from config import settings

logger = logging.getLogger(__name__)


async def parse_resume(resume_file) -> str:
    """
    Extract text from uploaded resume file.

    Args:
        resume_file: FastAPI UploadFile object

    Returns:
        Extracted text from resume
    """
    content_type = resume_file.content_type

    if content_type == "application/pdf":
        return await _parse_pdf(resume_file)
    elif content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return await _parse_docx(resume_file)
    else:
        raise ValueError(f"Unsupported file type: {content_type}")


async def _parse_pdf(resume_file) -> str:
    """Parse PDF resume."""
    content = await resume_file.read()

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(content)
        f.seek(0)

        reader = PdfReader(f.name)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"

    return text.strip()


async def _parse_docx(resume_file) -> str:
    """Parse DOCX resume."""
    content = await resume_file.read()

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        f.write(content)
        f.seek(0)

        text = docx2txt.process(f.name)

    return text.strip()


async def extract_skills_from_resume(resume_text: str) -> List[str]:
    """
    Extract programming languages and technical skills from resume using LLM.

    Args:
        resume_text: Full text of resume

    Returns:
        List of extracted skills
    """
    if not settings.OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY not set, using fallback skill extraction")
        return _extract_skills_fallback(resume_text)

    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    prompt = """Extract all programming languages, frameworks, tools, and technical skills from this resume.
Return ONLY a JSON array of skill strings, nothing else.

Example format: ["Python", "JavaScript", "React", "PostgreSQL", "Docker"]

Resume text:
"""

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "Extract skills as a JSON array. Be concise."},
                {"role": "user", "content": prompt + resume_text[:4000]}  # Truncate to avoid token limits
            ],
            temperature=0.1,
            max_tokens=200
        )

        skills_text = response.choices[0].message.content.strip()

        # Parse JSON array
        import json
        skills = json.loads(skills_text)
        logger.info(f"Extracted {len(skills)} skills from resume")

        return skills

    except Exception as e:
        logger.error(f"LLM skill extraction failed: {e}")
        return _extract_skills_fallback(resume_text)


def _extract_skills_fallback(resume_text: str) -> List[str]:
    """
    Fallback skill extraction using keyword matching.

    Used when LLM is unavailable.
    """
    # Common programming/tech skills
    skill_keywords = [
        'Python', 'JavaScript', 'TypeScript', 'Java', 'C++', 'C', 'Rust', 'Go',
        'Ruby', 'Swift', 'Kotlin', 'Scala', 'R', 'MATLAB', 'SQL', 'NoSQL',
        'React', 'Vue', 'Angular', 'Svelte', 'Node.js', 'Django', 'Flask',
        'FastAPI', 'Spring', 'Rails', 'Express', 'Next.js', 'Nuxt',
        'TensorFlow', 'PyTorch', 'scikit-learn', 'Pandas', 'NumPy', 'Keras',
        'PostgreSQL', 'MySQL', 'MongoDB', 'Redis', 'Elasticsearch',
        'Docker', 'Kubernetes', 'AWS', 'GCP', 'Azure', 'Terraform',
        'Git', 'Linux', 'Bash', 'PowerShell', 'CI/CD', 'DevOps',
        'REST', 'GraphQL', 'gRPC', 'Microservices', 'Serverless',
        'Machine Learning', 'Deep Learning', 'NLP', 'Computer Vision',
        'Data Science', 'Data Engineering', 'MLOps', 'LLM'
    ]

    text_lower = resume_text.lower()
    found_skills = []

    for skill in skill_keywords:
        if skill.lower() in text_lower:
            found_skills.append(skill)

    logger.info(f"Fallback extraction found {len(found_skills)} skills")
    return found_skills
