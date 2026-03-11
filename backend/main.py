from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from datetime import datetime
import httpx
import asyncio
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend
from fastapi_cache.decorator import cache

app = FastAPI(title="News API (Optimized)")

# ----------- CORS -----------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ----------- API KEYS -----------
GNEWS_KEYS = [
    "5a2cbaaeb54fa8b1decb9d5c1d9c42c3",
    "889bcfee729beeb9bc00478c1e35e822"
]
NEWSDATA_KEY = "pub_b8d27bfeeead414bac94e099c06e3d89"

current_gnews_index = 0

# ----------- CONFIG -----------
LANGUAGES = ["en", "hi", "te"]

# Only categories supported by GNews / NewsData
CATEGORIES = [
    "general", "business", "technology", "sports",
    "entertainment", "health", "science"
]

# ----------- API KEY ROTATION -----------
def get_gnews_key():
    global current_gnews_index
    key = GNEWS_KEYS[current_gnews_index]
    current_gnews_index = (current_gnews_index + 1) % len(GNEWS_KEYS)
    return key

# ----------- STARTUP EVENT: INIT CACHE -----------
@app.on_event("startup")
async def startup():
    FastAPICache.init(InMemoryBackend(), prefix="news_cache")

# ----------- ASYNC FETCH GNEWS -----------
async def fetch_gnews(lang: str, category: str, max_results: int, query: str = ""):
    url = "https://gnews.io/api/v4/top-headlines"
    all_articles = []
    page = 1

    async with httpx.AsyncClient(timeout=10) as client:
        while len(all_articles) < max_results:
            params = {
                "lang": lang,
                "topic": category,
                "token": get_gnews_key(),
                "max": 10,
                "q": query,
                "page": page
            }
            try:
                resp = await client.get(url, params=params)
                if resp.status_code != 200:
                    break
                data = resp.json().get("articles", [])
                if not data:
                    break
                all_articles.extend(data)
                page += 1
            except:
                break
    return all_articles[:max_results]

# ----------- ASYNC FETCH NEWSDATA FALLBACK -----------
async def fetch_newsdata(lang: str, category: str, page: int, query: str = ""):
    url = "https://newsdata.io/api/1/news"
    params = {
        "apikey": NEWSDATA_KEY,
        "language": lang,
        "category": category,
        "page": page,
        "q": query
    }
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.get(url, params=params)
            if resp.status_code == 200:
                return resp.json().get("results", [])
        except:
            return []
    return []

# ----------- ROOT -----------
@app.get("/")
def root():
    return {
        "status": "Backend running!",
        "languages": LANGUAGES,
        "categories": CATEGORIES
    }

# ----------- ASYNC FETCH PER CATEGORY WITH FALLBACK -----------
async def fetch_category_news(lang, category, max_results, query):
    news = await fetch_gnews(lang, category, max_results, query)
    if not news:
        news = await fetch_newsdata(lang, category, 1, query)
    return news

# ----------- MAIN NEWS API (CACHED & PARALLEL) -----------
@app.get("/news")
@cache(expire=300)
async def get_news(
    lang: str = Query("en", enum=LANGUAGES),
    categories: List[str] = Query(["general"]),
    max_results: int = Query(100, ge=10, le=100),  # max 100 news
    query: str = Query("", description="Keyword search")
):
    # Validate categories
    for cat in categories:
        if cat not in CATEGORIES:
            raise HTTPException(status_code=400, detail=f"Invalid category: {cat}")

    # Divide max_results equally per category
    per_category = max_results // len(categories) + 1

    tasks = [fetch_category_news(lang, cat, per_category, query) for cat in categories]
    results = await asyncio.gather(*tasks)

    all_news = [article for sublist in results for article in sublist]

    if not all_news:
        raise HTTPException(status_code=404, detail="No news found")

    # -------- REMOVE DUPLICATES (URL + TITLE + IMAGE) -----------
    seen = set()
    unique_news = []
    for article in all_news:
        key = (
            article.get("url") or "",
            article.get("title") or "",
            article.get("image") or ""
        )
        if key not in seen:
            seen.add(key)
            if "publishedAt" in article:
                try:
                    article["publishedAt"] = datetime.fromisoformat(
                        article["publishedAt"].replace("Z", "")
                    )
                except:
                    article["publishedAt"] = datetime.now()
            else:
                article["publishedAt"] = datetime.now()
            unique_news.append(article)

    # -------- SORT BY DATE -----------
    unique_news.sort(key=lambda x: x.get("publishedAt", datetime.now()), reverse=True)

    # Return only up to max_results
    return {
        "status": "success",
        "total_news": len(unique_news[:max_results]),
        "news": unique_news[:max_results]
    }