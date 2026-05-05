"""Reader-mode web service — strips clutter and returns clean article HTML."""

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, HttpUrl
import httpx
from readability import Document
from bs4 import BeautifulSoup
import re

app = FastAPI(title="Reader Service", version="0.1.0")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

WRAPPER_CSS = """
<style>
  body {
    max-width: 720px;
    margin: 2rem auto;
    padding: 0 1rem;
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.15rem;
    line-height: 1.7;
    color: #1a1a1a;
    background: #fdfdfd;
  }
  h1 { font-size: 1.8rem; line-height: 1.3; margin-bottom: 0.3em; }
  .reader-meta { color: #666; font-size: 0.9rem; margin-bottom: 2rem; }
  img { max-width: 100%; height: auto; border-radius: 4px; margin: 1rem 0; }
  a { color: #1a73e8; }
  blockquote {
    border-left: 3px solid #ccc;
    margin: 1rem 0;
    padding: 0.5rem 1rem;
    color: #444;
  }
  pre, code { font-size: 0.9rem; background: #f4f4f4; padding: 2px 6px; border-radius: 3px; }
  pre { padding: 1rem; overflow-x: auto; }
</style>
"""


class ReaderRequest(BaseModel):
    url: HttpUrl


def _clean_html(raw_html: str, source_url: str) -> tuple[str, str]:
    """Use readability to extract article, then clean with BeautifulSoup."""
    doc = Document(raw_html, url=str(source_url))
    title = doc.short_title() or "Untitled"
    content_html = doc.summary(html_partial=True)

    soup = BeautifulSoup(content_html, "lxml")

    # Remove unwanted tags
    for tag in soup.find_all(["script", "style", "iframe", "form", "nav",
                              "footer", "aside", "noscript", "svg"]):
        tag.decompose()

    # Remove hidden elements
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none", re.I)):
        tag.decompose()

    # Remove ads / social junk by class/id patterns
    ad_patterns = re.compile(
        r"(advert|social|share|comment|sidebar|related|promo|popup|newsletter|subscribe)",
        re.I,
    )
    for tag in soup.find_all(class_=ad_patterns):
        tag.decompose()
    for tag in soup.find_all(id=ad_patterns):
        tag.decompose()

    # Remove empty divs/spans
    for tag in soup.find_all(["div", "span"]):
        if not tag.get_text(strip=True) and not tag.find("img"):
            tag.decompose()

    # Make image src absolute
    from urllib.parse import urljoin
    for img in soup.find_all("img"):
        src = img.get("src", "")
        if src and not src.startswith(("http://", "https://", "data:")):
            img["src"] = urljoin(str(source_url), src)
        # Remove tracking attrs
        for attr in ["srcset", "data-src", "loading"]:
            img.attrs.pop(attr, None)

    return title, str(soup)


@app.post("/reader", response_class=HTMLResponse)
async def reader(req: ReaderRequest):
    """Fetch a URL and return a clean, reading-mode HTML page."""
    url = str(req.url)

    try:
        async with httpx.AsyncClient(
            follow_redirects=True, timeout=15, headers=HEADERS
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Upstream returned {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch URL: {e}")

    content_type = resp.headers.get("content-type", "")
    if "html" not in content_type and "text" not in content_type:
        raise HTTPException(status_code=422, detail=f"Not an HTML page (content-type: {content_type})")

    try:
        title, article_html = _clean_html(resp.text, url)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parsing failed: {e}")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  {WRAPPER_CSS}
</head>
<body>
  <h1>{title}</h1>
  <div class="reader-meta">Source: <a href="{url}">{url}</a></div>
  <article>{article_html}</article>
</body>
</html>"""

    return HTMLResponse(content=page)


@app.get("/")
async def health():
    return {"status": "ok", "service": "reader"}
