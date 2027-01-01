# SmartScrape — AI Web Scraper & Analyzer

An intelligent web scraping platform with AI-powered content analysis. Scrape any website, extract structured data with CSS selectors or natural language queries, and analyze content with NLP.

## Features

### Scraping Engine
- **HTTP + JS Rendering** — httpx for fast static pages, Playwright for JavaScript-heavy sites
- **Multi-page Crawling** — depth-controlled crawling with same-domain filtering and pagination detection
- **Rate Limiting** — per-domain rate limiting with configurable delays
- **Robots.txt Compliance** — built-in respect for robots.txt with caching

### Data Extraction
- **CSS Selectors** — extract specific elements with attribute support
- **LLM Extraction** — natural language queries powered by Flan-T5
- **Pattern Matching** — regex fallback for emails, phones, prices, dates, URLs
- **Structured Data** — JSON-LD, Open Graph, and meta tag extraction
- **Tables** — automatic table extraction with headers

### AI Analysis
- **Summarization** — hierarchical summarization with BART (handles long documents via chunk-merge)
- **Named Entity Recognition** — person, organization, location detection with BERT NER
- **Trend Detection** — keyword frequency analysis and page similarity via sentence embeddings
- **Semantic Search** — natural language search across scraped content
- **Content Diff** — text and structural comparison between scrape runs
- **Content Classification** — automatic topic and content type detection

### Platform
- **Batch Processing** — scrape multiple URLs in one request
- **Scheduled Scrapes** — cron-based recurring scrapes
- **Multi-format Export** — JSON, CSV, Excel, Markdown, PDF
- **Real-time Progress** — WebSocket updates during scraping
- **JWT Authentication** — secure user accounts
- **Redis Caching** — with graceful fallback when unavailable
- **Re-analysis** — re-run AI analysis on existing data with custom prompts

## Tech Stack

### Backend
- **FastAPI** — async Python web framework
- **SQLite + aiosqlite** — async database
- **httpx** — async HTTP client
- **BeautifulSoup4** — HTML parsing
- **Playwright** — browser automation for JS rendering
- **HuggingFace Transformers** — BART summarization, BERT NER, Flan-T5 extraction
- **Sentence Transformers** — semantic embeddings
- **Redis** — caching layer
- **slowapi** — rate limiting

### Frontend
- **React 18** — UI framework
- **Vite** — build tool
- **TailwindCSS** — styling
- **Zustand** — state management
- **Recharts** — data visualization
- **Framer Motion** — animations

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- Redis (optional)

### Backend
```bash
cd backend
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Docker
```bash
docker-compose up --build
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/login` | Login |
| GET | `/api/v1/auth/me` | Current user |
| POST | `/api/v1/scrape` | Start scrape |
| GET | `/api/v1/jobs` | List jobs |
| GET | `/api/v1/jobs/:id` | Job status |
| GET | `/api/v1/jobs/:id/result` | Full results |
| DELETE | `/api/v1/jobs/:id` | Delete job |
| POST | `/api/v1/batch` | Batch scrape |
| POST | `/api/v1/search` | Semantic search |
| GET | `/api/v1/diff/:a/:b` | Compare jobs |
| POST | `/api/v1/export` | Export results |
| POST | `/api/v1/schedules` | Create schedule |
| GET | `/api/v1/schedules` | List schedules |
| POST | `/api/v1/jobs/:id/reanalyze` | Re-run analysis |
| WS | `/api/v1/ws/:id` | Progress stream |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SMARTSCRAPE_SECRET_KEY` | (required) | JWT signing key |
| `SMARTSCRAPE_DATABASE_URL` | `sqlite+aiosqlite:///./smartscrape.db` | Database URL |
| `SMARTSCRAPE_REDIS_URL` | `redis://localhost:6379` | Redis URL |
| `SMARTSCRAPE_CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed origins |
| `SMARTSCRAPE_MAX_CONCURRENT_JOBS` | `3` | Max parallel jobs |
| `SMARTSCRAPE_MAX_PAGES_PER_CRAWL` | `20` | Max pages per crawl |

## License

MIT
