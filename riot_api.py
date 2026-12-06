import time
from typing import Any, Optional
from urllib.parse import quote

import requests

from config import PLATFORM_TO_REGIONAL, RANKED_SOLO_QUEUE_ID, RANKED_SOLO_QUEUE_TYPE


class RiotAPIError(Exception):
    """Ошибка взаимодействия с Riot API."""


class RiotAPIClient:
    def __init__(self, api_key: str, min_request_interval: float = 0.08) -> None:
        self.api_key = api_key.strip()
        self.min_request_interval = min_request_interval
        self._last_request_ts = 0.0
        self._session = requests.Session()
        self._session.headers.update({"X-Riot-Token": self.api_key})

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        if elapsed < self.min_request_interval:
            time.sleep(self.min_request_interval - elapsed)
        self._last_request_ts = time.monotonic()

    def _get(self, url: str, allow_404: bool = False, retries: int = 2) -> Optional[Any]:
        if not self.api_key:
            raise RiotAPIError("Не указан Riot API Key.")

        for attempt in range(retries + 1):
            self._throttle()
            try:
                response = self._session.get(url, timeout=10)
            except requests.RequestException as exc:
                raise RiotAPIError(f"Сетевая ошибка: {exc}") from exc

            if response.status_code == 200:
                return response.json()
            if response.status_code == 404 and allow_404:
                return None
            if response.status_code == 429 and attempt < retries:
                retry_after = float(response.headers.get("Retry-After", "2"))
                time.sleep(min(retry_after, 10.0))
                continue
            if response.status_code in (401, 403):
                raise RiotAPIError("Неверный или просроченный Riot API Key (401/403).")
            if response.status_code == 404:
                raise RiotAPIError("Объект не найден в Riot API (404).")

            raise RiotAPIError(f"Ошибка Riot API: HTTP {response.status_code}")

        raise RiotAPIError("Превышен лимит запросов к Riot API (429).")

    @staticmethod
    def _regional_host(platform: str) -> str:
        regional = PLATFORM_TO_REGIONAL.get(platform.upper())
        if not regional:
            raise RiotAPIError(f"Неизвестная платформа: {platform}")
        return f"https://{regional}.api.riotgames.com"

    @staticmethod
    def _platform_host(platform: str) -> str:
        return f"https://{platform.lower()}.api.riotgames.com"

    def get_account_by_riot_id(self, riot_id: str, platform: str) -> dict[str, Any]:
        if "#" not in riot_id:
            raise RiotAPIError("Укажите Riot ID в формате Name#TAG.")
        game_name, tag_line = [part.strip() for part in riot_id.split("#", 1)]
        if not game_name or not tag_line:
            raise RiotAPIError("Некорректный формат Riot ID.")

        host = self._regional_host(platform)
        url = (
            f"{host}/riot/account/v1/accounts/by-riot-id/"
            f"{quote(game_name)}/{quote(tag_line)}"
        )
        data = self._get(url)
        if not isinstance(data, dict) or "puuid" not in data:
            raise RiotAPIError("Не удалось получить PUUID аккаунта.")
        return data

    def get_ranked_solo_entry(self, puuid: str, platform: str) -> Optional[dict[str, Any]]:
        host = self._platform_host(platform)
        url = f"{host}/lol/league/v4/entries/by-puuid/{quote(puuid)}"
        entries = self._get(url, allow_404=True)
        if not isinstance(entries, list):
            return None
        for entry in entries:
            if entry.get("queueType") == RANKED_SOLO_QUEUE_TYPE:
                return entry
        return None

    def get_active_game(self, puuid: str, platform: str) -> Optional[dict[str, Any]]:
        host = self._platform_host(platform)
        url = f"{host}/lol/spectator/v5/active-games/by-summoner/{quote(puuid)}"
        data = self._get(url, allow_404=True)
        return data if isinstance(data, dict) else None

    def get_recent_match_ids(
        self,
        puuid: str,
        platform: str,
        count: int = 5,
        queue: int = RANKED_SOLO_QUEUE_ID,
    ) -> list[str]:
        host = self._regional_host(platform)
        url = (
            f"{host}/lol/match/v5/matches/by-puuid/{quote(puuid)}/ids"
            f"?queue={queue}&start=0&count={count}"
        )
        data = self._get(url, allow_404=True)
        return data if isinstance(data, list) else []

    def get_match(self, match_id: str, platform: str) -> Optional[dict[str, Any]]:
        host = self._regional_host(platform)
        url = f"{host}/lol/match/v5/matches/{quote(match_id)}"
        data = self._get(url, allow_404=True)
        return data if isinstance(data, dict) else None