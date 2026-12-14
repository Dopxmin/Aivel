# Aivel — Autonomous Minecraft AI Agent

Aivel is an autonomous Minecraft AI agent built with a decoupled **Body / Brain / Core** architecture in Rust (`azalea` 1.21.11 + policy learning + JSONL telemetry).

## Grounding & Architecture Docs (v2)
- [Project Grounding](docs/GROUNDING.md) — Problem statement, Body/Brain/Core split, and sandbox constraints
- [Master Roadmap](docs/ROADMAP.md) — Sequential Phases 0–3 with Pass/Fail Done Gates
- [Agent Specification](docs/AGENT_SPEC.md) — Observation vector (`FEATURE_DIM = 12`), 10 discrete actions, and reward shaping

## Quickstart (`aivel-v2/`)

```bash
cd aivel-v2

# Run unit tests across core, brain, and body
cargo test --workspace

# Verify the full Observation -> Brain -> Reward -> Telemetry -> Weights loop offline
cargo run -p aivel-body -- --dry-run --steps 20

# Connect to a local offline test server (1.21.11, anti-cheat off)
cargo run -p aivel-body -- --server 127.0.0.1:25565 --username Aivel
```

---

# Minecraft 1.8.9 PvP AI Framework (v1 Archive — Days 1–3)

A complete Reinforcement Learning setup for training an autonomous Minecraft 1.8.9 PvP agent from scratch (noob to master) using a Forge client mod and PPO (Proximal Policy Optimization).

---

## Project Structure

```
minecraft-pvp-ai/
├── python-brain/                # Python Reinforcement Learning Brain
│   ├── bridge_server.py         # Low-latency TCP server (Port 5000)
│   ├── minecraft_env.py         # Gymnasium Environment (Observations, Actions, Rewards)
│   ├── train.py                 # PPO training loop (Stable-Baselines3)
│   ├── test_agent.py            # Evaluation runner for saved checkpoints
│   ├── mock_client.py           # Simulated Minecraft client for testing
│   └── requirements.txt         # Python dependencies
│
├── minecraft-mod/               # Forge 1.8.9 Client Mod (Java)
│   ├── build.gradle             # ForgeGradle 2.1 build file
│   └── src/main/
│       ├── java/com/pvpai/
│       │   ├── PvPAIMod.java    # Mod entry point & keybinds (Toggle: K)
│       │   ├── bridge/
│       │   │   └── SocketClient.java      # TCP client to Python
│       │   └── handler/
│       │       └── ClientTickHandler.java # Tick state exporter & input injector
│       └── resources/
│           └── mcmod.info       # Mod metadata
│
└── README.md
```

---

## Getting Started

### 1. Set Up Python Brain
From the `python-brain/` directory:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Verify the Bridge with the Mock Client
You can test the Python bridge immediately without launching Minecraft:
1. Terminal 1 (Start training):
   ```bash
   python3 train.py --timesteps 500
   ```
2. Terminal 2 (Run mock client):
   ```bash
   python3 mock_client.py
   ```
You will see simulated ticks, actions, and reward updates.

---

### 3. Build & Install the Forge 1.8.9 Mod
Ensure you have **Java 8 JDK** installed:
* Ubuntu / Debian: `sudo apt install openjdk-8-jdk`

**Build via Gradle:**
```bash
cd minecraft-mod
./gradlew build
```
*(Or open the `minecraft-mod` folder in IntelliJ IDEA / Eclipse and run the `build` task).*

Copy the generated `.jar` from `minecraft-mod/build/libs/` into your Minecraft `.minecraft/mods` directory (running Forge 1.8.9).

---

### 4. Running a Real Duel Training Session
1. **Start Python Brain:**
   ```bash
   cd python-brain
   python3 train.py
   ```
2. **Launch Minecraft 1.8.9** with Forge and join your 1v1 arena server or singleplayer world.
3. Place an opponent (a second Minecraft client, a dummy bot, or another player).
4. Press **`K`** in-game. A chat message `[PvPAI] AI Control: ENABLED` will appear.
5. The AI starts as a "noob" making exploratory movements. As duels finish, it learns distance control, strafing, and hit-timing.
6. Checkpoints are automatically saved to `python-brain/checkpoints/` every 5,000 steps.

---

### 5. Evaluating Your Trained Model
To watch your trained agent play without random exploratory noise:
```bash
cd python-brain
python3 test_agent.py --model checkpoints/ppo_pvp_final.zip
```
Toggle `K` in-game and watch it duel!
