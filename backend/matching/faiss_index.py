"""
FAISS index management for fast similarity search.
"""
import logging
import pickle
import faiss
import numpy as np
from pathlib import Path
from typing import List, Optional, Tuple
from datetime import datetime

from config import settings
from matching.embeddings import get_embedding_model

logger = logging.getLogger(__name__)


class FAISSIndex:
    """FAISS index wrapper for project embeddings."""

    def __init__(self, dimension: int = 384):
        self.dimension = dimension
        self.index: Optional[faiss.Index] = None
        self.project_ids: List[int] = []
        self.index_path = Path("data/faiss_index.bin")
        self.metadata_path = Path("data/faiss_metadata.pkl")

    def build_index(self, embeddings: np.ndarray, project_ids: List[int]):
        """
        Build a new FAISS index.

        Args:
            embeddings: Numpy array of embeddings (n_samples, dimension)
            project_ids: List of project IDs corresponding to embeddings
        """
        logger.info(f"Building FAISS index with {len(embeddings)} embeddings")

        # Use L2 index for cosine similarity (after normalization)
        self.index = faiss.IndexFlatL2(self.dimension)

        # Add embeddings to index
        self.index.add(embeddings.astype(np.float32))
        self.project_ids = project_ids

        logger.info("FAISS index built successfully")

    def save(self, path: Optional[Path] = None):
        """Save index to disk."""
        path = path or self.index_path
        path.parent.mkdir(parents=True, exist_ok=True)

        faiss.write_index(self.index, str(path))

        # Save metadata
        with open(self.metadata_path, 'wb') as f:
            pickle.dump({
                'project_ids': self.project_ids,
                'built_at': datetime.utcnow().isoformat()
            }, f)

        logger.info(f"Index saved to {path}")

    def load(self, path: Optional[Path] = None) -> bool:
        """Load index from disk."""
        path = path or self.index_path

        if not path.exists():
            logger.warning(f"Index file not found: {path}")
            return False

        self.index = faiss.read_index(str(path))

        # Load metadata
        with open(self.metadata_path, 'rb') as f:
            metadata = pickle.load(f)
            self.project_ids = metadata['project_ids']

        logger.info(f"Index loaded from {path}")
        return True

    def search(self, query_embedding: np.ndarray, top_k: int = 100) -> Tuple[List[int], List[float]]:
        """
        Search for similar embeddings.

        Args:
            query_embedding: Query embedding vector
            top_k: Number of results to return

        Returns:
            Tuple of (project_ids, distances)
        """
        if self.index is None:
            raise ValueError("Index not built or loaded")

        # Search
        query = query_embedding.reshape(1, -1).astype(np.float32)
        distances, indices = self.index.search(query, top_k)

        # Map indices to project IDs
        project_ids = [
            self.project_ids[i] if i < len(self.project_ids) else -1
            for i in indices[0]
        ]

        # Convert distances to cosine similarity (since we use L2 on normalized vectors)
        # cosine_sim = 1 - (l2_distance^2 / 2)
        similarities = [1 - (d / 2) for d in distances[0]]

        return project_ids, similarities

    def rebuild_index(self, embeddings: np.ndarray, project_ids: List[int]):
        """Rebuild index with new data."""
        self.build_index(embeddings, project_ids)
        self.save()


# Global index instance
_faiss_index = FAISSIndex()


def get_faiss_index() -> FAISSIndex:
    """Get the global FAISS index."""
    return _faiss_index


def build_faiss_index_from_db():
    """
    Build FAISS index from all projects in database.

    This should be called after initial data load or when projects are updated.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from models.database import Base, Project

    engine = create_engine(settings.DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Get all projects with embeddings
    projects = session.query(Project).filter(Project.embedding != None).all()

    if not projects:
        logger.warning("No projects with embeddings found")
        return

    # Extract embeddings and IDs
    embeddings = np.array([p.embedding for p in projects])
    project_ids = [p.id for p in projects]

    # Build and save index
    _faiss_index.build_index(embeddings, project_ids)
    _faiss_index.save()

    logger.info(f"Built FAISS index with {len(projects)} projects")

    session.close()
