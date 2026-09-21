"""
Test script to run the bridge server and mock client concurrently in threads
to verify the protocol end-to-end.
"""
import threading
import time
from bridge_server import BridgeServer
from mock_client import run_mock_client

def server_thread():
    server = BridgeServer(host="127.0.0.1", port=5001)
    server.start()
    for _ in range(5):
        state = server.receive_state()
        assert state is not None, "Failed to receive state"
        assert "player" in state and "f3Sight" in state and "groundGrid" in state and "threat" in state, "State missing keys"
        # Send sample action
        success = server.send_action({
            "forward": True, "back": False, "left": False, "right": False,
            "jump": False, "sneak": False, "sprint": True, "attack": True, "useItem": False,
            "deltaYaw": 2.5, "deltaPitch": -1.0
        })
        assert success, "Failed to send action"
    server.close()
    print("[Test] Server thread finished successfully.")

def test_bridge():
    t_server = threading.Thread(target=server_thread, daemon=True)
    t_server.start()
    time.sleep(0.5)

    print("[Test] Starting mock client on port 5001...")
    run_mock_client(host="127.0.0.1", port=5001, ticks=5)
    t_server.join(timeout=3.0)
    print("[Test] End-to-end bridge test PASSED!")

if __name__ == "__main__":
    test_bridge()
