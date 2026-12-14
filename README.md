# ghost-mailgun-shim

Mailgun API stand-in for Ghost newsletters. The service accepts Ghost's Mailgun calls and sends each mail individually over SMTP to a mail server, for example Mailpit.

Python standard library only. No dependencies. No build step.

## What it does

- Accepts `POST /v3/<domain>/messages`.
- Replaces `%recipient.<name>%` per recipient (name, unsubscribe link).
- Sets the headers `List-Unsubscribe`, `Message-Id`, `Sender` and `Reply-To`.
- Answers delivery statistics requests with an empty list.

## What it does not do

- No open or click statistics in Ghost.
- No authentication. Never expose the port to the internet.
- No delivery guarantee. The SMTP server behind it handles delivery.

## Requirements

- Docker with Compose.
- An SMTP server the service can reach (default: `mailpit:1025`).
- Ghost 6 (tested with 6.83).

## Installation

1. Copy `shim.py` and `compose.example.yml` to the server.
2. Rename `compose.example.yml` to `compose.yml`.
3. Adjust `SMTP_HOST`, `SMTP_PORT` and the `mail` network.
4. If Ghost runs in a different Compose file, put both services in the same Docker network.
5. Start the service with `docker compose up -d`.
6. Check the service: `docker compose exec <ghost-service> wget -qO- http://ghost-mailgun-shim:8080/health`. Expected answer: `{"ok": true}`.

## Switch Ghost over

1. In Ghost, open "Settings" → "Email newsletters". Enter any Mailgun domain and any key. Ghost only sends if both are set.
2. Set the setting `mailgun_base_url` to `http://ghost-mailgun-shim:8080/v3`. The admin interface only offers the Mailgun regions. Change the value in the database instead:
   `UPDATE settings SET value='http://ghost-mailgun-shim:8080/v3' WHERE \`key\`='mailgun_base_url';`
3. Restart Ghost.

To switch back, set the value to `https://api.eu.mailgun.net/v3` or `https://api.mailgun.net/v3` and restart Ghost.

## Test

1. Check the recipient list first. A real send goes to every selected member.
2. Publish a test post with a newsletter. Limit the recipients to your own address.
3. Check the service log for the line `1 mail(s) handed to <smtp-host>`.
4. Check in the SMTP server that the mail arrived.

## Settings

| Variable | Default | Meaning |
|----------|---------|---------|
| `SMTP_HOST` | `mailpit` | SMTP server |
| `SMTP_PORT` | `1025` | SMTP port, without encryption and without authentication |

## License

MIT, see `LICENSE`.
