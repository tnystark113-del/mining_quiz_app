"""Simple LAN leaderboard broadcast and listen helpers."""

from __future__ import annotations

import json
import socket
import threading
from contextlib import suppress

from app.config import LAN_BROADCAST_PORT
from app.database.db import Database
from app.services.leaderboard import LeaderboardService


class LanService:
    def __init__(self, db: Database, leaderboard_service: LeaderboardService) -> None:
        self.db = db
        self.leaderboard_service = leaderboard_service
        self._listener_thread: threading.Thread | None = None
        self._listener_stop = threading.Event()

    def broadcast_leaderboard(self, source_name: str = "Mining Quiz Lab") -> None:
        payload = {
            "source_name": source_name,
            "leaderboard": self.leaderboard_service.get_top(limit=10),
            "sent_at": self.db.now(),
        }
        data = json.dumps(payload).encode("utf-8")
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(data, ("255.255.255.255", LAN_BROADCAST_PORT))

    def start_listener(self) -> None:
        if self._listener_thread and self._listener_thread.is_alive():
            return
        self._listener_stop.clear()
        self._listener_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._listener_thread.start()

    def stop_listener(self) -> None:
        self._listener_stop.set()

    def _listen_loop(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", LAN_BROADCAST_PORT))
            sock.settimeout(1.0)
            while not self._listener_stop.is_set():
                with suppress(socket.timeout, OSError, json.JSONDecodeError):
                    data, _ = sock.recvfrom(65535)
                    payload = json.loads(data.decode("utf-8"))
                    self.leaderboard_service.store_lan_snapshot(payload.get("source_name", "LAN Source"), payload)
