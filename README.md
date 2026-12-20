# PiControl

PiControl ist eine deutschsprachige Weboberfläche für einen Raspberry Pi im lokalen Netz. Sie zeigt CPU, RAM, Temperatur, Laufwerke, Netzwerk, Container und Sicherungen. Über bestätigte Aktionen lassen sich Container neu starten, Sicherungen anfordern, APT-Paketlisten aktualisieren und der Rechner neu starten oder herunterfahren.

Das Frontend besteht aus HTML, CSS und JavaScript ohne Buildschritt oder CDN. Der Python-Webdienst kommuniziert über Unix-Sockets mit einem privilegierten Verwaltungsdienst. Die Oberfläche bleibt im privaten Netz. Der Verwaltungsdienst führt fest definierte Systembefehle mit Root-Rechten aus.

## Lokal testen

Unter Linux oder macOS mit Python ab 3.11 und `hashlib.scrypt` im Projektordner ausführen.

```sh
python3 -B tests/check.py
```

Die Tests verwenden die mitgelieferte Beispielkonfiguration, temporäre Unix-Sockets und zufällige Testpasswörter. Sie simulieren Systemaktionen, Telemetrie und DNS-Änderungen. Sie prüfen unter anderem die Ersteinrichtung, die Passwortgrenze von acht Zeichen und den Sitzungswechsel.

## Voraussetzungen für den Betrieb

Die Vorlagen richten sich an ein Debian-basiertes Raspberry-Pi-System mit systemd, Docker und Caddy. Sie gehen von vorhandenen Containern namens `adguardhome`, `caddy` und `uptime-kuma` aus. Die Integrationen verwenden die HTTPS-API von AdGuard Home, eine lokale SQLite-Datenbank von Uptime Kuma und ein vorhandenes Restic-Backup mit systemd-Dienst, Timer und gemeinsamem Dateilock. PiControl installiert diese Dienste nicht.

**Die Beispieladressen sind fiktiv.** Die Konfiguration in [deploy/site.example.toml](deploy/site.example.toml) enthält nur Einstellungen und Dateipfade. Lege Passwörter, Schlüssel, Zertifikate, DNS-Regeln und Sicherungen außerhalb des Git-Verzeichnisses ab. Teile keine unveränderten Status- oder Protokollantworten in öffentlichen Issues.

## Einrichtung

1. Richte den Systembenutzer und die Gruppe `picontrol` sowie die Gruppe `picontrol-caddy` ein. Der Caddy-Prozess benötigt deren Gruppen-ID für den Zugriff auf den Socket. Installiere `app/` und `web/` unter `/opt/picontrol/`. Nur Root darf diese Dateien ändern.
2. Kopiere die TOML-Vorlage nach `/etc/picontrol/site.toml` und setze Eigentümer und Modus auf `root:picontrol` und `0640`. Setze Hostname, Benutzername, LAN, IP des Einrichtungsgeräts, Server-IP und die erlaubten Proxy-Ziele. Passe die Dienstpfade und die geschützten Namen in `labels` an. Die UUID des Backup-Laufwerks bleibt bis zur Einrichtung leer. Die Passwortdateien für AdGuard und Restic dürfen nur für Root lesbar sein.
3. Erstelle `/opt/picontrol/bridge` mit `root:picontrol-caddy` und `0750`. Lege bei der ersten Einrichtung darin `routes.caddy` mit genau einer Zeile `# PiControl` und abschließendem Zeilenumbruch an. Setze `root:picontrol-caddy` und `0640`. Binde das Verzeichnis im Caddy-Container unter `/etc/caddy/picontrol` schreibgeschützt ein.
4. Übernimm [den Caddy-Ausschnitt](deploy/control.example.caddy) in die Hauptkonfiguration. Passe Hostname und Netz an die TOML-Datei an. Richte in Caddy den lokalen Admin-Socket `unix//tmp/picontrol-admin.sock` für das Nachladen ein. Die Hauptkonfiguration muss im Container unter `/etc/caddy/Caddyfile` liegen. Richte den DNS-Eintrag ein und prüfe die lokale Zertifizierungsstelle auf den Clients. Caddy muss die tatsächliche Client-IP sehen und den Header `X-PiControl-IP` selbst setzen.
5. Installiere die vier systemd-Units aus `deploy/` unter `/etc/systemd/system/`. Prüfe vor dem Start die Dateipfade und Berechtigungen. Die folgenden Befehle gelten für die Erstinstallation als Root.

```sh
systemctl daemon-reload
python3 -B /opt/picontrol/app/agent.py init
systemctl enable --now picontrol-agent.service picontrol.socket
```

Der Initialisierungsbefehl fragt das Erstpasswort verdeckt ab. Es gibt kein mitgeliefertes Passwort. Melde dich vom konfigurierten Einrichtungsgerät aus über HTTPS an und ersetze das Erstpasswort. Die Anwendung akzeptiert 8 bis 128 Zeichen. Verwende ein langes, zufällig erzeugtes Passwort. Der Passwortwechsel beendet bestehende Sitzungen.

## Betrieb

- Das Dashboard fragt alle 15 Sekunden den Status ab. Der Verlauf der letzten 24 Stunden liegt im Arbeitsspeicher und beginnt nach einem Neustart des Agenten neu.
- Die Domainverwaltung verknüpft Caddy-Routen mit DNS-Umschreibungen. Nur eigene Einträge sind löschbar. Prüfe bei einer unterbrochenen Änderung beide Dienste. Ein Neustart von DNS oder Proxy kann die Verbindung trennen.
- Bei Updates die Konfiguration, das Verzeichnis `/var/lib/picontrol` und die Bridge erhalten. `agent.py init` ist nur für neue Installationen vorgesehen.
- Optional auf dem eingerichteten Pi prüft `python3 -B tests/pi_smoke.py` als Root mit einem temporären Konto die lokalen Schnittstellen. Der Test liest echte Messwerte und Logauszüge. Verwaltungsaktionen sind simuliert.

Weitere Details stehen im [API-Vertrag](API.md).
