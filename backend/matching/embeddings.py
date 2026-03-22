"""
Sentence transformers integration for generating embeddings.
"""
import logging
from typing import List, Optional
from sentence_transformers import SentenceTransformer
import numpy as np

from config import settings

logger = logging.getLogger(__name__)


class EmbeddingModel:
    """Wrapper for sentence-transformers model."""

    def __init__(self):
        self.model: Optional[SentenceTransformer] = None

    def load(self):
        """Load the sentence transformer model."""
        logger.info(f"Loading sentence transformer: {settings.SENTENCE_TRANSFORMER_MODEL}")
        self.model = SentenceTransformer(settings.SENTENCE_TRANSFORMER_MODEL)
        logger.info("Model loaded successfully")

    def encode(
        self,
        texts: List[str],
        batch_size: int = 32,
        normalize: bool = True
    ) -> np.ndarray:
        """
        Encode texts into embeddings.

        Args:
            texts: List of text strings to encode
            batch_size: Batch size for encoding
            normalize: Whether to normalize embeddings

        Returns:
            Numpy array of embeddings
        """
        if self.model is None:
            self.load()

        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=normalize,
            show_progress_bar=False
        )
        return embeddings

    def encode_single(self, text: str) -> np.ndarray:
        """Encode a single text string."""
        return self.encode([text])[0]


# Global model instance
_embedding_model = EmbeddingModel()


def get_embedding_model() -> EmbeddingModel:
    """Get the global embedding model."""
    return _embedding_model


def generate_project_embedding(title: str, description: str, skills: List[str]) -> np.ndarray:
    """
    Generate embedding for a project.

    Combines title, description, and skills into a single text for embedding.
    """
    # Combine all text
    combined = f"{title} {description or ''} {' '.join(skills or [])}"
    return get_embedding_model().encode_single(combined)


def generate_user_embedding(interests: str, skills: List[str]) -> np.ndarray:
    """
    Generate embedding for a user query.

    Combines interests and skills into a single text for embedding.
    """
    combined = f"{interests} {' '.join(skills)}"
    return get_embedding_model().encode_single(combined)
