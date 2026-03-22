"""
GSoC Matchmaker - FastAPI Application
"""
import asyncio
import hashlib
import json
import time
import logging
from contextlib import asynccontextmanager
from typing import List, Optional
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from config import settings
from models.database import Base, Organization, Project, SessionLocal
from cache.redis_client import get_redis_client
from matching.matcher import MatchingEngine
from matching.resume_parser import parse_resume
from discovery.engine import DiscoveryEngine

# Configure structured logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=getattr(logging, settings.LOG_LEVEL)
)
logger = logging.getLogger(__name__)


# Global engine instance
matching_engine: Optional[MatchingEngine] = None
discovery_engine: Optional[DiscoveryEngine] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting GSoC Matchmaker...")

    # Initialize Redis
    redis = await get_redis_client()
    logger.info("Redis connected")

    # Initialize matching engine
    global matching_engine
    matching_engine = MatchingEngine()
    await matching_engine.initialize()
    logger.info("Matching engine initialized")

    # Initialize discovery engine
    global discovery_engine
    discovery_engine = DiscoveryEngine()
    logger.info("Discovery engine initialized")

    yield

    # Shutdown
    logger.info("Shutting down GSoC Matchmaker...")
    await matching_engine.close()


app = FastAPI(
    title="GSoC Matchmaker",
    description="Match GSoC contributors with suitable projects",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class SkillInput(BaseModel):
    """User skills input."""
    skills: List[str] = Field(..., description="List of user skills")


class MatchRequest(BaseModel):
    """Match request payload."""
    interests: str = Field(..., description="User interests description")
    skills: List[str] = Field(..., description="User skills")
    work_type: Optional[str] = Field(None, description="Work type preference")


class ProjectMatch(BaseModel):
    """Matched project response."""
    rank: int
    match_score: float
    organization: str
    project_title: str
    description: str
    skills: List[str]
    matched_skills: List[str]
    url: str
    difficulty: Optional[str]
    project_id: int


class MatchResponse(BaseModel):
    """Match response."""
    matches: List[ProjectMatch]
    total_matches: int
    query_time_ms: float


class OrganizationResponse(BaseModel):
    """Organization list response."""
    organizations: List[dict]
    total: int


class ProjectResponse(BaseModel):
    """Project details response."""
    id: int
    title: str
    description: str
    skills: List[str]
    difficulty: Optional[str]
    mentors: List[str]
    url: str
    organization: str
    organization_url: str


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    database: str
    redis: str
    faiss_index: str


# Database dependency
def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# API Routes

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    from sqlalchemy import text

    db_status = "ok"
    redis_status = "ok"
    faiss_status = "ok"

    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception as e:
        db_status = f"error: {str(e)}"
        logger.error(f"Database health check failed: {e}")

    try:
        redis = await get_redis_client()
        await redis.ping()
    except Exception as e:
        redis_status = f"error: {str(e)}"
        logger.error(f"Redis health check failed: {e}")

    # Check FAISS index exists
    faiss_path = Path("data/faiss_index.bin")
    if not faiss_path.exists():
        faiss_status = "not_built"

    return HealthResponse(
        status="healthy" if all(s == "ok" for s in [db_status, redis_status]) else "degraded",
        database=db_status,
        redis=redis_status,
        faiss_index=faiss_status
    )


@app.get("/api/orgs", response_model=OrganizationResponse)
async def list_organizations(
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0)
):
    """List all GSoC organizations."""
    db = SessionLocal()
    try:
        orgs = db.query(Organization).offset(offset).limit(limit).all()
        total = db.query(Organization).count()

        return {
            "organizations": [
                {
                    "id": org.id,
                    "name": org.name,
                    "projects_url": org.projects_url,
                    "platform_type": org.platform_type,
                    "project_count": len(org.projects) if hasattr(org, 'projects') else 0
                }
                for org in orgs
            ],
            "total": total
        }
    finally:
        db.close()


@app.get("/api/orgs/{org_id}/projects", response_model=List[ProjectResponse])
async def get_org_projects(org_id: int):
    """Get all projects for an organization."""
    db = SessionLocal()
    try:
        org = db.query(Organization).filter(Organization.id == org_id).first()
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")

        projects = db.query(Project).filter(Project.org_id == org_id).all()

        return [
            {
                "id": p.id,
                "title": p.title,
                "description": p.description[:500] if p.description else "",
                "skills": p.skills or [],
                "difficulty": p.difficulty,
                "mentors": p.mentors or [],
                "url": p.url or "",
                "organization": org.name,
                "organization_url": org.gsoc_page_url or ""
            }
            for p in projects
        ]
    finally:
        db.close()


