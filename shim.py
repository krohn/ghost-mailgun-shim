#!/usr/bin/env python3
"""Minimaler Mailgun-API-Ersatz: nimmt POST /v3/<domain>/messages von Ghost an
und liefert jede Mail einzeln per SMTP an Mailpit aus. Nur Standardbibliothek."""
import json, os, re, smtplib, sys, uuid
from email import message_from_bytes, policy
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SMTP_HOST = os.environ.get("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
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


class H(BaseHTTPRequestHandler):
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
        # Events/Statistiken: es gibt keine, Ghost zeigt dann keine Oeffnungen/Klicks.
        self.reply(200, {"items": [], "paging": {k: "http://mailgun-shim:8080" + self.path for k in ("first", "last", "next", "previous")}})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not re.fullmatch(r"/v3/[^/]+/messages", self.path.split("?")[0]):
            return self.reply(404, {"message": "not found"})
        try:
            form = parse_form(self.headers["Content-Type"], body)
            variables = json.loads((form.get("recipient-variables") or ["{}"])[0])
            recipients = form.get("to", [])
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30) as s:
                for r in recipients:
                    s.send_message(build(form, r, variables.get(r, {})))
            print(f"{len(recipients)} Mail(s) an {SMTP_HOST} uebergeben: {recipients}", flush=True)
            self.reply(200, {"id": f"<{uuid.uuid4()}@mailgun-shim>", "message": "Queued. Thank you."})
        except Exception as e:
            print("FEHLER:", repr(e), file=sys.stderr, flush=True)
            self.reply(500, {"message": str(e)})

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
