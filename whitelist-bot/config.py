"""Konfiguracja bota wczytywana ze zmiennych środowiskowych (plik .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _get_int(name: str) -> int | None:
    value = os.getenv(name)
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:  # pragma: no cover - błąd konfiguracji
        raise RuntimeError(f"Zmienna {name} musi być liczbą (ID), a jest: {value!r}") from exc


def _get_int_set(name: str) -> frozenset[int]:
    """Wczytuje zbiór ID rozdzielonych przecinkami, np. '111,222,333'."""
    value = os.getenv(name)
    if not value:
        return frozenset()
    result: set[int] = set()
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            result.add(int(part))
        except ValueError as exc:  # pragma: no cover - błąd konfiguracji
            raise RuntimeError(
                f"Zmienna {name} musi zawierać ID rozdzielone przecinkami, "
                f"a nieprawidłowa wartość to: {part!r}"
            ) from exc
    return frozenset(result)


@dataclass(frozen=True)
class Config:
    token: str
    # Kanał, na który trafiają zgłoszenia do zatwierdzenia przez adminów.
    admin_channel_id: int | None
    # Role, które mogą zatwierdzać/odrzucać zgłoszenia i używać /zrobplik.
    # Można podać wiele ID po przecinku. Jeśli puste, wystarczy uprawnienie
    # "Zarządzanie serwerem".
    admin_role_ids: frozenset[int]
    # Rola, która może używać /whitelista. Jeśli puste, może każdy.
    whitelist_role_id: int | None
    # Ograniczenie komend do jednego serwera (szybsza synchronizacja) - opcjonalne.
    guild_id: int | None

    @classmethod
    def load(cls) -> "Config":
        token = os.getenv("DISCORD_TOKEN")
        if not token:
            raise RuntimeError(
                "Brak DISCORD_TOKEN. Ustaw go w pliku .env (skopiuj .env.example)."
            )
        return cls(
            token=token,
            admin_channel_id=_get_int("ADMIN_CHANNEL_ID"),
            admin_role_ids=_get_int_set("ADMIN_ROLE_ID"),
            whitelist_role_id=_get_int("WHITELIST_ROLE_ID"),
            guild_id=_get_int("GUILD_ID"),
        )
