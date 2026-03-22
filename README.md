# GSoC Project Matchmaker

A high-performance web application that matches GSoC contributors with suitable projects across all 185 GSoC 2026 organizations.

## Features

- **Intelligent Discovery**: Automatically finds project ideas pages from organization contribution guides
- **Semantic Matching**: Uses sentence embeddings (384-dim) for semantic similarity search
- **Skill Overlap Scoring**: Reranks results based on skill match percentage
- **Resume Parsing**: Extracts skills from uploaded PDF/DOCX resumes using LLM
- **Fast Queries**: Returns matches in <200ms using FAISS index
- **Caching**: Multi-level caching with Redis for discovery, projects, and query results

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Frontend  │────▶│  FastAPI     │────▶│  PostgreSQL │
│   (React)   │     │  Backend     │     │  + pgvector │
└─────────────┘     └──────────────┘     └─────────────┘
                          │                    │
                          ▼                    ▼
                     ┌──────────────┐     ┌─────────────┐
                     │   Redis      │     │   FAISS     │
                     │   Cache      │     │   Index     │
                     └──────────────┘     └─────────────┘
                          ▲
                          │
                     ┌──────────────┐
                     │  Discovery   │
                     │  Engine      │
                     └──────────────┘
                          │
                          ▼
                     ┌──────────────┐
                     │  LLM (GPT)   │
                     │  Extraction  │
                     └──────────────┘
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- GitHub token (optional, for GitHub API access)
- OpenAI API key (optional, for LLM features)

### 1. Clone and Configure

```bash
cd gsoc-matchmaker

# Create .env file
cat > .env << EOF
GITHUB_TOKEN=your_github_token
OPENAI_API_KEY=your_openai_key
DATABASE_URL=postgresql://gsoc_user:gsoc_password@postgres/gsoc
REDIS_URL=redis://redis:6379
EOF
```

### 2. Start with Docker

```bash
docker-compose up -d
```

### 3. Seed sample data

```bash
curl -X POST http://localhost:8000/api/admin/seed
```

### 4. Open the frontend

```bash
cd frontend
npm install
npm start
```

Then open http://localhost:3000

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/api/orgs` | GET | List organizations |
| `/api/orgs/{id}/projects` | GET | Get org's projects |
| `/api/projects/{id}` | GET | Get project details |
| `/api/match` | POST | Find matches |
| `/api/match-with-resume` | POST | Match with resume upload |
| `/api/admin/refresh` | POST | Trigger full re-crawl |
| `/api/admin/seed` | POST | Seed sample data |

### Match Request

```json
POST /api/match
{
  "interests": "I like kernel development and systems programming",
  "skills": ["C++", "Rust", "Python"],
  "work_type": "backend"
}
```

### Match Response

```json
{
  "matches": [
    {
      "rank": 1,
      "match_score": 92.5,
      "organization": "Haiku",
      "project_title": "Improve BFS Filesystem Performance",
      "description": "Optimize the BFS filesystem...",
      "skills": ["C++", "Kernel", "Filesystems"],
      "matched_skills": ["C++", "Kernel"],
      "url": "https://...",
      "difficulty": "intermediate",
      "project_id": 123
    }
  ],
  "total_matches": 20,
  "query_time_ms": 156
}
```

## Project Structure

```
gsoc-matchmaker/
├── backend/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings
│   ├── models/
│   │   └── database.py      # SQLAlchemy models
│   ├── cache/
│   │   └── redis_client.py  # Redis layer
│   ├── matching/
│   │   ├── matcher.py       # Matching engine
│   │   ├── embeddings.py    # Sentence transformers
│   │   ├── faiss_index.py   # FAISS management
│   │   └── resume_parser.py # Resume parsing
│   └── discovery/
│       ├── engine.py        # Discovery orchestration
│       ├── github.py        # GitHub API
│       ├── web_scraper.py   # Web scraping
│       └── llm_extractor.py # LLM extraction
├── frontend/
│   ├── src/
│   │   ├── App.js           # Main React component
│   │   ├── App.css          # Styles
│   │   └── index.js         # Entry point
│   └── package.json
├── data/
│   ├── orgs_config.json     # Organization config
│   └── faiss_index.bin      # Generated index
├── logs/
├── docker-compose.yml
├── Dockerfile
└── README.md
```

## Discovery Pipeline

The discovery engine finds project ideas pages using priority-based approach:

1. **Known Patterns**: Test common URL patterns (fastest)
2. **Cache**: Check Redis for previous discoveries
3. **HTML Parsing**: Parse contribution guide for relevant links
4. **GitHub API**: Search repos for gsoc/ideas files
5. **LLM**: Analyze page content to suggest URL (last resort)

## Matching Pipeline

1. **User Embedding**: Combine interests + skills → 384-dim vector
2. **FAISS Search**: Retrieve top 100 candidates (cosine similarity)
3. **Filter**: Apply work_type filter if specified
4. **Skill Overlap**: Calculate overlap score
5. **Rerank**: Final score = 0.7 × similarity + 0.3 × skill_overlap
6. **Return**: Top 20 matches with explanations

## Performance Targets

| Metric | Target |
|--------|--------|
| Full crawl (185 orgs) | <5 minutes |
| User query response | <200ms |
| API uptime | 99.9% |
| Discovery success rate | 95%+ |

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection | - |
| `REDIS_URL` | Redis connection | - |
| `GITHUB_TOKEN` | GitHub API token | - |
| `OPENAI_API_KEY` | OpenAI API key | - |
| `SENTENCE_TRANSFORMER_MODEL` | Embedding model | all-MiniLM-L6-v2 |
| `OPENAI_MODEL` | LLM model | gpt-4o-mini |
| `CRAWL_INTERVAL_HOURS` | Re-crawl interval | 6 |
| `LOG_LEVEL` | Logging level | INFO |

## Testing

```bash
# Run backend tests
pytest backend/

# Run frontend tests
cd frontend && npm test
```

## License

MIT License
