#!/usr/bin/env python3
"""Minimal Mailgun API stand-in: accepts POST /v3/<domain>/messages from Ghost
and delivers each mail individually over SMTP. Standard library only."""
import json, os, re, smtplib, ssl, sys, uuid
from email import message_from_bytes, policy
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer



def setting(name, default=None):
    """Read NAME, or the contents of the file named in NAME_FILE (Docker secrets)."""
    path = os.environ.get(name + "_FILE")
    if path:
        with open(path) as f:
            return f.read().strip()
    return os.environ.get(name, default)


SMTP_HOST = setting("SMTP_HOST")
SMTP_PORT = int(setting("SMTP_PORT", "25"))
SMTP_SECURITY = setting("SMTP_SECURITY", "none").lower()  # none | starttls | ssl
SMTP_USER = setting("SMTP_USER")
SMTP_PASSWORD = setting("SMTP_PASSWORD")
if not SMTP_HOST or SMTP_SECURITY not in ("none", "starttls", "ssl"):
    sys.exit("Set SMTP_HOST (and optionally SMTP_SECURITY=none|starttls|ssl). See README.")
VAR = re.compile(r"%recipient\.([A-Za-z0-9_]+)%")


def parse_form(ctype, body):
    msg = message_from_bytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + body, policy=policy.default)
    form = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name:
            form.setdefault(name, []).append(part.get_content() if part.get_content_maintype() == "text" else part.get_payload(decode=True).decode())
    return form


def build(form, rcpt, variables):
    def sub(text):
        return VAR.sub(lambda m: str(variables.get(m.group(1), "")), text or "")

    first = lambda k: (form.get(k) or [None])[0]
    m = EmailMessage()
    m["From"] = first("from")
    m["To"] = rcpt
    m["Subject"] = sub(first("subject"))
    for h in ("Reply-To", "Sender", "Auto-Submitted", "X-Auto-Response-Suppress", "List-Unsubscribe", "List-Unsubscribe-Post", "Message-Id"):
        v = first("h:" + h)
        if v:
            v = sub(v.replace(", <%tag_unsubscribe_email%>", ""))
            m[h] = v
    m.set_content(sub(first("text")) or " ")
    if first("html"):
        m.add_alternative(sub(first("html")), subtype="html")
    return m


def smtp_connect():
    if SMTP_SECURITY == "ssl":
        s = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30, context=ssl.create_default_context())
    else:
        s = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
        if SMTP_SECURITY == "starttls":
            s.starttls(context=ssl.create_default_context())
    if SMTP_USER:
        s.login(SMTP_USER, SMTP_PASSWORD or "")
    return s


class H(BaseHTTPRequestHandler):
    def own_host(self):
        return (self.headers.get("Host") or "ghost-mailgun-shim:8080")

    def reply(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        # Events: none are kept, so Ghost shows no opens or clicks.
        self.reply(200, {"items": [], "paging": {k: "http://" + self.own_host() + self.path for k in ("first", "last", "next", "previous")}})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not re.fullmatch(r"/v3/[^/]+/messages", self.path.split("?")[0]):
            return self.reply(404, {"message": "not found"})
        try:
            form = parse_form(self.headers["Content-Type"], body)
            variables = json.loads((form.get("recipient-variables") or ["{}"])[0])
            recipients = form.get("to", [])
            with smtp_connect() as s:
                for r in recipients:
                    s.send_message(build(form, r, variables.get(r, {})))
            print(f"{len(recipients)} mail(s) handed to {SMTP_HOST}: {recipients}", flush=True)
            self.reply(200, {"id": f"<{uuid.uuid4()}@{self.own_host().split(':')[0]}>", "message": "Queued. Thank you."})
        except Exception as e:
            print("ERROR:", repr(e), file=sys.stderr, flush=True)
            self.reply(500, {"message": str(e)})

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
