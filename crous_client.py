import re
import json
import logging
from typing import List, Dict, Any, Optional
import httpx
from .config import PROXY_URL, CROUS_BOUNDS

logger = logging.getLogger("crous_bot.client")

BASE_URL = "https://trouverunlogement.lescrous.fr"
DEFAULT_TOOL_ID = "48"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Ch-Ua": '"Not-A.Brand";v="99", "Chromium";v="124", "Google Chrome";v="124"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1"
}


def extract_listing_price(item: Dict[str, Any]) -> Optional[float]:
    """Extract minimum monthly rent in euros from a CROUS listing payload."""
    raw_price = item.get("price")
    if raw_price is not None:
        return float(raw_price)
    rents = []
    for mode in item.get("occupationModes") or []:
        rent = mode.get("rent") or {}
        rent_min = rent.get("min")
        if rent_min is not None:
            rents.append(float(rent_min) / 100.0)
    return round(min(rents), 2) if rents else None


class CrousClient:
    def __init__(self, proxy_url: Optional[str] = PROXY_URL):
        self.proxy_url = proxy_url
        self.tool_id = DEFAULT_TOOL_ID
        self._client: Optional[httpx.AsyncClient] = None

    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
            self._client = httpx.AsyncClient(
                headers=DEFAULT_HEADERS,
                proxy=self.proxy_url,
                timeout=12.0,
                limits=limits,
                follow_redirects=True
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def resolve_active_tool_id(self) -> str:
        """Dynamically detect the active academic year tool ID from CROUS homepage."""
        client = await self.get_client()
        try:
            resp = await client.get(BASE_URL)
            if resp.status_code == 200:
                match = re.search(r'href=["\']/tools/(\d+)/search["\']', resp.text)
                if match:
                    detected_id = match.group(1)
                    if detected_id != self.tool_id:
                        logger.info(f"Detected active CROUS tool ID: {detected_id}")
                        self.tool_id = detected_id
                    return self.tool_id
        except Exception as e:
            logger.warning(f"Failed to auto-detect tool ID: {e}. Using fallback: {self.tool_id}")
        return self.tool_id

    async def fetch_available_listings(self, bounds: str = CROUS_BOUNDS) -> List[Dict[str, Any]]:
        """
        Polls the CROUS platform for available listings within bounds.
        Returns a list of listing item dictionaries.
        """
        client = await self.get_client()
        url = f"{BASE_URL}/tools/{self.tool_id}/search"
        params = {"bounds": bounds} if bounds else {}

        try:
            resp = await client.get(url, params=params)
        except httpx.TimeoutException:
            logger.warning("CROUS request timed out (12s). Will retry next cycle.")
            return []
        except httpx.NetworkError as ne:
            logger.warning(f"Network error contacting CROUS: {ne}")
            return []

        if resp.status_code == 429:
            logger.error("HTTP 429 Too Many Requests received from CROUS! Server is rate-limiting.")
            raise Exception("RATE_LIMITED")
        elif resp.status_code in (500, 502, 503, 504):
            logger.warning(f"CROUS server returned HTTP {resp.status_code}. Server may be under load.")
            return []
        elif resp.status_code == 404:
            logger.warning(f"Tool ID {self.tool_id} returned 404. Attempting to re-resolve tool ID...")
            await self.resolve_active_tool_id()
            return []
        elif resp.status_code != 200:
            logger.warning(f"Unexpected HTTP {resp.status_code} from CROUS.")
            return []

        return self._extract_listings_from_html(resp.text)

    def _extract_listings_from_html(self, html: str) -> List[Dict[str, Any]]:
        """Parses the SvelteKit hydration payload embedded in HTML script tags."""
        script_matches = re.findall(r'<script\b[^>]*>(.*?)</script>', html, re.DOTALL)
        for content in script_matches:
            if 'results' not in content or 'status' not in content:
                continue
            try:
                data = json.loads(content)
                if isinstance(data, dict) and "body" in data:
                    body = json.loads(data["body"])
                    results = body.get("results", {})
                    items = results.get("items", [])
                    if items:
                        return items
            except Exception:
                continue
        return []
