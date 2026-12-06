from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from analyzer import AnalysisSummary, PlayerCheckResult, RiskZone
from config import PLATFORMS
from database import Database
from worker import CheckPlayersWorker, ResolveAccountWorker


class MainWindow(QMainWindow):
    def __init__(self, db: Database) -> None:
        super().__init__()
        self.db = db
        self.check_worker: Optional[CheckPlayersWorker] = None
        self.resolve_worker: Optional[ResolveAccountWorker] = None
        self.last_results_by_puuid: dict[str, PlayerCheckResult] = {}

        self.setWindowTitle("LoL Queue Risk Monitor")
        self.resize(1020, 680)
        self._build_ui()
        self._load_saved_settings()
        self._refresh_database_table()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # 1. Панель конфигурации и запуска проверки
        config_card = QFrame()
        config_card.setObjectName("Card")
        cfg_layout = QHBoxLayout(config_card)
        cfg_layout.setContentsMargins(12, 12, 12, 12)
        cfg_layout.setSpacing(10)

        self.api_key_input = QLineEdit()
        self.api_key_input.setPlaceholderText("Riot API Key (RGAPI-...)")
        self.api_key_input.setEchoMode(QLineEdit.Password)

        self.my_id_input = QLineEdit()
        self.my_id_input.setPlaceholderText("Ваш Riot ID (Name#TAG)")

        self.region_combo = QComboBox()
        self.region_combo.addItems(PLATFORMS)
        self.region_combo.setFixedWidth(90)

        self.check_btn = QPushButton("Проверить риск")
        self.check_btn.setObjectName("PrimaryButton")
        self.check_btn.setFixedWidth(150)
        self.check_btn.clicked.connect(self._start_check)

        cfg_layout.addWidget(QLabel("API Key:"))
        cfg_layout.addWidget(self.api_key_input, 2)
        cfg_layout.addWidget(QLabel("Аккаунт:"))
        cfg_layout.addWidget(self.my_id_input, 2)
        cfg_layout.addWidget(QLabel("Сервер:"))
        cfg_layout.addWidget(self.region_combo)
        cfg_layout.addWidget(self.check_btn)

        main_layout.addWidget(config_card)

        # 2. Карточки сводки
        metrics_layout = QHBoxLayout()
        metrics_layout.setSpacing(12)

        self.high_risk_value = QLabel("0.0%")
        self.high_risk_value.setObjectName("MetricHigh")
        self.high_risk_sub = QLabel("Игроков в зоне (0-15 мин): 0")
        self.high_risk_sub.setObjectName("SubtleText")
        metrics_layout.addWidget(self._make_metric_card("Вероятность встречи (0-15 мин)", self.high_risk_value, self.high_risk_sub))

        self.low_risk_value = QLabel("0.0%")
        self.low_risk_value.setObjectName("MetricLow")
        self.low_risk_sub = QLabel("Игроков в зоне (15-30 мин): 0")
        self.low_risk_sub.setObjectName("SubtleText")
        metrics_layout.addWidget(self._make_metric_card("Пониженный риск (15-30 мин)", self.low_risk_value, self.low_risk_sub))

        self.my_rank_value = QLabel("-")
        self.my_rank_value.setObjectName("MetricValue")
        self.my_rank_sub = QLabel("Средний рейтинг за 5 игр")
        self.my_rank_sub.setObjectName("SubtleText")
        metrics_layout.addWidget(self._make_metric_card("Ваш профиль", self.my_rank_value, self.my_rank_sub))

        main_layout.addLayout(metrics_layout)

        # 3. Вкладки с результатами и управлением базой
        self.tabs = QTabWidget()
        self.high_risk_table = self._create_risk_table()
        self.low_risk_table = self._create_risk_table()
        self.db_tab = self._create_database_tab()

        self.tabs.addTab(self.high_risk_table, "Зона риска (0-15 мин)")
        self.tabs.addTab(self.low_risk_table, "Пониженный риск (15-30 мин)")
        self.tabs.addTab(self.db_tab, "База игроков")

        main_layout.addWidget(self.tabs, 1)

        # 4. Строка состояния и прогресс
        footer_layout = QHBoxLayout()
        self.status_label = QLabel("Готов к проверке.")
        self.status_label.setObjectName("SubtleText")
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setValue(0)

        footer_layout.addWidget(self.status_label, 1)
        footer_layout.addWidget(self.progress_bar)
        main_layout.addLayout(footer_layout)

    @staticmethod
    def _make_metric_card(title: str, value_label: QLabel, sub_label: QLabel) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("SectionTitle")
        layout.addWidget(title_lbl)
        layout.addWidget(value_label)
        layout.addWidget(sub_label)
        return card

    @staticmethod
    def _create_risk_table() -> QTableWidget:
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(
            ["Riot ID", "Ср. рейтинг (5 игр)", "Статус", "Шанс встречи", "Заметка"]
        )
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        return table

    def _create_database_tab(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # Панель добавления игрока
        add_bar = QHBoxLayout()
        self.new_player_id = QLineEdit()
        self.new_player_id.setPlaceholderText("Riot ID игрока (Name#TAG)")

        self.new_player_note = QLineEdit()
        self.new_player_note.setPlaceholderText("Заметка (опционально)")

        self.add_btn = QPushButton("Добавить")
        self.add_btn.setObjectName("PrimaryButton")
        self.add_btn.clicked.connect(self._add_player)

        self.remove_btn = QPushButton("Удалить выбранного")
        self.remove_btn.setObjectName("DangerButton")
        self.remove_btn.clicked.connect(self._remove_selected_player)

        add_bar.addWidget(self.new_player_id, 2)
        add_bar.addWidget(self.new_player_note, 2)
        add_bar.addWidget(self.add_btn)
        add_bar.addWidget(self.remove_btn)
        layout.addLayout(add_bar)

        # Полная таблица базы
        self.db_table = QTableWidget(0, 6)
        self.db_table.setHorizontalHeaderLabels(
            ["Riot ID", "Сервер", "Последний статус", "Ср. рейтинг (5 игр)", "Заметка", "PUUID"]
        )
        self.db_table.setAlternatingRowColors(True)
        self.db_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.db_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.db_table.setSelectionMode(QTableWidget.SingleSelection)
        self.db_table.verticalHeader().setVisible(False)
        header = self.db_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)

        layout.addWidget(self.db_table, 1)
        return container

    def _load_saved_settings(self) -> None:
        self.api_key_input.setText(self.db.get_setting("api_key", ""))
        self.my_id_input.setText(self.db.get_setting("my_riot_id", ""))
        saved_region = self.db.get_setting("platform", "EUW1")
        idx = self.region_combo.findText(saved_region)
        if idx >= 0:
            self.region_combo.setCurrentIndex(idx)

    def _save_settings(self) -> None:
        self.db.set_setting("api_key", self.api_key_input.text().strip())
        self.db.set_setting("my_riot_id", self.my_id_input.text().strip())
        self.db.set_setting("platform", self.region_combo.currentText())

    def _refresh_database_table(self) -> None:
        players = self.db.get_all_players()
        self.db_table.setRowCount(len(players))
        for row_idx, player in enumerate(players):
            res = self.last_results_by_puuid.get(player.puuid)
            status = res.status_text if res else "Не проверялся"
            rating = res.avg_rating_label if res else "-"
            short_puuid = f"{player.puuid[:12]}..."

            items = [
                QTableWidgetItem(player.riot_id),
                QTableWidgetItem(player.platform),
                QTableWidgetItem(status),
                QTableWidgetItem(rating),
                QTableWidgetItem(player.note),
                QTableWidgetItem(short_puuid),
            ]
            items[0].setData(Qt.UserRole, player.puuid)
            for col_idx, item in enumerate(items):
                self.db_table.setItem(row_idx, col_idx, item)

    def _populate_risk_table(self, table: QTableWidget, rows: list[PlayerCheckResult]) -> None:
        sorted_rows = sorted(rows, key=lambda r: r.collision_probability, reverse=True)
        table.setRowCount(len(sorted_rows))
        for row_idx, res in enumerate(sorted_rows):
            values = [
                res.player.riot_id,
                res.avg_rating_label,
                res.status_text,
                f"{res.collision_probability * 100:.1f}%",
                res.player.note,
            ]
            for col_idx, text in enumerate(values):
                table.setItem(row_idx, col_idx, QTableWidgetItem(text))

    def _add_player(self) -> None:
        api_key = self.api_key_input.text().strip()
        riot_id = self.new_player_id.text().strip()
        platform = self.region_combo.currentText()
        note = self.new_player_note.text().strip()

        if not api_key or not riot_id:
            QMessageBox.warning(self, "Недостаточно данных", "Введите Riot API Key и Riot ID игрока (Name#TAG).")
            return

        self._save_settings()
        self.add_btn.setEnabled(False)
        self.status_label.setText(f"Поиск PUUID для {riot_id}...")

        self.resolve_worker = ResolveAccountWorker(api_key, riot_id, platform, note)
        self.resolve_worker.resolved.connect(self._on_player_resolved)
        self.resolve_worker.failed.connect(self._on_resolve_failed)
        self.resolve_worker.start()

    def _on_player_resolved(self, puuid: str, riot_id: str, platform: str, note: str) -> None:
        self.db.add_player(puuid, riot_id, platform, note)
        self.new_player_id.clear()
        self.new_player_note.clear()
        self.add_btn.setEnabled(True)
        self.status_label.setText(f"Игрок {riot_id} добавлен в базу.")
        self._refresh_database_table()

    def _on_resolve_failed(self, error_msg: str) -> None:
        self.add_btn.setEnabled(True)
        self.status_label.setText("Ошибка добавления игрока.")
        QMessageBox.critical(self, "Ошибка", error_msg)

    def _remove_selected_player(self) -> None:
        selected_rows = self.db_table.selectionModel().selectedRows()
        if not selected_rows:
            return
        row_idx = selected_rows[0].row()
        puuid = self.db_table.item(row_idx, 0).data(Qt.UserRole)
        self.db.remove_player(puuid)
        self.last_results_by_puuid.pop(puuid, None)
        self._refresh_database_table()
        self.status_label.setText("Игрок удален из базы.")

    def _start_check(self) -> None:
        api_key = self.api_key_input.text().strip()
        my_riot_id = self.my_id_input.text().strip()
        platform = self.region_combo.currentText()

        if not api_key or not my_riot_id:
            QMessageBox.warning(self, "Недостаточно данных", "Укажите Riot API Key и ваш Riot ID (Name#TAG).")
            return

        players = self.db.get_all_players()
        if not players:
            QMessageBox.information(self, "Пустая база", "Сначала добавьте игроков во вкладке «База игроков».")
            return

        self._save_settings()
        self.check_btn.setEnabled(False)
        self.progress_bar.setValue(0)

        self.check_worker = CheckPlayersWorker(api_key, my_riot_id, platform, players)
        self.check_worker.progress.connect(self._on_progress)
        self.check_worker.completed.connect(self._on_check_completed)
        self.check_worker.failed.connect(self._on_check_failed)
        self.check_worker.start()

    def _on_progress(self, current: int, total: int, message: str) -> None:
        self.progress_bar.setMaximum(max(1, total))
        self.progress_bar.setValue(current)
        self.status_label.setText(message)

    def _on_check_completed(self, summary: AnalysisSummary) -> None:
        self.check_btn.setEnabled(True)
        self.last_results_by_puuid = {r.player.puuid: r for r in summary.results}

        high_list = summary.by_zone(RiskZone.HIGH_RISK)
        low_list = summary.by_zone(RiskZone.LOW_RISK)
        in_game_count = len(summary.by_zone(RiskZone.IN_GAME))

        self.high_risk_value.setText(f"{summary.total_high_risk_probability * 100:.1f}%")
        self.high_risk_sub.setText(f"В зоне риска: {len(high_list)} | В игре: {in_game_count}")

        self.low_risk_value.setText(f"{summary.total_low_risk_probability * 100:.1f}%")
        self.low_risk_sub.setText(f"В зоне пониженного риска: {len(low_list)}")

        self.my_rank_value.setText(summary.my_rating_label)
        self.my_rank_sub.setText(f"Аккаунт: {summary.my_riot_id}")

        self.tabs.setTabText(0, f"Зона риска (0-15 мин) [{len(high_list)}]")
        self.tabs.setTabText(1, f"Пониженный риск (15-30 мин) [{len(low_list)}]")

        self._populate_risk_table(self.high_risk_table, high_list)
        self._populate_risk_table(self.low_risk_table, low_list)
        self._refresh_database_table()

    def _on_check_failed(self, error_msg: str) -> None:
        self.check_btn.setEnabled(True)
        self.status_label.setText("Проверка прервана ошибкой.")
        QMessageBox.critical(self, "Ошибка проверки", error_msg)

    def closeEvent(self, event) -> None:
        if self.check_worker and self.check_worker.isRunning():
            self.check_worker.requestInterruption()
            self.check_worker.wait(2000)
        super().closeEvent(event)