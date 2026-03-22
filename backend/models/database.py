"""
Database models for GSoC Matchmaker.
"""
from datetime import datetime
from typing import List, Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, ARRAY, Enum, create_engine
from sqlalchemy.orm import relationship, declarative_base, sessionmaker
from pgvector.sqlalchemy import Vector
import enum

from config import settings

Base = declarative_base()


class PlatformType(str, enum.Enum):
    """Platform types for organization pages."""
    github_wiki = "github_wiki"
    github_repo = "github_repo"
    custom_website = "custom_website"
    notion = "notion"
    unknown = "unknown"


class Difficulty(str, enum.Enum):
    """Project difficulty levels."""
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class Organization(Base):
    """GSoC organization model."""
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    gsoc_page_url = Column(Text)
    contribution_guide_url = Column(Text)
    projects_url = Column(Text)
    platform_type = Column(String(50))

    # Known URL patterns to try
    known_patterns = Column(Text)  # Stored as JSON array

    # Discovery metadata
    discovered_at = Column(DateTime, nullable=True)
    discovery_success = Column(Integer, default=0)  # 0=failed, 1=success

    # Relationships
    projects = relationship("Project", back_populates="organization", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Organization(id={self.id}, name='{self.name}')>"


class Project(Base):
    """GSoC project idea model."""
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True)
    org_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)

    # Project details
    title = Column(String(500), nullable=False, index=True)
    description = Column(Text)
    skills = Column(ARRAY(String))  # Array of skill strings
    difficulty = Column(String(20))
    mentors = Column(ARRAY(String))
    url = Column(Text)

    # Embedding for semantic search
    embedding = Column(Vector(384))

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    organization = relationship("Organization", back_populates="projects")

    def __repr__(self):
        return f"<Project(id={self.id}, title='{self.title}', org_id={self.org_id})>"


def init_db():
    """Initialize database tables."""
    engine = create_engine(settings.DATABASE_URL)
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine)
