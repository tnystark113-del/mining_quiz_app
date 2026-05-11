"""Leaderboard page with podium cards, rank table, and LAN controls."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services.faculty_service import FacultyService
from app.services.lan_service import LanService
from app.services.leaderboard import LeaderboardService
from app.ui.assets import apply_optional_wallpaper
from app.ui.components import CardFrame, SectionTitle, StatCard


class LeaderboardWidget(QWidget):
    def __init__(
        self,
        user,
        leaderboard_service: LeaderboardService,
        faculty_service: FacultyService,
        lan_service: LanService,
    ) -> None:
        super().__init__()
        self.user = user
        self.leaderboard_service = leaderboard_service
        self.faculty_service = faculty_service
        self.lan_service = lan_service
        self._build()
        self.refresh()

    def _build(self) -> None:
        self.setObjectName("leaderboardPage")
        apply_optional_wallpaper(self, "leaderboard_bg.jpg", object_name="leaderboardPage", overlay="rgba(7, 17, 31, 0.80)")
        root = QVBoxLayout(self)
        root.setSpacing(14)
        root.addWidget(SectionTitle("Leaderboard Arena", "Podium rankings, class competition, and LAN-ready performance snapshots"))

        controls = QHBoxLayout()
        self.batch_selector = QComboBox()
        self.batch_selector.addItem("All Batches", None)
        self.batch_selector.currentIndexChanged.connect(self.refresh)
        refresh_btn = QPushButton("Refresh Rankings")
        refresh_btn.clicked.connect(self.refresh)
        host_btn = QPushButton("Broadcast LAN Snapshot")
        host_btn.clicked.connect(self._broadcast_lan)
        listen_btn = QPushButton("Listen on LAN")
        listen_btn.clicked.connect(self._listen_lan)
        controls.addWidget(self.batch_selector)
        controls.addWidget(refresh_btn)
        controls.addWidget(host_btn)
        controls.addWidget(listen_btn)
        root.addLayout(controls)

        podium_row = QHBoxLayout()
        self.podium_cards = [
            StatCard("Gold Rank", "-", accent="#F59E0B"),
            StatCard("Silver Rank", "-", accent="#94A3B8"),
            StatCard("Bronze Rank", "-", accent="#CD7C2F"),
        ]
        for card in self.podium_cards:
            podium_row.addWidget(card)
        root.addLayout(podium_row)

        body = QHBoxLayout()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Rank", "Name", "User ID", "Batch", "Points"])
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        body.addWidget(self.table, 3)

        lan_card = CardFrame()
        lan_layout = QVBoxLayout(lan_card)
        lan_layout.addWidget(QLabel("LAN Competition Feed"))
        self.lan_list = QListWidget()
        lan_layout.addWidget(self.lan_list)
        body.addWidget(lan_card, 1)
        root.addLayout(body)

    def refresh(self) -> None:
        self._refresh_batch_selector()
        batch_id = self.batch_selector.currentData()
        self.leaderboard_service.refresh(batch_id=batch_id)
        podium = self.leaderboard_service.podium(batch_id=batch_id)
        for index, card in enumerate(self.podium_cards):
            if index < len(podium):
                row = podium[index]
                card.set_value(f"{row['name']}\n{round(row['points'], 2)}")
            else:
                card.set_value("-")

        rows = self.leaderboard_service.get_top(batch_id=batch_id)
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows, start=1):
            values = [str(row_index), row["name"], row["user_id"], row.get("batch_name", ""), str(round(row["points"], 2))]
            for column_index, value in enumerate(values):
                self.table.setItem(row_index - 1, column_index, QTableWidgetItem(value))

        self.lan_list.clear()
        for snapshot in self.leaderboard_service.recent_lan_snapshots():
            payload = snapshot["payload"]
            top_name = payload.get("leaderboard", [{}])[0].get("name", "No entries") if payload.get("leaderboard") else "No entries"
            self.lan_list.addItem(QListWidgetItem(f"{snapshot['source_name']} | top: {top_name}\n{snapshot['received_at']}"))

    def _refresh_batch_selector(self) -> None:
        current = self.batch_selector.currentData()
        self.batch_selector.blockSignals(True)
        self.batch_selector.clear()
        self.batch_selector.addItem("All Batches", None)
        for batch in self.faculty_service.list_batches():
            self.batch_selector.addItem(batch["name"], batch["id"])
        index = self.batch_selector.findData(current)
        self.batch_selector.setCurrentIndex(index if index >= 0 else 0)
        self.batch_selector.blockSignals(False)

    def _broadcast_lan(self) -> None:
        self.lan_service.broadcast_leaderboard()

    def _listen_lan(self) -> None:
        self.lan_service.start_listener()
