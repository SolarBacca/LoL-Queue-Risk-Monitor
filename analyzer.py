import math
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional

from config import (
    AVG_LP_DELTA,
    DIVISION_OFFSETS,
    HIGH_RISK_MAX_MINUTES,
    LOW_RISK_MAX_MINUTES,
    TIER_BASE_SCORES,
    get_base_pool_probability,
)
from database import TrackedPlayer


class RiskZone(Enum):
    HIGH_RISK = "high_risk"      # 0 - 15 мин, не в игре
    LOW_RISK = "low_risk"        # 15 - 30 мин, не в игре
    IN_GAME = "in_game"          # сейчас в активной игре
    IGNORED = "ignored"          # > 30 мин или нет недавних игр
    ERROR = "error"              # ошибка проверки


@dataclass
class PlayerCheckResult:
    player: TrackedPlayer
    zone: RiskZone
    avg_rating_score: Optional[float]
    avg_rating_label: str
    minutes_since_end: Optional[float]
    in_game_minutes: Optional[float]
    collision_probability: float  # 0.0 .. 1.0
    status_text: str


@dataclass
class AnalysisSummary:
    my_riot_id: str
    my_rating_score: Optional[float]
    my_rating_label: str
    total_high_risk_probability: float
    total_low_risk_probability: float
    results: list[PlayerCheckResult]
    checked_at: float

    def by_zone(self, zone: RiskZone) -> list[PlayerCheckResult]:
        return [r for r in self.results if r.zone == zone]


def entry_to_score(ranked_entry: Optional[dict[str, Any]]) -> Optional[float]:
    if not ranked_entry:
        return None
    tier = str(ranked_entry.get("tier", "")).upper()
    rank = str(ranked_entry.get("rank", "IV")).upper()
    lp = int(ranked_entry.get("leaguePoints", 0))

    if tier not in TIER_BASE_SCORES:
        return None
    base = TIER_BASE_SCORES[tier]
    if tier in ("MASTER", "GRANDMASTER", "CHALLENGER"):
        return float(base + lp)
    return float(base + DIVISION_OFFSETS.get(rank, 0) + lp)


