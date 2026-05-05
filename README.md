# Reader Service 📖

A lightweight web service that takes a URL, fetches the page, and returns a clean reading-mode HTML version — no ads, no sidebars, no scripts. Just the article + images.

## API

### `POST /reader`

**Request:**
```json
{"url": "https://example.com/some-article"}
```

**Response:** Clean HTML page with the article content, styled for comfortable reading.

### `GET /`
Health check. Returns `{"status": "ok"}`.

## Run locally

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

## Docker

```bash
docker build -t reader-service .
docker run -p 8000:8000 reader-service
```

## Tech

- **FastAPI** — async web framework
- **readability-lxml** — Mozilla's Readability algorithm (Python port)
- **BeautifulSoup** — extra HTML cleanup
- **httpx** — async HTTP client
