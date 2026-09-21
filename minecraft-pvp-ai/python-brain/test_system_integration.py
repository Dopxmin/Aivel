"""
test_system_integration.py
End-to-end integration test verifying:
1. TCP socket bridge communication.
2. Human-parity observation and action exchange.
3. Bidirectional NLP chat reasoning (Spanish conversational AI).
4. Adaptive coaching reward modulation.
"""
import socket
import json
import time
import threading
from minecraft_env import MinecraftPvPEnv

def run_integration_test():
    print("[TEST] Initializing MinecraftPvPEnv...")
    env = MinecraftPvPEnv(host="127.0.0.1", port=5005)
    
    test_results = {
        "connected": False,
        "chat_replied": False,
        "coaching_adapted": False,
        "steps_completed": 0
    }

    def client_thread():
        time.sleep(0.5)
        print("[TEST-CLIENT] Connecting to bridge at 127.0.0.1:5005...")
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect(("127.0.0.1", 5005))
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        test_results["connected"] = True
        
        # 1. Initial greeting handshake
        greeting_state = {
            "paused": False,
            "player": {
                "x": 0.0, "y": 64.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0,
                "health": 20.0, "hurtTime": 0, "fallDistance": 0.0,
                "onGround": True, "isSprinting": False,
                "motionX": 0.0, "motionY": 0.0, "motionZ": 0.0
            },
            "target": {
                "exists": True, "name": "Zombie", "distance": 2.9,
                "dx": 0.0, "dy": 0.0, "dz": 2.9,
                "relativeYaw": 0.0, "relativePitch": 0.0,
                "health": 20.0, "hurtTime": 0,
                "crosshairOnTarget": True
            },
            "groundGrid": [0.0] * 9,
            "chat": "<soyasvel> Hola, ¿cómo estás?"
        }
        
        s.sendall((json.dumps(greeting_state) + "\n").encode("utf-8"))
        
        # Receive action
        buf = ""
        while "\n" not in buf:
            buf += s.recv(1024).decode("utf-8")
        line, buf = buf.split("\n", 1)
        action1 = json.loads(line)
        print("[TEST-CLIENT] Action 1 received:", action1)
        
        # 2. Step with coaching command
        coaching_state = {
            "paused": False,
            "player": {
                "x": 0.0, "y": 64.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0,
                "health": 20.0, "hurtTime": 0, "fallDistance": 0.0,
                "onGround": True, "isSprinting": True,
                "motionX": 0.0, "motionY": 0.0, "motionZ": 0.2
            },
            "target": {
                "exists": True, "name": "Zombie", "distance": 2.8,
                "dx": 0.0, "dy": 0.0, "dz": 2.8,
                "relativeYaw": 0.0, "relativePitch": 0.0,
                "health": 18.0, "hurtTime": 9,
                "crosshairOnTarget": True
            },
            "groundGrid": [0.0] * 9,
            "chat": "<soyasvel> sé más agresivo y mantén distancia"
        }
        s.sendall((json.dumps(coaching_state) + "\n").encode("utf-8"))
        
        while "\n" not in buf:
            buf += s.recv(1024).decode("utf-8")
        line, buf = buf.split("\n", 1)
        action2 = json.loads(line)
        print("[TEST-CLIENT] Action 2 received:", action2)
        if "chatReply" in action2:
            print("[TEST-CLIENT] Bot Chat Reply:", action2["chatReply"])
            test_results["chat_replied"] = True

        # Send a few normal combat ticks and check for async chat reply
        for i in range(8):
            time.sleep(0.05)
            tick_state = {
                "paused": False,
                "player": {
                    "x": 0.0, "y": 64.0, "z": 0.0, "yaw": 0.0, "pitch": 0.0,
                    "health": 20.0, "hurtTime": 0, "fallDistance": 0.0,
                    "onGround": True, "isSprinting": True,
                    "motionX": 0.0, "motionY": 0.0, "motionZ": 0.0
                },
                "target": {
                    "exists": True, "name": "Zombie", "distance": 2.85,
                    "dx": 0.0, "dy": 0.0, "dz": 2.85,
                    "relativeYaw": 0.0, "relativePitch": 0.0,
                    "health": 16.0, "hurtTime": 0,
                    "crosshairOnTarget": True
                },
                "groundGrid": [0.0] * 9
            }
            s.sendall((json.dumps(tick_state) + "\n").encode("utf-8"))
            while "\n" not in buf:
                buf += s.recv(1024).decode("utf-8")
            line, buf = buf.split("\n", 1)
            act = json.loads(line)
            if "chatReply" in act:
                print("[TEST-CLIENT] Received async chat reply:", act["chatReply"])
                test_results["chat_replied"] = True
            test_results["steps_completed"] += 1

        s.close()
        print("[TEST-CLIENT] Client closed cleanly.")

    # Start client in thread
    t = threading.Thread(target=client_thread, daemon=True)
    t.start()

    # Reset environment
    print("[TEST] Resetting env...")
    obs, info = env.reset()
    print(f"[TEST] Reset complete! Obs shape: {obs.shape}")

    # Perform steps
    import numpy as np
    dummy_action = np.array([0.8, 0.0, 0.0, -1.0, 0.9, 1.0, -1.0, 0.0, 0.0], dtype=np.float32)
    
    for step_i in range(6):
        obs, reward, terminated, truncated, info = env.step(dummy_action)
        print(f"[TEST] Step {step_i} complete | Reward: {reward:.3f}")
        time.sleep(0.05)

    coaching = env.chat_agent.get_coaching_modifiers()
    print("[TEST] Active coaching modifiers:", coaching)
    if coaching["spacing_mult"] > 1.0 or coaching["aggression_mult"] > 1.0:
        test_results["coaching_adapted"] = True

    env.close()
    
    print("\n================== TEST SUMMARY ==================")
    print(f"Connected: {test_results['connected']}")
    print(f"Chat Replied: {test_results['chat_replied']}")
    print(f"Coaching Adapted: {test_results['coaching_adapted']}")
    print(f"Steps Completed: {test_results['steps_completed']}")
    print("==================================================")
    
    assert test_results["connected"], "Client failed to connect"
    assert test_results["chat_replied"], "Agent failed to reply to chat"
    assert test_results["coaching_adapted"], "Agent failed to adapt coaching"
    print("\nALL INTEGRATION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_integration_test()
