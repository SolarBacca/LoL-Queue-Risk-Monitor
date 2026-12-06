from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "tracker.db"

# Соответствие игровой платформы и регионального маршрута Riot API
PLATFORM_TO_REGIONAL: dict[str, str] = {
    "RU": "europe",
    "EUW1": "europe",
    "EUN1": "europe",
    "TR1": "europe",
    "NA1": "americas",
    "BR1": "americas",
    "LA1": "americas",
    "LA2": "americas",
    "KR": "asia",
    "JP1": "asia",
    "OC1": "sea",
}

PLATFORMS: list[str] = list(PLATFORM_TO_REGIONAL.keys())

# Очередь: 420 = Ranked Solo/Duo
RANKED_SOLO_QUEUE_ID = 420
RANKED_SOLO_QUEUE_TYPE = "RANKED_SOLO_5x5"
RECENT_MATCHES_COUNT = 5

# Временные пороги (в минутах после окончания последней игры)
HIGH_RISK_MAX_MINUTES = 15.0
LOW_RISK_MAX_MINUTES = 30.0

# Среднее изменение LP за игру для реконструкции рейтинга за последние 5 игр
AVG_LP_DELTA = 22.0

# Базовые очки рангов (1 дивизион = 100 очков, 1 тир = 400 очков)
TIER_BASE_SCORES: dict[str, int] = {
    "IRON": 0,
    "BRONZE": 400,
    "SILVER": 800,
    "GOLD": 1200,
    "PLATINUM": 1600,
    "EMERALD": 2000,
    "DIAMOND": 2400,
    "MASTER": 2800,
    "GRANDMASTER": 2800,
    "CHALLENGER": 2800,
}

DIVISION_OFFSETS: dict[str, int] = {
    "IV": 0,
    "III": 100,
    "II": 200,
    "I": 300,
}

# Базовый коэффициент плотности пула игроков по рейтингу
# (на высоких рангах игроков меньше, шанс совпадения выше)
def get_base_pool_probability(score: float) -> float:
    if score >= 3200:      # GM / Challenger
        return 0.40
    if score >= 2800:      # Master
        return 0.25
    if score >= 2400:      # Diamond
        return 0.14
    if score >= 2000:      # Emerald
        return 0.08
    if score >= 1600:      # Platinum
        return 0.05
    return 0.03            # Gold и ниже