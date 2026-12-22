# Aivel Master Roadmap

Aivel progresses through **four sequential phases**. Do not start Phase $N+1$ until Phase $N$'s **Done Gate** passes reliably.

---

## Phase Overview

| Phase | Main Objective | What Aivel Actually Does | Done Gate (Pass / Fail) |
| :--- | :--- | :--- | :--- |
| **0. Foundation** | Headless Rust client on a local server/VM | Connects via `azalea` (`0.17.0+mc26.4`, Rust `nightly`), reads world/entity state, runs `Brain::act` + `learn_step` (< 50 ms/tick), logs JSONL transitions, saves/reloads weights. | **PASSED (2026-12-22)** — Ran headless for **108,000 ticks (~90 min)** against PaperMC 26.4 (`ep_1797958040.jsonl`, 68.53 MB, 0 bad lines, `steps_trained=152,332`, `cumulative_reward=1364.63`, `deaths=15`). |
| **1. Reflexes & Survival** | Basic learned survival skills | Navigates terrain, avoids hazards, gathers wood/stone/food, survives night cycles using imitation pre-training + `burn` policy (`safetensors`/`burnpack`) + SQLite world memory. | Survives **3 consecutive in-game nights** from a fresh spawn without human input. |
| **2. Combat & Pattern Memory** | Narrow arena mastery | Practices PvE (zombies/skeletons) and 1v1 PvP drills in an accelerated local arena, logging hit accuracy, spacing, and cooldowns to SQLite with persistent `burn` weights. | Defeats standard mobs reliably and measurably improves win rate over **100 logged arena duels**. |
| **3. Progression & Community** | Full run + public identity | Chains survival milestones toward the End while streaming status/highlights and interacting with the community (Discord/chat). | Completes progression checklist (**Iron → Nether → Stronghold**) on a fresh seed with live telemetry. |

---

## Phase 0 Action Plan (Completed — 2026-12-22)

1. [x] **Local Test Server**: PaperMC 26.4 build 71 (`online-mode=false`, anti-cheat off, `difficulty=peaceful`) running on Proxmox Linux VM (`192.168.100.93:25565`).
2. [x] **Rust Workspace & Dry-Run**: `aivel-core`, `aivel-brain`, and `aivel-body` compiled and passed all unit tests and `--dry-run`.
3. [x] **First Live Connection**: Connected `aivel-body` to PaperMC 26.4, verified `Event::Init`, `Event::Tick`, `Event::Chat`, and `< 50 ms` tick budget (`avg ~0.37 ms`, `max ~1.46 ms`, `0` over-budget ticks in smoke test).
4. [x] **Telemetry & Weight Persistence**: Confirmed `data/episodes/*.jsonl` and `data/weights.json` save/reload across restarts (`steps_trained=152,332`).
5. [x] **1-Hour Stability Run**: Completed **108,000 ticks** (`ep_1797958040.jsonl`, 68.53 MB, **0 bad lines**), exploring from `(-6.96, 39.00, -229.39)` to `(-52.70, 22.00, -281.65)`.
