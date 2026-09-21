"""
Lightweight HTTP dashboard server streaming live AI neural brain telemetry.
Runs using pure Python standard library.
"""
import os
import json
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any

_latest_state: Dict[str, Any] = {
    "inputs": [0.0] * 14,
    "actions": {},
    "player": {"health": 20.0},
    "target": {"exists": False, "distance": 10.0, "health": 20.0},
    "reward": 0.0,
    "total_reward": 0.0,
    "steps": 0,
    "combat_ticks": 0
}
_state_lock = threading.Lock()
_html_content = ""

HTML_PATH = os.path.join(os.path.dirname(__file__), "dashboard.html")
if os.path.exists(HTML_PATH):
    with open(HTML_PATH, "r", encoding="utf-8") as f:
        _html_content = f.read()

class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global _latest_state, _html_content
        if self.path == "/" or self.path == "/index.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            # Reload HTML if modified
            if os.path.exists(HTML_PATH):
                with open(HTML_PATH, "r", encoding="utf-8") as f:
                    _html_content = f.read()
            self.wfile.write(_html_content.encode("utf-8"))

        elif self.path == "/api/state":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            with _state_lock:
                payload = json.dumps(_latest_state)
            self.wfile.write(payload.encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Suppress noisy HTTP request logging
        return

def update_telemetry(obs, action_dict, reward, raw_state, steps):
    global _latest_state
    with _state_lock:
        player = raw_state.get("player", {})
        target = raw_state.get("target", {})
        ground = raw_state.get("groundGrid", [])
        prev_total = _latest_state.get("total_reward", 0.0)
        prev_combat = _latest_state.get("combat_ticks", 0)

        is_combat = target.get("exists", False) and target.get("distance", 30.0) <= 5.0

        _latest_state = {
            "inputs": [float(x) for x in obs],
            "actions": action_dict,
            "player": player,
            "target": target,
            "groundGrid": ground,
            "reward": float(reward),
            "total_reward": prev_total + float(reward),
            "steps": steps,
            "combat_ticks": prev_combat + (1 if is_combat else 0)
        }

def start_dashboard_server(host="0.0.0.0", port=8080):
    server = ThreadingHTTPServer((host, port), DashboardHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print(f"[DASHBOARD] Telemetry server active: http://localhost:{port}")
    return server

if __name__ == "__main__":
    import time
    start_dashboard_server(port=8080)
    print("Test dashboard server running on http://localhost:8080... Press Ctrl+C to stop.")
    while True:
        time.sleep(1)
