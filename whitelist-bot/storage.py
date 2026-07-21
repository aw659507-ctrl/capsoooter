"""Prosta trwała pamięć oparta na pliku JSON.

Trzymamy zgłoszenia oczekujące oraz listę zatwierdzonych nicków, żeby dane
przetrwały restart bota i żeby /zrobplik miał z czego generować plik.
"""
from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path

DATA_FILE = Path(__file__).with_name("data.json")

# Statusy zgłoszenia.
STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"


@dataclass
class Request:
    nick: str
    user_id: int          # Discord ID gracza, który zgłosił nick.
    user_name: str        # Nazwa gracza (do wyświetlenia).
    status: str = STATUS_PENDING
    message_id: int | None = None   # ID wiadomości ze zgłoszeniem na kanale adminów.
    handled_by: int | None = None   # Discord ID admina, który obsłużył zgłoszenie.


class Storage:
    """Wątkowo-bezpieczny magazyn zgłoszeń zapisywany do JSON."""

    def __init__(self, path: Path = DATA_FILE) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._requests: list[Request] = []
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        self._requests = [Request(**item) for item in raw.get("requests", [])]

    def _save(self) -> None:
        payload = {"requests": [asdict(r) for r in self._requests]}
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._path)

    def add_request(self, nick: str, user_id: int, user_name: str) -> Request:
        with self._lock:
            req = Request(nick=nick, user_id=user_id, user_name=user_name)
            self._requests.append(req)
            self._save()
            return req

    def set_message_id(self, nick: str, user_id: int, message_id: int) -> None:
        with self._lock:
            for req in self._requests:
                if req.nick == nick and req.user_id == user_id and req.status == STATUS_PENDING:
                    req.message_id = message_id
                    break
            self._save()

    def find_by_message(self, message_id: int) -> Request | None:
        with self._lock:
            for req in self._requests:
                if req.message_id == message_id:
                    return req
            return None

    def has_pending_or_approved(self, nick: str) -> bool:
        with self._lock:
            lowered = nick.lower()
            return any(
                r.nick.lower() == lowered and r.status in (STATUS_PENDING, STATUS_APPROVED)
                for r in self._requests
            )

    def resolve(self, message_id: int, status: str, handled_by: int) -> Request | None:
        with self._lock:
            for req in self._requests:
                if req.message_id == message_id and req.status == STATUS_PENDING:
                    req.status = status
                    req.handled_by = handled_by
                    self._save()
                    return req
            return None

    def approved_nicks(self) -> list[str]:
        """Unikalne, zatwierdzone nicki w kolejności zgłoszeń."""
        with self._lock:
            seen: set[str] = set()
            result: list[str] = []
            for req in self._requests:
                if req.status != STATUS_APPROVED:
                    continue
                key = req.nick.lower()
                if key in seen:
                    continue
                seen.add(key)
                result.append(req.nick)
            return result
