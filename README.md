# GTD Board

Kleine lokale GTD-Anwendung (Getting Things Done) mit drei Prioritätskategorien
(A / B / C) und Drag & Drop.

## Start

```sh
python3 server.py
```

Dann im Browser öffnen: http://127.0.0.1:8000

Nur Python 3 (Standardbibliothek) nötig – keine Installation von Paketen.

## Funktionen

- Karten per Drag & Drop zwischen den Spalten A, B, C verschieben (inkl. Reihenfolge innerhalb einer Spalte)
- Neue Aufgabe über das Eingabefeld unter jeder Spalte
- Doppelklick auf eine Karte: Titel bearbeiten
- × auf einer Karte: löschen
- Alle Daten liegen in `gtd.db` (SQLite) im Projektverzeichnis

## REST-API

| Methode | Pfad | Body |
| --- | --- | --- |
| GET | `/api/cards` | – |
| POST | `/api/cards` | `{ "title": "…", "category": "A" }` |
| PATCH | `/api/cards/{id}` | `{ "title": "…" }` und/oder `{ "category": "B", "index": 0 }` |
| DELETE | `/api/cards/{id}` | – |

## Zugriff von mehreren Geräten

Standardmäßig lauscht der Server nur auf `127.0.0.1` (localhost).
Um von anderen Geräten im selben Netzwerk zuzugreifen, auf dem eigenen
Rechner/NAS z. B.:

```sh
HOST=0.0.0.0 PORT=8000 python3 server.py
```

und dann im Browser der anderen Geräte `http://<IP-des-Rechners>:8000` öffnen.
Da alle Daten in der Datei `gtd.db` liegen, kann die Datei alternativ auch
über einen Datei-Sync (z. B. Syncthing, Nextcloud) zwischen Geräten
synchronisiert werden.
