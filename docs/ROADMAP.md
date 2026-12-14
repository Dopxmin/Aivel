# Aivel Master Roadmap

Aivel progresses through **four sequential phases**. Do not start Phase $N+1$ until Phase $N$'s **Done Gate** passes reliably.

---

## Phase Overview

| Phase | Main Objective | What Aivel Actually Does | Done Gate (Pass / Fail) |
| :--- | :--- | :--- | :--- |
| **0. Foundation** | Headless Rust client on a local server/VM | Connects via `azalea` (`0.17.0+mc26.4`, Rust `nightly`), reads world/entity state, runs `Brain::act` + `learn_step` (< 50 ms/tick), logs JSONL transitions, saves/reloads weights. | Runs headless for **1 hour** without crashing or desyncing and logs clean transitions. |
| **1. Reflexes & Survival** | Basic learned survival skills | Navigates terrain, avoids hazards, gathers wood/stone/food, survives night cycles using imitation pre-training + `burn` policy (`safetensors`/`burnpack`) + SQLite world memory. | Survives **3 consecutive in-game nights** from a fresh spawn without human input. |
| **2. Combat & Pattern Memory** | Narrow arena mastery | Practices PvE (zombies/skeletons) and 1v1 PvP drills in an accelerated local arena, logging hit accuracy, spacing, and cooldowns to SQLite with persistent `burn` weights. | Defeats standard mobs reliably and measurably improves win rate over **100 logged arena duels**. |
| **3. Progression & Community** | Full run + public identity | Chains survival milestones toward the End while streaming status/highlights and interacting with the community (Discord/chat). | Completes progression checklist (**Iron → Nether → Stronghold**) on a fresh seed with live telemetry. |

---

## Immediate 2-Week Action Plan (Phase 0)

Focus strictly on **Phase 0**—ignore beating Minecraft and monetization for the next 14 days:

1. **Local Test Server**: Spin up a local Paper/Vanilla MC `26.4` server (`online-mode=false`, anti-cheat off) on your PC or Proxmox Linux VM.
2. **Rust Workspace & Dry-Run**: Verify `aivel-core`, `aivel-brain`, and `aivel-body` compile and pass `--dry-run` tests.
3. **First Live Connection**: Connect `aivel-body` to the local server, verify `Event::Init`, `Event::Tick`, and `Event::Chat` logging.
4. **Telemetry & Weight Persistence**: Confirm JSONL episode logs (`data/episodes/*.jsonl`) and `data/weights.json` are written and reloaded cleanly across restarts.
5. **1-Hour Stability Run**: Run Aivel headless for 60 minutes on the local sandbox and verify zero panics, zero memory leaks, and consistent tick rate.
