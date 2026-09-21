"""
BridgeServer: Resilient, low-latency TCP server linking Minecraft Forge mod and Python RL agent.
Supports indefinite pausing and auto-reconnection.
"""
import socket
import json
import logging
from typing import Optional, Dict, Any

logging.basicConfig(level=logging.INFO, format="[BridgeServer] %(asctime)s - %(message)s")

class BridgeServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.host = host
        self.port = port
        self.server_socket: Optional[socket.socket] = None
        self.conn: Optional[socket.socket] = None
        self.addr = None
        self._buffer = ""

    def start(self):
        """Start listening for Minecraft client connection."""
        if self.server_socket is None:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(1)
        self._wait_for_client()

    def _wait_for_client(self):
        """Accept connection from Minecraft client."""
        logging.info(f"Waiting for Minecraft Forge client on {self.host}:{self.port}...")
        self.conn, self.addr = self.server_socket.accept()
        # Short timeout on recv allows checking for interrupts while waiting
        self.conn.settimeout(1.0)
        self.conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._buffer = ""
        logging.info(f"Connected to Minecraft client at {self.addr}")

    def receive_state(self) -> Optional[Dict[str, Any]]:
        """Read a single newline-terminated JSON state packet from Minecraft."""
        if not self.conn:
            self._wait_for_client()

        while "\n" not in self._buffer:
            try:
                data = self.conn.recv(4096)
                if not data:
                    logging.info("Client disconnected. Waiting for Minecraft to reconnect...")
                    try:
                        self.conn.close()
                    except Exception:
                        pass
                    self.conn = None
                    self._wait_for_client()
                    continue
                self._buffer += data.decode("utf-8")
            except socket.timeout:
                # Normal while waiting for next tick or while paused; keep listening
                continue
            except (ConnectionResetError, BrokenPipeError):
                logging.info("Connection reset. Waiting for Minecraft to reconnect...")
                self.conn = None
                self._wait_for_client()
                continue
            except Exception as e:
                logging.error(f"Error receiving state: {e}")
                return None

        line, self._buffer = self._buffer.split("\n", 1)
        try:
            return json.loads(line)
        except json.JSONDecodeError as e:
            logging.error(f"Failed to parse JSON: {line} ({e})")
            return None

    def send_action(self, action: Dict[str, Any]) -> bool:
        """Send an action dictionary as a newline-terminated JSON packet."""
        if not self.conn:
            return False
        try:
            message = json.dumps(action) + "\n"
            self.conn.sendall(message.encode("utf-8"))
            return True
        except (ConnectionResetError, BrokenPipeError):
            logging.info("Client disconnected during send. Waiting for reconnection...")
            self.conn = None
            return False
        except Exception as e:
            logging.error(f"Error sending action: {e}")
            return False

    def close(self):
        """Close connections cleanly."""
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass
            self.conn = None
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass
            self.server_socket = None
        logging.info("Bridge server stopped.")
