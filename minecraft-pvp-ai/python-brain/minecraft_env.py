"""
MinecraftPvPEnv: Gymnasium Environment interface for 1.8.9 PvP.
Connects with Minecraft client via low-latency TCP bridge.
100% Neural Policy Driven (Zero static heuristics).
Includes asynchronous LLM generative reasoning via Gemini in in-game chat.
"""
import time
import numpy as np
import gymnasium as gym
from gymnasium import spaces
from typing import Dict, Any, Tuple, Optional
from bridge_server import BridgeServer
from dashboard_server import update_telemetry
from cognitive_chat import CognitiveChatAgent

class MinecraftPvPEnv(gym.Env):
    metadata = {"render_modes": ["human"]}

    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        super().__init__()
        self.bridge = BridgeServer(host=host, port=port)
        self.is_connected = False
        self.chat_agent = CognitiveChatAgent()

        # 24 continuous observations:
        # [0-4]: Player: [health, hurt, fall_dist, on_ground, is_sprinting]
        # [5-14]: Target: [exists, dist_norm, rel_yaw, rel_pitch, health, hurt, dx, dy, dz, crosshair_locked]
        # [15-23]: 3x3 Ground Elevation Grid (9 relative heights)
        self.observation_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(24,),
            dtype=np.float32
        )

        # 9 continuous actions in [-1.0, 1.0]:
        # [0]: forward/back, [1]: left/right, [2]: jump, [3]: sneak, [4]: sprint,
        # [5]: attack, [6]: useItem, [7]: delta_yaw, [8]: delta_pitch
        self.action_space = spaces.Box(
            low=-1.0,
            high=1.0,
            shape=(9,),
            dtype=np.float32
        )

        self.prev_target_health = 20.0
        self.prev_player_health = 20.0
        self.step_count = 0
        self.max_steps = 1200

    def _wait_if_paused(self, raw_state: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        is_paused = False
        while raw_state is not None and raw_state.get("paused", False):
            if not is_paused:
                print("\n[AI PAUSED] Manual control active. Press 'K' in Minecraft to transfer control to Neural Policy...", flush=True)
                is_paused = True
            
            # Allow chat communication even while paused
            if "chat" in raw_state:
                self.chat_agent.process_incoming_chat(raw_state["chat"])

            reply = self.chat_agent.poll_reply()
            if reply:
                self.bridge.send_action({"paused": True, "chatReply": reply})
            else:
                self.bridge.send_action({"paused": True})

            time.sleep(0.1)
            raw_state = self.bridge.receive_state()

        if is_paused and raw_state is not None:
            print("\n[AI RESUMED] 100% Neural Policy active. Real-time inference engaged.", flush=True)
            player = raw_state.get("player", {})
            target = raw_state.get("target", {})
            self.prev_player_health = player.get("health", 20.0)
            self.prev_target_health = target.get("health", 20.0)

        return raw_state

    def reset(self, seed=None, options=None) -> Tuple[np.ndarray, Dict[str, Any]]:
        super().reset(seed=seed)
        if not self.is_connected:
            self.bridge.start()
            self.is_connected = True

        self.prev_target_health = 20.0
        self.prev_player_health = 20.0
        self.step_count = 0

        # Neutral initial action
        self.bridge.send_action({
            "forward": False, "back": False, "left": False, "right": False,
            "jump": False, "sneak": False, "sprint": False, "attack": False, "useItem": False,
            "deltaYaw": 0.0, "deltaPitch": 0.0
        })

        raw_state = self.bridge.receive_state()
        raw_state = self._wait_if_paused(raw_state)
        if raw_state is None:
            obs = np.zeros(24, dtype=np.float32)
            return obs, {}

        if "chat" in raw_state:
            self.chat_agent.process_incoming_chat(raw_state["chat"])

        obs = self._process_observation(raw_state)
        return obs, {"raw_state": raw_state}

    def step(self, action: np.ndarray) -> Tuple[np.ndarray, float, bool, bool, Dict[str, Any]]:
        self.step_count += 1

        # 1. Translate network output directly to Minecraft inputs (100% Neural Control)
        coaching = self.chat_agent.get_coaching_modifiers()
        action_dict = {
            "forward": bool(action[0] > 0.0),
            "back": bool(action[0] < -0.3),
            "right": bool(action[1] > 0.3),
            "left": bool(action[1] < -0.3),
            "jump": bool(action[2] > 0.5),
            "sneak": bool(action[3] > 0.4),
            "sprint": bool(action[4] > 0.2),
            "attack": bool(action[5] > 0.20),
            "useItem": bool(action[6] > 0.3),
            "deltaYaw": float(action[7] * 20.0),
            "deltaPitch": float(action[8] * 15.0),
            "duelMode": bool(coaching.get("duel_mode", False))
        }

        # Check for asynchronous reply from Gemini LLM
        reply = self.chat_agent.poll_reply()
        if reply:
            action_dict["chatReply"] = reply

        # 2. Send action to Minecraft mod
        success = self.bridge.send_action(action_dict)
        if not success:
            return np.zeros(24, dtype=np.float32), 0.0, True, False, {"error": "connection_lost"}

        # 3. Receive new state
        raw_state = self.bridge.receive_state()
        raw_state = self._wait_if_paused(raw_state)
        if raw_state is None:
            return np.zeros(24, dtype=np.float32), 0.0, True, False, {"error": "disconnected"}

        # Process incoming user chat during active step
        if "chat" in raw_state:
            self.chat_agent.process_incoming_chat(raw_state["chat"])
        else:
            self.chat_agent.check_proactive_thought()

        # 4. Compute observation and reward
        obs = self._process_observation(raw_state)
        reward, terminated = self._compute_reward(raw_state, action_dict)
        truncated = self.step_count >= self.max_steps

        try:
            update_telemetry(obs, action_dict, reward, raw_state, self.step_count)
        except Exception:
            pass

        return obs, reward, terminated, truncated, {"raw_state": raw_state}

    def _process_observation(self, state: Dict[str, Any]) -> np.ndarray:
        player = state.get("player", {})
        target = state.get("target", {})
        ground = state.get("groundGrid", [0.0] * 9)

        # 1. Player Status (5)
        p_health = np.clip(player.get("health", 20.0) / 20.0, 0.0, 1.0)
        p_hurt = np.clip(player.get("hurtTime", 0) / 10.0, 0.0, 1.0)
        p_fall = np.clip(player.get("fallDistance", 0.0) / 10.0, 0.0, 1.0)
        p_ground = 1.0 if player.get("onGround", True) else 0.0
        p_sprint = 1.0 if player.get("isSprinting", False) else 0.0

        # 2. Target Status (10)
        t_exists = 1.0 if target.get("exists", False) else 0.0
        t_dist = np.clip(target.get("distance", 30.0) / 30.0, 0.0, 1.0)
        t_rel_yaw = np.clip(target.get("relativeYaw", 0.0) / 180.0, -1.0, 1.0)
        t_rel_pitch = np.clip(target.get("relativePitch", 0.0) / 90.0, -1.0, 1.0)
        t_hp = np.clip(target.get("health", 20.0) / 20.0, 0.0, 1.0)
        t_hurt = np.clip(target.get("hurtTime", 0) / 10.0, 0.0, 1.0)
        t_dx = np.clip(target.get("dx", 0.0) / 15.0, -1.0, 1.0)
        t_dy = np.clip(target.get("dy", 0.0) / 10.0, -1.0, 1.0)
        t_dz = np.clip(target.get("dz", 0.0) / 15.0, -1.0, 1.0)
        t_crosshair = 1.0 if target.get("crosshairOnTarget", False) else 0.0

        # 3. 3x3 Ground Elevation Matrix (9)
        norm_ground = []
        for i in range(9):
            val = ground[i] if i < len(ground) else 0.0
            norm_ground.append(float(np.clip(val / 5.0, -1.0, 1.0)))

        features = [
            p_health, p_hurt, p_fall, p_ground, p_sprint,
            t_exists, t_dist, t_rel_yaw, t_rel_pitch, t_hp, t_hurt, t_dx, t_dy, t_dz, t_crosshair
        ] + norm_ground

        return np.array(features, dtype=np.float32)

    def _compute_reward(self, state: Dict[str, Any], action_dict: Dict[str, Any]) -> Tuple[float, bool]:
        player = state.get("player", {})
        target = state.get("target", {})
        ground = state.get("groundGrid", [0.0] * 9)

        p_health = player.get("health", 20.0)
        fall_dist = player.get("fallDistance", 0.0)
        p_ground = player.get("onGround", True)

        t_exists = target.get("exists", False)
        t_dist = target.get("distance", 30.0)
        t_health = target.get("health", 20.0)
        crosshair_locked = target.get("crosshairOnTarget", False)
        coaching = self.chat_agent.get_coaching_modifiers()

        reward = 0.0
        terminated = False
        hits = 0
        misses = 0
        damage_dealt = 0.0

        # 1. Death Penalty & Victory
        if p_health <= 0.0:
            self.chat_agent.update_telemetry(state, self.step_count, dmg_taken=20.0)
            return -50.0, True

        if t_exists and t_health <= 0.0:
            reward += 50.0
            terminated = True

        # 2. Damage Taken Penalty
        damage_taken = max(0.0, self.prev_player_health - p_health)
        if damage_taken > 0.0:
            if fall_dist > 2.0 and not t_exists:
                reward -= damage_taken * 10.0
            else:
                reward -= damage_taken * 3.0

        if fall_dist > 3.0:
            reward -= 0.5 * fall_dist

        # Ground hazard penalty
        if len(ground) >= 9:
            center_h = ground[4]
            if center_h <= -8.0 or center_h == -10.0:
                reward -= 5.0

        # Penalize swinging at empty air when no opponent exists
        is_attacking = action_dict.get("attack", False)
        if not t_exists and is_attacking:
            reward -= 0.15

        # 3. Pure Neural Learning Rewards (Dense gradient signal)
        if t_exists:
            # Aim alignment reward: guide neural policy toward centering the crosshair
            rel_yaw_norm = abs(target.get("relativeYaw", 0.0)) / 180.0
            rel_pitch_norm = abs(target.get("relativePitch", 0.0)) / 90.0
            reward += 0.15 * (1.0 - rel_yaw_norm) + 0.10 * (1.0 - rel_pitch_norm)

            if crosshair_locked:
                reward += 0.25  # Crosshair accurately aligned on opponent's hitbox

            # Attack execution evaluation
            damage_dealt = max(0.0, self.prev_target_health - t_health)
            if damage_dealt > 0.0:
                hits += 1
                reward += damage_dealt * 6.0 * coaching["aggression_mult"]
                # Reach bonus: Landing hits from maximum human reach (2.65m - 3.15m)
                if 2.65 <= t_dist <= 3.15:
                    reward += 4.0 * coaching["spacing_mult"]
            elif is_attacking:
                if crosshair_locked and t_dist <= 3.2:
                    reward += 0.10
                elif not crosshair_locked or t_dist > 3.5:
                    reward -= 0.20  # Significant penalty for swinging blindly / out of reach
                    misses += 1

            # Combo Sprint-Reset (W-Tap / S-Tap) reinforcement
            if target.get("hurtTime", 0) >= 8:
                if action_dict.get("back", False) or not action_dict.get("forward", False):
                    reward += 0.40 * coaching["reset_mult"]

            # Dynamic 2.9m Spacing Envelope
            if t_dist <= 6.0:
                if 2.65 <= t_dist <= 3.05:
                    reward += 0.35 * coaching["spacing_mult"]
                elif t_dist < 2.0:
                    reward -= 0.25
                elif t_dist <= 3.5:
                    reward += 0.10

            # Lateral strafe in combat
            if t_dist <= 3.5 and (action_dict.get("left", False) or action_dict.get("right", False)):
                reward += 0.10 * coaching["strafe_mult"]

            # Approach reward when outside reach
            if 3.05 < t_dist < 15.0 and action_dict.get("forward", False):
                reward += 0.05 * coaching["aggression_mult"]
        else:
            # Natural Human Locomotion in Idle Mode
            if p_ground and p_health > 15.0:
                if action_dict.get("forward", False) and not action_dict.get("back", False):
                    reward += 0.06
                elif not action_dict.get("forward", False) and not action_dict.get("back", False):
                    reward += 0.02

                if action_dict.get("jump", False):
                    reward -= 0.20

            delta_yaw = abs(action_dict.get("deltaYaw", 0.0))
            delta_pitch = abs(action_dict.get("deltaPitch", 0.0))
            jerk = (delta_yaw + delta_pitch) / 35.0
            if jerk > 0.35:
                reward -= 0.04 * jerk

            player_pitch = player.get("pitch", 0.0)
            if abs(player_pitch) < 20.0:
                reward += 0.03
            elif abs(player_pitch) > 60.0:
                reward -= 0.06

        # Update cognitive chat awareness
        self.chat_agent.update_telemetry(
            state, self.step_count,
            hits=hits, misses=misses,
            dmg_dealt=damage_dealt, dmg_taken=damage_taken
        )

        self.prev_player_health = p_health
        self.prev_target_health = t_health
        return float(reward), terminated

    def close(self):
        self.bridge.close()
