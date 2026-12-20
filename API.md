# PiControl HTTP-API

Alle Anfragen verwenden die konfigurierte HTTPS-Origin und dieselbe Sitzung. POST erfordert einen JSON-Body, `Content-Type: application/json`, `X-PiControl: 1` und den passenden Origin-Header. Der Browser verwaltet das Sitzungscookie. Ergebnisse und Fehler werden als JSON zurückgegeben. Fehler haben das Feld `error`. Bei HTTP 401 ist eine Anmeldung erforderlich.

## Sitzung

| Methode | Pfad | JSON-Felder |
|---|---|---|
| GET | `/api/session` | – |
| POST | `/api/login` | `username`, `password` |
| POST | `/api/password` | `current`, `password` |
| POST | `/api/logout` | leeres Objekt |

Antwortfelder sind `authenticated`, `setup` und `username`. Während der Einrichtung ist die Anmeldung auf die konfigurierte Quell-IP begrenzt. Bis zum Passwortwechsel bleiben Status, Protokolle und Aktionen gesperrt. Neue Passwörter müssen 8 bis 128 Zeichen lang sein und vom bisherigen Passwort abweichen.

## Status und Protokolle

`GET /api/status` liefert den aktuellen Messstand. Zeitangaben sind Unix-Sekunden, Speichergrößen sind Bytes. Nicht verfügbare Messwerte können null sein. Dieses synthetische Beispiel verwendet ausschließlich Dokumentationsadressen.

```json
{
  "time": 1700000000, "host": "demo", "ip": "192.0.2.10", "model": "Raspberry Pi", "os": "Debian",
  "kernel": "Linux", "uptime": 3600, "temp": 42, "cpu": 12, "ram": 25, "ramTotal": 4294967296,
  "load": [0.2, 0.1, 0.1], "history": [{"time": 1700000000, "cpu": 12, "ram": 25, "temp": 42}],
  "disks": [{"name": "System", "mount": "/", "total": 1000000000, "free": 700000000, "percent": 30}],
  "containers": [{"name": "caddy", "version": null, "image": "caddy", "status": "running", "health": null,
    "restarts": 0, "started": 1699996400, "ports": [], "id": "demo"}],
  "network": [{"name": "eth0", "ip": "192.0.2.10/24", "state": "UP", "rx": 1024, "tx": 512}],
  "backup": {"last": null, "next": null, "result": "Unbekannt", "count": null, "timer": false, "mounted": false, "snapshots": []},
  "domains": [{"name": "Demo", "domain": "demo.home.arpa", "target": "http://192.0.2.30:8080",
    "dns": "192.0.2.10", "code": 200, "expires": null, "online": true, "custom": true}],
  "monitors": [{"name": "Demo", "ok": true, "time": 1700000000, "ping": 3}],
  "adguard": {"enabled": true, "queries": 100, "blocked": 10, "percent": 10, "version": null},
  "updates": [], "units": [], "events": [], "docker": null, "warnings": []
}
```

`GET /api/logs?name=system` liefert ein Objekt mit dem Array `lines`. Quellen sind `system`, `backup`, `adguardhome`, `caddy` und `uptime-kuma`. Auch gefilterte Protokolle können vertrauliche Informationen enthalten.

## Bestätigte Aktionen

`POST /api/action` erwartet `action` und das aktuelle `password`. Unterstützte Werte sind `restart` mit Containerfeld `name`, `backup`, `check-updates`, `reboot` und `poweroff`. Die Updateprüfung installiert keine Pakete.

`POST /api/domain` erwartet `action` mit `add` oder `remove`, `domain` und `password`. Neue Einträge benötigen zusätzlich `target` als HTTP(S)-URL mit freigegebener IPv4-Adresse, explizitem Port und ohne Pfad. Nur ein einzelner Name unter `.home.arpa` ist erlaubt. Geschützte Einträge können nicht entfernt werden.

Beide Endpunkte liefern bei Erfolg ein Objekt mit dem Feld `message`.
