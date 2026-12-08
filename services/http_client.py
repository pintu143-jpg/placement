import asyncio
import time
from typing import Any, Dict, Optional, Tuple

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config.settings import get_settings
from utils.logger import get_logger

logger = get_logger("services.http_client")


class HttpClientService:
    """Shared async HTTP client with concurrency limits, retries, and response caching."""

    def __init__(self) -> None:
        settings = get_settings()
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_REQUESTS)
        self._timeout = settings.REQUEST_TIMEOUT_SECONDS
        self._max_retries = settings.MAX_RETRIES
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._cache_ttl = 900  # 15 minutes
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
        }

    def _get_cached(self, key: str) -> Optional[Any]:
        entry = self._cache.get(key)
        if entry and (time.time() - entry[0]) < self._cache_ttl:
            return entry[1]
        return None

    def _set_cached(self, key: str, value: Any) -> None:
        self._cache[key] = (time.time(), value)

    async def get_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        use_cache: bool = True,
    ) -> Optional[Any]:
        cache_key = f"json:{url}:{sorted((params or {}).items())}"
        if use_cache:
            cached = self._get_cached(cache_key)
            if cached is not None:
                return cached

        merged_headers = {**self._headers, **(headers or {})}

        @retry(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
            reraise=True,
        )
        async def _fetch() -> Optional[Any]:
            async with self._semaphore:
                async with httpx.AsyncClient(
                    timeout=self._timeout, follow_redirects=True, headers=merged_headers
                ) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        return resp.json()
                    if resp.status_code in (403, 404, 429):
                        logger.debug(f"HTTP {resp.status_code} for {url}")
                        return None
                    resp.raise_for_status()
                    return None

        try:
            data = await _fetch()
            if data is not None and use_cache:
                self._set_cached(cache_key, data)
            return data
        except Exception as exc:
            logger.debug(f"GET JSON failed for {url}: {exc}")
            return None

    async def get_text(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        use_cache: bool = True,
    ) -> Tuple[int, str, str]:
        """Returns (status_code, final_url, text)."""
        cache_key = f"text:{url}:{sorted((params or {}).items())}"
        if use_cache:
            cached = self._get_cached(cache_key)
            if cached is not None:
                return cached

        merged_headers = {**self._headers, **(headers or {})}

        @retry(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=8),
            retry=retry_if_exception_type((httpx.TimeoutException, httpx.ConnectError)),
            reraise=True,
        )
        async def _fetch() -> Tuple[int, str, str]:
            async with self._semaphore:
                async with httpx.AsyncClient(
                    timeout=self._timeout, follow_redirects=True, headers=merged_headers
                ) as client:
                    resp = await client.get(url, params=params)
                    return resp.status_code, str(resp.url), resp.text

        try:
            result = await _fetch()
            if result[0] == 200 and use_cache:
                self._set_cached(cache_key, result)
            return result
        except Exception as exc:
            logger.debug(f"GET text failed for {url}: {exc}")
            return 0, url, ""


http_client = HttpClientService()