@app.get("/api/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: int):
    """Get full project details."""
    db = SessionLocal()
    try:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")

        org = db.query(Organization).filter(Organization.id == project.org_id).first()

        return {
            "id": project.id,
            "title": project.title,
            "description": project.description or "",
            "skills": project.skills or [],
            "difficulty": project.difficulty,
            "mentors": project.mentors or [],
            "url": project.url or "",
            "organization": org.name if org else "",
            "organization_url": org.gsoc_page_url if org else ""
        }
    finally:
        db.close()


@app.post("/api/match", response_model=MatchResponse)
async def match_projects(request: MatchRequest):
    """Match user with suitable GSoC projects."""
    start_time = time.time()

    # Generate cache key
    cache_key = hashlib.md5(
        f"{request.interests}:{','.join(sorted(request.skills))}:{request.work_type or ''}".encode()
    ).hexdigest()

    # Check cache
    redis = await get_redis_client()
    cached = await redis.get(f"match:{cache_key}")

    if cached:
        logger.info(f"Cache hit for match query")
        return JSONResponse(content=json.loads(cached))

    # Generate user embedding and find matches
    if not matching_engine:
        raise HTTPException(status_code=503, detail="Matching engine not initialized")

    matches = await matching_engine.find_matches(
        interests=request.interests,
        skills=request.skills,
        work_type=request.work_type,
        top_k=settings.MATCHING_RETURN_K
    )

    # Format response
    query_time_ms = (time.time() - start_time) * 1000

    response_data = {
        "matches": matches,
        "total_matches": len(matches),
        "query_time_ms": round(query_time_ms, 2)
    }

    # Cache for 1 hour
    await redis.setex(f"match:{cache_key}", settings.QUERY_CACHE_TTL_SECONDS, json.dumps(response_data))

    logger.info(f"Match query completed in {query_time_ms:.2f}ms")

    return JSONResponse(content=response_data)


@app.post("/api/match-with-resume")
async def match_with_resume(
    interests: str = Form(...),
    skills: List[str] = Form(...),
    work_type: Optional[str] = Form(None),
    resume: UploadFile = File(...)
):
    """Match user with projects, extracting additional skills from resume."""
    if not resume.content_type in ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]:
        raise HTTPException(status_code=400, detail="Resume must be PDF or DOCX")

    # Parse resume
    resume_text = await parse_resume(resume)

    # Extract skills using LLM
    from matching.resume_parser import extract_skills_from_resume
    extracted_skills = await extract_skills_from_resume(resume_text)

    # Merge skills
    all_skills = list(set(skills + extracted_skills))

    # Perform matching
    request = MatchRequest(
        interests=interests,
        skills=all_skills,
        work_type=work_type
    )

    return await match_projects(request)


@app.post("/api/admin/refresh")
async def trigger_refresh():
    """Manually trigger full re-crawl of all organizations."""
    if not discovery_engine:
        raise HTTPException(status_code=503, detail="Discovery engine not initialized")

    logger.info("Starting full organization refresh...")

    # Run discovery in background
    asyncio.create_task(discovery_engine.run_full_discovery())

    return {"status": "refresh_started", "message": "Full crawl initiated in background"}


@app.post("/api/admin/seed")
async def seed_sample_data():
    """Seed database with sample organization data."""
    db = SessionLocal()
    try:
        # Load orgs config
        config_path = Path("data/orgs_config.json")
        if not config_path.exists():
            raise HTTPException(status_code=404, detail="orgs_config.json not found")

        with open(config_path) as f:
            config = json.load(f)

        # Insert organizations
        for org_data in config.get("organizations", [])[:10]:  # Seed first 10
            org = Organization(
                name=org_data["org_name"],
                gsoc_page_url=org_data.get("gsoc_page_url"),
                contribution_guide_url=org_data.get("contribution_guide_url"),
                platform_type=org_data.get("platform_type", "unknown"),
                known_patterns=json.dumps(org_data.get("known_patterns", []))
            )
            db.add(org)

        db.commit()
        logger.info("Seeded 10 sample organizations")

        return {"status": "success", "seeded": 10}
    except Exception as e:
        db.rollback()
        logger.error(f"Seed failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.HOST, port=settings.PORT, workers=settings.WORKERS)
