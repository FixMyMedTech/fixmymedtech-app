# ifixit.py — manuals from iFixit, with the workspace's own API key.
#
# Each workspace connects its own iFixit account: from 1 January 2027 every
# request needs a key, a key acts as its owner, and iFixit content is free only
# for non-commercial use (CC BY-NC-SA). So we store links and facts with their
# page, never copies of iFixit content, and we never train models on it.
from urllib.parse import quote

import httpx

from app import config

SITE = "https://www.ifixit.com"


def _client(api_key: str) -> httpx.Client:
    headers = {"User-Agent": "FixMyMedTech-Parts (+https://fixmymedtech.org)"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return httpx.Client(base_url=config.IFIXIT_API_URL, headers=headers, timeout=20)


def search_documents(api_key: str, brand: str, model: str) -> list[dict]:
    query = f"{brand} {model}".strip()[:100]
    if len(query) < 2:
        return []
    out = []
    with _client(api_key) as c:
        r = c.get(f"/search/{quote(query, safe='')}", params={"limit": 10})
        r.raise_for_status()
        titles = [x["title"] for x in r.json().get("results", [])
                  if x.get("namespace") == "CATEGORY" and x.get("title")]
        for title in titles[:5]:
            w = c.get(f"/wikis/CATEGORY/{quote(title.replace(' ', '_'), safe='')}")
            if w.status_code != 200:
                continue
            for d in w.json().get("documents") or []:
                url = d.get("url") or ""
                out.append({"page": title, "title": d.get("title") or d.get("filename") or "Document",
                            "url": url if url.startswith("http") else SITE + url})
    return out


def download(api_key: str, url: str) -> bytes:
    """Fetch a document. Only iFixit addresses: this must not become a way to
    make the server request anything else."""
    u = httpx.URL(url)
    host = u.host or ""
    if u.scheme != "https" or not (host == "ifixit.com" or host.endswith(".ifixit.com")):
        raise ValueError("Not an iFixit document")
    with _client(api_key) as c:
        r = c.get(url, follow_redirects=False)
        if r.status_code in (301, 302, 303, 307, 308):
            return download(api_key, str(u.join(r.headers["location"])))
        r.raise_for_status()
        if len(r.content) > config.MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError("Document too large")
        return r.content
