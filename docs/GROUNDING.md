# Aivel Project Grounding

> **Project:** Aivel — Autonomous Minecraft AI Agent (v2)
> **Repository:** `Dopxmin/Aivel`
> **Target:** Minecraft 1.21+ (`azalea` headless Rust client)
> **Archive:** `minecraft-pvp-ai/` (Days 1–3, Minecraft 1.8.9 Forge + Python PPO prototype)

---

## 1. Problem Statement

### Personal Motivation
Exploring reinforcement learning and autonomous agents through gaming while balancing study, work, and daily life.

### Operational System Problem
Humans have limited time and energy for repetitive in-game tasks, consistent community presence, and running repeatable AI training loops. Building complex AI systems from scratch without a concrete, lean testbed often stalls in theory or exhausts host/VM resources.

---

## 2. Solution & Identity

**Aivel** is a real autonomous AI agent—not a hardcoded `if/else` scripted bot—that starts in Minecraft and grows into a recognizable community presence.

Aivel follows a strict **Agent–Environment Feedback Loop**:
1. **Observe (`State`)**: Read compact numeric game state (health, food, position/velocity deltas, look angles, nearby entities).
2. **Decide (`Brain`)**: Choose an action via a learned policy/model (starting with online TD/linear policy, scaling to imitation + RL via `burn`).
3. **Act (`Body`)**: Execute the action in Minecraft through a lightweight headless Rust client.
4. **Learn (`Reward` + `Memory`)**: Compute an explicit reward signal, update policy weights, log transitions to disk (JSONL), and persist weights across sessions.

---

## 3. Architecture Split (`aivel-v2/`)

To keep the system modular, testable, and easy to run on a lightweight Linux VM (e.g., Proxmox):

| Crate | Role | Responsibilities |
| :--- | :--- | :--- |
| **`aivel-core`** | Shared Types & Math | Compact `Observation` vector (`FEATURE_DIM = 12`), discrete `Action` enum (10 actions), `RewardConfig` & `compute_reward`, and `EpisodeLogger` (JSONL transition telemetry). |
| **`aivel-brain`** | Policy & Learning | Decoupled `Brain` trait (`act`, `learn_step`, `save_weights`, `load_weights`) + `LinearPolicyBrain` (epsilon-greedy + online TD(0) updates + JSON weight persistence). Ready to swap in `burn` neural networks in Phase 1/2. |
| **`aivel-body`** | Headless Client | Rust `azalea` client connecting to a local offline server, bridging `Event::Tick` / `Event::Chat` to `Brain`, plus `--dry-run` mode for offline verification. |

---

## 4. Technical Principles & Compute Architecture

### Tick Rate & Latency Budget (< 50 ms)
- Minecraft runs on a fixed **20 ticks per second** clock (**1 tick = 50 ms**).
- The entire per-tick pipeline—reading packets from `azalea`, running policy inference, and sending movement/attack packets—must finish **well under 50 ms** so Aivel reacts cleanly without falling behind the server.

### Training vs. Inference Compute Separation
- **Training (`burn`)**: Neural network training (imitation learning + PPO/DQN) requires heavier matrix math and runs on your main GPU/CPU.
- **Inference (`azalea` + saved weights)**: Running a trained policy uses minimal CPU/RAM and deploys cleanly inside a lightweight Linux VM (e.g., Proxmox) by loading saved weights (`safetensors` / `burnpack`).

### 3-Tier Storage & Memory Stack
1. **Replay Buffer (In-Memory Ring Buffer)**: Fast RAM queue storing recent `(state, action, reward, next_state)` transitions during live training.
2. **Model Weights**: Disk checkpoints (`weights.json` in Phase 0 → `safetensors` / `burnpack` in Phase 1/2) so Aivel retains progress across restarts.
3. **Telemetry & World Memory**: Structured transition logs (JSONL in Phase 0) → **SQLite** in Phase 1+ for match win rates, death causes, and discovered coordinates (base, Nether portal, stronghold).

---

## 5. Constraints & Safety

1. **Local Sandbox Only**: Automated packet-level AI agents trigger anti-cheat systems on public servers. Early training and testing run strictly on a private local Paper/Vanilla server in offline mode with anti-cheat disabled.
2. **Lean Resource Budget**: Pure Rust (`azalea` on Rust `nightly` using Bevy ECS) + compact numeric state vectors avoid heavy JVM client rendering and raw pixel processing.
3. **Days 1–3 Archive**: The original `minecraft-pvp-ai/` (1.8.9 Forge mod + Python SB3 bridge) remains untouched as historical reference.
4. **Phased Discipline**: Do not jump to full Ender Dragon runs or monetization until the current phase's **Pass/Fail Done Gate** is verified.

---

## 6. Core Fundamentals Reference

- **Practical ML**: Tensors & linear/ReLU/Softmax layers, Behavioral Cloning (imitation pre-training), Reinforcement Learning (PPO/DQN).
- **Math Essentials**: Vectors/matrices (distances, yaw/pitch angles, dot products), gradients, and probability distributions (exploration vs. exploitation).
- **Rust & Systems**: `tokio` async networking, Bevy ECS (`azalea`), and native Rust ML (`burn`).
