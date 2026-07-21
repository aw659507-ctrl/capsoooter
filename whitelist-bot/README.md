# Bot whitelisty Discord → Minecraft

Bot Discord, który pozwala graczom zgłaszać swój nick do whitelisty, adminom
zatwierdzać zgłoszenia przyciskiem, a na końcu wygenerować gotowy plik z
komendami `/whitelist add <nick>` do wklejenia na serwer Minecraft.

## Jak to działa

1. Gracz wpisuje `/whitelista nick:<swój_nick>`.
2. Bot wysyła zgłoszenie na kanał adminów z przyciskami **Zatwierdź** / **Odrzuć**.
3. Admin klika decyzję (może to zrobić tylko osoba z uprawnieniem
   „Zarządzanie serwerem" lub z ustawioną rolą admina).
4. Admin wpisuje `/zrobplik` — bot odsyła plik `whitelist.txt` z liniami:
   ```
   /whitelist add Nick1
   /whitelist add Nick2
   ```

Dane (zgłoszenia i zatwierdzone nicki) zapisywane są w `data.json`, więc
przetrwają restart bota.

## Wymagania

- Python 3.10+
- Bot na [Discord Developer Portal](https://discord.com/developers/applications)

## Konfiguracja bota w Discordzie

1. Wejdź na https://discord.com/developers/applications → **New Application**.
2. Zakładka **Bot** → **Reset Token** → skopiuj token (to `DISCORD_TOKEN`).
3. W sekcji **Installation** / **OAuth2** nadaj zakresy `bot` oraz
   `applications.commands` i zaproś bota na serwer.
4. Bot potrzebuje uprawnień do wysyłania wiadomości na kanale adminów.

> Ten bot używa tylko domyślnych intentów — nie trzeba włączać
> „Message Content Intent".

## Uruchomienie

```bash
pip install -r requirements.txt
cp .env.example .env      # uzupełnij wartości
python bot.py
```

## Zmienne środowiskowe (`.env`)

| Zmienna            | Wymagana | Opis                                                                 |
|--------------------|----------|---------------------------------------------------------------------|
| `DISCORD_TOKEN`    | tak      | Token bota.                                                          |
| `ADMIN_CHANNEL_ID` | tak      | ID kanału, na który trafiają zgłoszenia.                            |
| `ADMIN_ROLE_ID`    | nie      | ID ról mogących zatwierdzać i używać `/zrobplik`. Można podać wiele po przecinku (`111,222`). |
| `WHITELIST_ROLE_ID`| nie      | ID roli, która może używać `/whitelista`. Puste = każdy.            |
| `GUILD_ID`         | nie      | ID serwera — komendy zsynchronizują się natychmiast tylko na nim.   |

ID kanału/roli/serwera skopiujesz włączając w Discordzie **Ustawienia →
Zaawansowane → Tryb dewelopera**, a potem PPM na obiekcie → „Kopiuj ID".

## Komendy

| Komenda                  | Kto            | Opis                                              |
|--------------------------|----------------|---------------------------------------------------|
| `/whitelista nick:<nick>`| każdy          | Zgłasza nick do whitelisty.                        |
| `/zrobplik`              | admin          | Generuje plik z komendami `/whitelist add`.        |
