# ghost-mailgun-shim

Ersatz für die Mailgun-API für Ghost-Newsletter. Der Dienst nimmt Ghosts Mailgun-Aufrufe an. Er sendet jede Mail einzeln per SMTP an einen Mail-Server, zum Beispiel Mailpit.

Nur Python-Standardbibliothek. Keine Abhängigkeiten. Kein Build.

## Was der Dienst kann

- Nimmt `POST /v3/<domain>/messages` an.
- Ersetzt `%recipient.<name>%` pro Empfänger (Name, Abmeldelink).
- Setzt die Kopfzeilen `List-Unsubscribe`, `Message-Id`, `Sender`, `Reply-To`.
- Antwortet auf Anfragen nach Zustellstatistiken mit einer leeren Liste.

## Was der Dienst nicht kann

- Keine Öffnungs- und Klickzahlen in Ghost.
- Keine Anmeldung. Veröffentlichen Sie den Port nie ins Internet.
- Keine Zustellgarantie. Die liefert der SMTP-Server dahinter.

## Voraussetzungen

- Docker mit Compose.
- Ein SMTP-Server, den der Dienst erreicht (Standard: `mailpit:1025`).
- Ghost 6 (getestet mit 6.83).

## Installation

1. Kopieren Sie `shim.py` und `compose.example.yml` auf den Server.
2. Benennen Sie `compose.example.yml` in `compose.yml` um.
3. Passen Sie `SMTP_HOST`, `SMTP_PORT` und das Netz `mail` an.
4. Wenn Ghost in einer anderen Compose-Datei läuft, tragen Sie beide Dienste in dasselbe Docker-Netz ein.
5. Starten Sie den Dienst mit `docker compose up -d`.
6. Prüfen Sie den Dienst: `docker compose exec <ghost-dienst> wget -qO- http://ghost-mailgun-shim:8080/health`. Erwartete Antwort: `{"ok": true}`.

## Ghost umstellen

1. Tragen Sie in Ghost unter „Settings“ → „Email newsletters“ eine beliebige Mailgun-Domain und einen beliebigen Schlüssel ein. Ghost sendet nur, wenn beides gesetzt ist.
2. Setzen Sie die Einstellung `mailgun_base_url` auf `http://ghost-mailgun-shim:8080/v3`. Die Oberfläche bietet nur Mailgun-Regionen an. Ändern Sie den Wert deshalb in der Datenbank:
   `UPDATE settings SET value='http://ghost-mailgun-shim:8080/v3' WHERE \`key\`='mailgun_base_url';`
3. Starten Sie Ghost neu.

Zum Zurückstellen setzen Sie den Wert auf `https://api.eu.mailgun.net/v3` oder `https://api.mailgun.net/v3` und starten Ghost neu.

## Test

1. Prüfen Sie zuerst den Empfängerkreis. Ein echter Versand geht an alle gewählten Mitglieder.
2. Veröffentlichen Sie einen Test-Artikel mit Newsletter. Begrenzen Sie die Empfänger auf Ihre Adresse.
3. Prüfen Sie im Log des Dienstes die Zeile `1 Mail(s) an <smtp-host> uebergeben`.
4. Prüfen Sie im SMTP-Server, ob die Mail angekommen ist.

## Einstellungen

| Variable | Standard | Bedeutung |
|----------|----------|-----------|
| `SMTP_HOST` | `mailpit` | SMTP-Server |
| `SMTP_PORT` | `1025` | SMTP-Port, ohne Verschlüsselung und ohne Anmeldung |

## Lizenz

MIT, siehe `LICENSE`.
