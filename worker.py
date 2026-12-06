import time
from PySide6.QtCore import QThread, Signal

from analyzer import (
    AnalysisSummary,
    PlayerCheckResult,
    RiskZone,
    combine_probabilities,
    entry_to_score,
    estimate_avg_rating_last_5,
    evaluate_player,
    score_to_label,
)
from config import RECENT_MATCHES_COUNT
from database import TrackedPlayer
from riot_api import RiotAPIClient, RiotAPIError


class ResolveAccountWorker(QThread):
    resolved = Signal(str, str, str, str)  # puuid, normalized_riot_id, platform, note
    failed = Signal(str)

    def __init__(self, api_key: str, riot_id: str, platform: str, note: str) -> None:
        super().__init__()
        self.api_key = api_key
        self.riot_id = riot_id
        self.platform = platform
        self.note = note

    def run(self) -> None:
        try:
            client = RiotAPIClient(self.api_key)
            account = client.get_account_by_riot_id(self.riot_id, self.platform)
            normalized = f"{account['gameName']}#{account['tagLine']}"
            self.resolved.emit(account["puuid"], normalized, self.platform, self.note)
        except Exception as exc:
            self.failed.emit(str(exc))


class CheckPlayersWorker(QThread):
    progress = Signal(int, int, str)
    completed = Signal(object)  # AnalysisSummary
    failed = Signal(str)

    def __init__(
        self,
        api_key: str,
        my_riot_id: str,
        my_platform: str,
        players: list[TrackedPlayer],
    ) -> None:
        super().__init__()
        self.api_key = api_key
        self.my_riot_id = my_riot_id
        self.my_platform = my_platform
        self.players = players

    def _fetch_matches(self, client: RiotAPIClient, puuid: str, platform: str) -> list[dict]:
        match_ids = client.get_recent_match_ids(puuid, platform, count=RECENT_MATCHES_COUNT)
        matches = []
        for match_id in match_ids:
            match = client.get_match(match_id, platform)
            if match:
                matches.append(match)
        return matches

    def run(self) -> None:
        try:
            client = RiotAPIClient(self.api_key)
            total_steps = len(self.players) + 1

            # 1. Проверяем собственный аккаунт
            self.progress.emit(0, total_steps, f"Загрузка профиля {self.my_riot_id}...")
            my_acc = client.get_account_by_riot_id(self.my_riot_id, self.my_platform)
            my_puuid = my_acc["puuid"]
            my_norm_id = f"{my_acc['gameName']}#{my_acc['tagLine']}"

            my_entry = client.get_ranked_solo_entry(my_puuid, self.my_platform)
            my_matches = self._fetch_matches(client, my_puuid, self.my_platform)
            my_avg_score = estimate_avg_rating_last_5(entry_to_score(my_entry), my_matches, my_puuid)
            my_label = score_to_label(my_avg_score)

            # 2. Проверяем базу игроков
            results: list[PlayerCheckResult] = []
            now_ts = time.time()

            for idx, player in enumerate(self.players, start=1):
                if self.isInterruptionRequested():
                    return
                self.progress.emit(idx, total_steps, f"Проверка {player.riot_id} ({idx}/{len(self.players)})...")
                try:
                    entry = client.get_ranked_solo_entry(player.puuid, player.platform)
                    active_game = client.get_active_game(player.puuid, player.platform)
                    matches = self._fetch_matches(client, player.puuid, player.platform)
                    res = evaluate_player(player, my_avg_score, entry, active_game, matches, now_ts=now_ts)
                except RiotAPIError as exc:
                    res = PlayerCheckResult(
                        player=player,
                        zone=RiskZone.ERROR,
                        avg_rating_score=None,
                        avg_rating_label="-",
                        minutes_since_end=None,
                        in_game_minutes=None,
                        collision_probability=0.0,
                        status_text=f"Ошибка: {exc}",
                    )
                results.append(res)

            high_probs = [r.collision_probability for r in results if r.zone == RiskZone.HIGH_RISK]
            low_probs = [r.collision_probability for r in results if r.zone == RiskZone.LOW_RISK]

            summary = AnalysisSummary(
                my_riot_id=my_norm_id,
                my_rating_score=my_avg_score,
                my_rating_label=my_label,
                total_high_risk_probability=combine_probabilities(high_probs),
                total_low_risk_probability=combine_probabilities(low_probs),
                results=results,
                checked_at=now_ts,
            )
            self.progress.emit(total_steps, total_steps, "Проверка завершена.")
            self.completed.emit(summary)

        except Exception as exc:
            self.failed.emit(str(exc))