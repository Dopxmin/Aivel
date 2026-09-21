"""
Mock Minecraft client for testing the socket bridge without launching Minecraft.
Simulates a player and a dummy opponent in an arena.
"""
import socket
import json
import time

def run_mock_client(host="127.0.0.1", port=5000, ticks=50):
    print(f"[MockClient] Connecting to bridge server at {host}:{port}...")
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connected = False
    for _ in range(30):
        try:
            s.connect((host, port))
            connected = True
            break
        except ConnectionRefusedError:
            time.sleep(0.3)
    if not connected:
        raise ConnectionRefusedError(f"Could not connect to {host}:{port}")
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    print("[MockClient] Connected! Simulating ticks...")

    player_hp = 20.0
    target_hp = 20.0
    dist = 8.0

    buffer = ""

    for t in range(ticks):
        if t < 10:
            ai_mode = "PEACEFUL"
            hits = 0
            attacker = "None"
            target_exists = False
        elif t < 20:
            ai_mode = "WARNED"
            hits = (t - 10) // 3 + 1
            attacker = "Player123"
            target_exists = False
        else:
            ai_mode = "RETALIATING"
            hits = 4
            attacker = "Player123"
            target_exists = True

        state = {
            "paused": False,
            "player": {
                "x": 0.0, "y": 64.0, "z": 0.0,
                "yaw": 0.0, "pitch": 0.0,
                "health": player_hp,
                "hurtTime": 0,
                "fallDistance": 0.0,
                "onGround": True,
                "isSprinting": False,
                "motionX": 0.0, "motionY": 0.0, "motionZ": 0.0
            },
            "f3Sight": {
                "yaw": 0.0, "pitch": 0.0,
                "targetType": 3 if t >= 20 else 1,
                "targetDistance": dist if t >= 20 else 4.0,
                "blockName": "minecraft:stone",
                "entityName": "Player123" if t >= 20 else "None",
                "isHostile": False
            },
            "groundGrid": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            "threat": {
                "damageSeverity": 0.4 if t >= 20 else (0.05 if t >= 10 else 0.0),
                "hitsReceived": 4 if t >= 20 else (1 if t >= 10 else 0),
                "hasAttacker": t >= 10,
                "attackerDistance": dist,
                "attackerRelYaw": 0.0,
                "attackerWeapon": 1.0 if t >= 20 else 0.0,
                "attackerHealth": target_hp
            },
            "chatIntent": 0
        }

        # Send state
        s.sendall((json.dumps(state) + "\n").encode("utf-8"))

        # Receive action
        while "\n" not in buffer:
            data = s.recv(1024).decode("utf-8")
            if not data:
                break
            buffer += data

        line, buffer = buffer.split("\n", 1)
        action = json.loads(line)
        print(f"Tick {t:02d} | Bot Action: fwd={action.get('forward')} atk={action.get('attack')} dYaw={action.get('deltaYaw'):.1f} | Dist: {dist:.1f}m")

        # Simulate movement
        if action.get("forward"):
            dist = max(2.5, dist - 0.25)
        if action.get("attack") and dist <= 3.0:
            target_hp = max(0.0, target_hp - 1.5)

        time.sleep(0.05)  # 20 ticks per second

    print("[MockClient] Simulation finished cleanly.")
    s.close()

if __name__ == "__main__":
    run_mock_client()
