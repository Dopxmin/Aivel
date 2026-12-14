# Aivel Agent Specification (`aivel-v2`)

This document defines the exact contract between the **Body** (`azalea`), **Core** (`aivel-core`), and **Brain** (`aivel-brain`).

> **Latency Budget:** Minecraft runs at **20 TPS (50 ms/tick)**. Extracting `Observation` from `azalea` packet memory (Bevy ECS on Rust `nightly`), running `Brain::act`, and sending packets must stay **well under 50 ms**.

---

## 1. Observation Vector (`FEATURE_DIM = 12`)

Instead of raw video frames (which are slow and GPU-heavy), Aivel extracts compact, structured numbers directly from `azalea` packet memory (`Observation::to_feature_vec()`):

| Index | Field | Raw Meaning | Normalization |
| :--- | :--- | :--- | :--- |
| `0` | `health` | Player HP (`0.0..=20.0`) | `health / 20.0` (clamped `0..1`) |
| `1` | `food` | Hunger level (`0.0..=20.0`) | `food / 20.0` (clamped `0..1`) |
| `2` | `dx` | Delta X since last tick | `(dx / 2.0).clamp(-1.0, 1.0)` |
| `3` | `dy` | Delta Y since last tick | `(dy / 2.0).clamp(-1.0, 1.0)` |
| `4` | `dz` | Delta Z since last tick | `(dz / 2.0).clamp(-1.0, 1.0)` |
| `5` | `yaw` | Head yaw in degrees (`-180..=180`) | `(yaw / 180.0).clamp(-1.0, 1.0)` |
| `6` | `pitch` | Head pitch in degrees (`-90..=90`) | `(pitch / 90.0).clamp(-1.0, 1.0)` |
| `7` | `on_ground` | Grounded flag | `1.0` if true, else `0.0` |
| `8` | `nearest_entity_dist` | Distance to closest entity (`blocks`) | `(dist / 32.0).clamp(0.0, 1.0)` (`1.0` if none) |
| `9` | `nearest_entity_angle` | Relative yaw to closest entity (`deg`) | `(angle / 180.0).clamp(-1.0, 1.0)` |
| `10` | `nearest_entity_hostile` | Whether closest entity is hostile | `1.0` if true, else `0.0` |
| `11` | `in_combat` | Recent combat/damage flag | `1.0` if true, else `0.0` |

---

## 2. Discrete Action Space (`NUM_ACTIONS = 10`)

| Index | Variant | Body Execution (`azalea`) |
| :--- | :--- | :--- |
| `0` | `Idle` | Stop walking (`WalkDirection::None`) |
| `1` | `MoveForward` | Walk forward (`WalkDirection::Forward`) |
| `2` | `MoveBackward` | Walk backward (`WalkDirection::Backward`) |
| `3` | `StrafeLeft` | Walk left (`WalkDirection::Left`) |
| `4` | `StrafeRight` | Walk right (`WalkDirection::Right`) |
| `5` | `JumpForward` | Walk forward + jump |
| `6` | `TurnLeft` | Rotate yaw `-15°` |
| `7` | `TurnRight` | Rotate yaw `+15°` |
| `8` | `Attack` | Swing/attack target |
| `9` | `UseItem` | Use held item |

---

## 3. Reward Shaping (`compute_reward`)

Each tick transition `(prev, curr)` produces a `RewardBreakdown`:

| Term | Default Weight | Trigger |
| :--- | :--- | :--- |
| `survival` | `+0.01` | Awarded each tick while alive (`curr.health > 0.0`) |
| `damage_penalty` | `-1.0` per HP lost | When `curr.health < prev.health` |
| `heal_bonus` | `+0.2` per HP gained | When `curr.health > prev.health` |
| `food_bonus` | `+0.1` per food gained | When `curr.food > prev.food` |
| `movement_bonus` | `+0.02` | When horizontal displacement > `0.05` blocks |
| `death_penalty` | `-10.0` | When `prev.health > 0.0 && curr.health <= 0.0` |

`total = survival + damage_penalty + heal_bonus + food_bonus + movement_bonus + death_penalty`

---

## 4. Learning & Simulation Speed Strategy

Real-time Minecraft (20 TPS) is too slow to learn combat from scratch—10,000 fights would take days. Aivel combines:
1. **Imitation Pre-Training (Behavioral Cloning)**: Record human gameplay packets first (JSONL telemetry) so Aivel learns basic movement and aiming before trial-and-error RL.
2. **Accelerated Headless Simulation**: Run a local test server with tick-rate acceleration or fast arena resets so Aivel plays hundreds of episodes per minute.
3. **In-Memory Replay + Online/Batch Updates**: Store `(prev_obs, action, reward, next_obs)` in an in-memory ring buffer and train `burn` PPO/DQN policies on CPU/GPU.
4. **Checkpoint Persistence**: Save weights (`weights.json` in Phase 0 → `safetensors` / `burnpack` in Phase 1/2) on exit and periodically during long runs, and reload on startup so Aivel never resets to zero.
