import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from src.app import VoiceKhataController
from src.ledger import KhataLedger
from src.voice_client import SarvamVoiceClient

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Voice Khata Copilot</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }
    .wrap { max-width: 760px; margin: 0 auto; }
    .card { background: #1e293b; border-radius: 12px; padding: 20px; margin-bottom: 16px; border: 1px solid #334155; }
    .badge { display: inline-block; background: #0284c7; padding: 4px 10px; border-radius: 999px; font-size: 12px; }
    input, button { padding: 10px 14px; border-radius: 8px; border: 1px solid #475569; font-size: 15px; }
    input { width: 68%; background: #0f172a; color: #f8fafc; }
    button { background: #22c55e; color: #052e16; font-weight: 700; cursor: pointer; border: none; }
    .chips button { background: #334155; color: #e2e8f0; font-weight: 500; margin: 6px 6px 0 0; font-size: 13px; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid #334155; }
    #log { white-space: pre-wrap; color: #86efac; margin-top: 10px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <span class="badge">Voice Khata Copilot • APP_ENV=__ENV__</span>
      <h1>Voice-First Hinglish Khata Ledger</h1>
      <p>Speak or enter Hinglish commands (compound udhar/jama, voice undo, sabka hisab).</p>
      <input id="cmd" placeholder="e.g. Amitbhai ke khate mein paanch hazaar udhar" />
      <button onclick="sendCmd()">Run Command</button>
      <button onclick="startMic()" style="background:#38bdf8;color:#082f49;">Mic</button>
      <div class="chips">
        <button onclick="runPreset('Amitbhai ke khate mein paanch hazaar rupaye udhaar, Vikrambhai ke khate mein das hazaar rupaye jama')">+ Compound Entry</button>
        <button onclick="runPreset('Galti ho gayi wapas lo')">Undo Last</button>
        <button onclick="runPreset('Sabka hisab batao')">Sabka Hisab</button>
      </div>
      <div id="log"></div>
    </div>
    <div class="card">
      <h2>Live ACID SQLite Ledger</h2>
      <table><thead><tr><th>Customer</th><th>Net Balance (INR)</th></tr></thead><tbody id="rows"></tbody></table>
    </div>
  </div>
  <script>
    async function sendCmd(text) {
      const val = text ?? document.getElementById('cmd').value;
      if (!val.trim()) return;
      const res = await fetch('/api/command', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({text: val})});
      const data = await res.json();
      document.getElementById('log').textContent = data.responses.join('\\n');
      renderRows(data.balances);
    }
    function runPreset(t) { document.getElementById('cmd').value = t; sendCmd(t); }
    function renderRows(list) {
      const tbody = document.getElementById('rows');
      tbody.innerHTML = list.length ? list.map(r => `<tr><td>${r.name}</td><td>${r.balance}</td></tr>`).join('') : '<tr><td colspan="2">No entries yet.</td></tr>';
    }
    function startMic() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) { document.getElementById('log').textContent = 'Browser speech API unavailable; type or click a preset above.'; return; }
      const rec = new SR(); rec.lang = 'en-IN';
      rec.onresult = e => { const t = e.results[0][0].transcript; document.getElementById('cmd').value = t; sendCmd(t); };
      rec.start();
    }
    fetch('/api/balances').then(r => r.json()).then(d => renderRows(d.balances));
  </script>
</body>
</html>
"""


def render_home_html(app_env: str) -> str:
    return HTML_PAGE.replace("__ENV__", app_env)


def execute_web_command(controller: VoiceKhataController, text: str) -> dict:
    responses = controller.handle_transcript(text)
    bals = [{"name": b["name"], "balance": str(b["balance"])} for b in controller.ledger.get_all_balances()]
    return {"responses": responses, "balances": bals}


def make_handler(controller: VoiceKhataController):
    class KhataHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/api/balances":
                bals = [{"name": b["name"], "balance": str(b["balance"])} for b in controller.ledger.get_all_balances()]
                self._send_json(200, {"balances": bals})
                return
            html = render_home_html(controller.voice.app_env).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

        def do_POST(self) -> None:
            if self.path != "/api/command":
                self._send_json(404, {"error": "Not found"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            text = json.loads(raw or "{}").get("text", "")
            self._send_json(200, execute_web_command(controller, text))

        def log_message(self, format: str, *args) -> None:
            return

    return KhataHandler


def run_server(host: str = "0.0.0.0", port: int = 3000) -> None:
    db_path = os.getenv("DB_PATH", "./khata_ledger.db")
    controller = VoiceKhataController(KhataLedger(db_path), SarvamVoiceClient())
    server = ThreadingHTTPServer((host, port), make_handler(controller))
    print(f"Voice Khata Web UI running on http://{host}:{port} (APP_ENV={controller.voice.app_env})")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