def score_to_label(score: Optional[float]) -> str:
    if score is None:
        return "Unranked"
    score_int = max(0, int(round(score)))
    if score_int >= 2800:
        lp = score_int - 2800
        return f"Master+ {lp} LP"

    tier_names = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond"]
    div_names = ["IV", "III", "II", "I"]

    tier_idx = min(score_int // 400, len(tier_names) - 1)
    rem = score_int - tier_idx * 400
    div_idx = min(rem // 100, 3)
    lp = rem - div_idx * 100
    return f"{tier_names[tier_idx]} {div_names[div_idx]} {lp} LP"


def estimate_avg_rating_last_5(
    current_score: Optional[float],
    matches: list[dict[str, Any]],
    puuid: str,
) -> Optional[float]:
    """
    Вычисляет средний рейтинг игрока за последние до 5 матчей,
    отматывая историю LP назад по результатам побед/поражений.
    """
    if current_score is None:
        return None
    if not matches:
        return current_score

    scores = [current_score]
    running_score = current_score

    for match in matches:
        info = match.get("info", {})
        participants = info.get("participants", [])
        player_data = next((p for p in participants if p.get("puuid") == puuid), None)
        if not player_data:
            continue
        won = bool(player_data.get("win", False))
        # Если игрок победил в этом матче, до матча его рейтинг был ниже
        running_score = max(0.0, running_score - AVG_LP_DELTA if won else running_score + AVG_LP_DELTA)
        scores.append(running_score)

    return sum(scores[:5]) / min(len(scores), 5)


def extract_last_match_end_minutes(matches: list[dict[str, Any]], now_ts: float) -> Optional[float]:
    if not matches:
        return None
    latest_end_ms = 0
    for match in matches:
        info = match.get("info", {})
        end_ms = info.get("gameEndTimestamp")
        if not end_ms:
            start_ms = info.get("gameStartTimestamp", 0)
            duration_s = info.get("gameDuration", 0)
            end_ms = start_ms + duration_s * 1000
        if end_ms > latest_end_ms:
            latest_end_ms = end_ms

    if latest_end_ms <= 0:
        return None
    diff_minutes = (now_ts - (latest_end_ms / 1000.0)) / 60.0
    return max(0.0, diff_minutes)


def calculate_collision_probability(
    my_score: Optional[float],
    target_score: Optional[float],
    minutes_since_end: Optional[float],
    zone: RiskZone,
) -> float:
    if zone not in (RiskZone.HIGH_RISK, RiskZone.LOW_RISK):
        return 0.0
    if minutes_since_end is None:
        return 0.0

    # 1. Фактор близости рейтинга (гауссово затухание; sigma = 250 LP)
    if my_score is not None and target_score is not None:
        diff = abs(my_score - target_score)
        rank_factor = math.exp(-(diff ** 2) / (2.0 * (250.0 ** 2)))
        base_pool = get_base_pool_probability(my_score)
    else:
        # Если один из аккаунтов без ранга, используем консервативную оценку
        rank_factor = 0.25
        base_pool = 0.04

    # 2. Фактор давности окончания последней игры
    if zone == RiskZone.HIGH_RISK:
        # 0 мин -> 1.0, 15 мин -> 0.35
        time_factor = 1.0 - (minutes_since_end / HIGH_RISK_MAX_MINUTES) * 0.65
    else:
        # 15 мин -> 0.30, 30 мин -> 0.05
        rel = (minutes_since_end - HIGH_RISK_MAX_MINUTES) / (LOW_RISK_MAX_MINUTES - HIGH_RISK_MAX_MINUTES)
        time_factor = max(0.05, 0.30 - rel * 0.25)

    prob = base_pool * rank_factor * time_factor
    return max(0.0, min(0.95, prob))


def combine_probabilities(probs: list[float]) -> float:
    no_collision = 1.0
    for p in probs:
        no_collision *= (1.0 - p)
    return 1.0 - no_collision


def evaluate_player(
    player: TrackedPlayer,
    my_score: Optional[float],
    ranked_entry: Optional[dict[str, Any]],
    active_game: Optional[dict[str, Any]],
    recent_matches: list[dict[str, Any]],
    now_ts: Optional[float] = None,
) -> PlayerCheckResult:
    now = now_ts if now_ts is not None else time.time()
    current_score = entry_to_score(ranked_entry)
    avg_score = estimate_avg_rating_last_5(current_score, recent_matches, player.puuid)
    rating_label = score_to_label(avg_score)

    if active_game:
        start_ms = active_game.get("gameStartTime", 0)
        elapsed_min = max(0.0, (now - start_ms / 1000.0) / 60.0) if start_ms else 0.0
        return PlayerCheckResult(
            player=player,
            zone=RiskZone.IN_GAME,
            avg_rating_score=avg_score,
            avg_rating_label=rating_label,
            minutes_since_end=None,
            in_game_minutes=elapsed_min,
            collision_probability=0.0,
            status_text=f"В игре ({int(elapsed_min)} мин)",
        )

    minutes_ago = extract_last_match_end_minutes(recent_matches, now)
    if minutes_ago is None or minutes_ago > LOW_RISK_MAX_MINUTES:
        status = (
            f"Не активен ({int(minutes_ago)} мин назад)"
            if minutes_ago is not None
            else "Нет недавних игр"
        )
        return PlayerCheckResult(
            player=player,
            zone=RiskZone.IGNORED,
            avg_rating_score=avg_score,
            avg_rating_label=rating_label,
            minutes_since_end=minutes_ago,
            in_game_minutes=None,
            collision_probability=0.0,
            status_text=status,
        )

    zone = RiskZone.HIGH_RISK if minutes_ago <= HIGH_RISK_MAX_MINUTES else RiskZone.LOW_RISK
    prob = calculate_collision_probability(my_score, avg_score, minutes_ago, zone)
    status = f"Закончил {minutes_ago:.1f} мин назад"

    return PlayerCheckResult(
        player=player,
        zone=zone,
        avg_rating_score=avg_score,
        avg_rating_label=rating_label,
        minutes_since_end=minutes_ago,
        in_game_minutes=None,
        collision_probability=prob,
        status_text=status,
    )