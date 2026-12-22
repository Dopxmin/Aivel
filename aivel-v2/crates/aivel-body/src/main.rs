use std::env;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use aivel_brain::{Brain, LinearPolicyBrain};
use aivel_core::{
    compute_reward, Action, EpisodeLogger, Observation, ReplayBuffer, RewardConfig,
    TransitionRecord, DEFAULT_REPLAY_CAPACITY,
};
use anyhow::Result;
use azalea::ecs::query::Without;
use azalea::entity::{metadata::AbstractMonster, Dead, LocalEntity, Position};
use azalea::prelude::*;
use azalea::WalkDirection;
use tracing::{info, warn};

const TICK_BUDGET_US: u64 = 50_000;

#[derive(Debug, Clone)]
struct Config {
    dry_run: bool,
    steps: u64,
    duration_secs: Option<u64>,
    max_ticks: Option<u64>,
    server: String,
    username: String,
    weights_path: PathBuf,
    log_dir: PathBuf,
}

impl Config {
    fn from_args_and_env() -> Self {
        let mut cfg = Self {
            dry_run: false,
            steps: 25,
            duration_secs: None,
            max_ticks: None,
            server: env::var("AIVEL_SERVER").unwrap_or_else(|_| "127.0.0.1:25565".to_string()),
            username: env::var("AIVEL_USERNAME").unwrap_or_else(|_| "Aivel".to_string()),
            weights_path: PathBuf::from(
                env::var("AIVEL_WEIGHTS").unwrap_or_else(|_| "data/weights.json".to_string()),
            ),
            log_dir: PathBuf::from(
                env::var("AIVEL_LOG_DIR").unwrap_or_else(|_| "data/episodes".to_string()),
            ),
        };

        let mut args = env::args().skip(1);
        while let Some(arg) = args.next() {
            match arg.as_str() {
                "--dry-run" => cfg.dry_run = true,
                "--steps" => {
                    if let Some(val) = args.next() {
                        if let Ok(parsed) = val.parse::<u64>() {
                            cfg.steps = parsed;
                        }
                    }
                }
                "--duration-secs" => {
                    if let Some(val) = args.next() {
                        if let Ok(parsed) = val.parse::<u64>() {
                            cfg.duration_secs = Some(parsed);
                        }
                    }
                }
                "--max-ticks" => {
                    if let Some(val) = args.next() {
                        if let Ok(parsed) = val.parse::<u64>() {
                            cfg.max_ticks = Some(parsed);
                        }
                    }
                }
                "--server" => {
                    if let Some(val) = args.next() {
                        cfg.server = val;
                    }
                }
                "--username" => {
                    if let Some(val) = args.next() {
                        cfg.username = val;
                    }
                }
                "--weights" => {
                    if let Some(val) = args.next() {
                        cfg.weights_path = PathBuf::from(val);
                    }
                }
                "--log-dir" => {
                    if let Some(val) = args.next() {
                        cfg.log_dir = PathBuf::from(val);
                    }
                }
                _ => {}
            }
        }
        cfg
    }
}

#[derive(Clone, Component, Default)]
struct AgentState {
    runtime: Arc<Mutex<Option<AgentRuntime>>>,
}

struct AgentRuntime {
    brain: LinearPolicyBrain,
    logger: EpisodeLogger,
    replay: ReplayBuffer,
    reward_cfg: RewardConfig,
    weights_path: PathBuf,
    prev_obs: Option<Observation>,
    prev_action: Option<Action>,
    step_count: u64,
    cumulative_reward: f32,
    deaths: u64,
    total_tick_us: u64,
    max_tick_us: u64,
    over_budget_ticks: u64,
    started_at: Instant,
    duration_secs: Option<u64>,
    max_ticks: Option<u64>,
}

impl AgentRuntime {
    fn new(cfg: &Config) -> Result<Self> {
        let mut brain = LinearPolicyBrain::default();
        if cfg.weights_path.exists() {
            brain.load_weights(&cfg.weights_path)?;
            info!(
                path = %cfg.weights_path.display(),
                steps = brain.steps_trained(),
                "Loaded existing brain weights"
            );
        }

        let ts = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_secs();
        let episode_id = format!("ep_{ts}");
        let logger = EpisodeLogger::new(&cfg.log_dir, &episode_id)?;
        info!(path = %logger.path().display(), "Initialized episode telemetry");

        Ok(Self {
            brain,
            logger,
            replay: ReplayBuffer::new(DEFAULT_REPLAY_CAPACITY),
            reward_cfg: RewardConfig::default(),
            weights_path: cfg.weights_path.clone(),
            prev_obs: None,
            prev_action: None,
            step_count: 0,
            cumulative_reward: 0.0,
            deaths: 0,
            total_tick_us: 0,
            max_tick_us: 0,
            over_budget_ticks: 0,
            started_at: Instant::now(),
            duration_secs: cfg.duration_secs,
            max_ticks: cfg.max_ticks,
        })
    }

    fn should_stop(&self) -> bool {
        let time_done = self
            .duration_secs
            .is_some_and(|secs| self.started_at.elapsed().as_secs() >= secs);
        let ticks_done = self
            .max_ticks
            .is_some_and(|limit| self.step_count >= limit);
        time_done || ticks_done
    }

    fn record_tick_latency(&mut self, elapsed_us: u64) {
        self.total_tick_us += elapsed_us;
        if elapsed_us > self.max_tick_us {
            self.max_tick_us = elapsed_us;
        }
        if elapsed_us > TICK_BUDGET_US {
            self.over_budget_ticks += 1;
        }
    }

    fn step_with_obs(&mut self, obs: Observation) -> Action {
        let done = obs.health <= 0.0;

        if let (Some(prev), Some(prev_action)) = (self.prev_obs.take(), self.prev_action.take()) {
            let breakdown = compute_reward(&prev, &obs, &self.reward_cfg);
            self.cumulative_reward += breakdown.total;
            if prev.health > 0.0 && obs.health <= 0.0 {
                self.deaths += 1;
            }
            self.brain
                .learn_step(&prev, prev_action, breakdown.total, &obs, done);
            self.step_count += 1;

            let record = TransitionRecord {
                step: self.step_count,
                prev,
                action: prev_action,
                reward: breakdown.total,
                next: obs.clone(),
                done,
            };
            if let Err(err) = self.logger.log(&record) {
                warn!(?err, "Failed to write transition telemetry");
            }
            self.replay.push(record);

            if self.step_count % 10 == 0 && self.replay.len() >= 16 {
                self.brain.learn_from_replay(&self.replay, 4);
            }
        }

        let next_action = self.brain.act(&obs);
        self.prev_obs = Some(obs);
        self.prev_action = Some(next_action);

        if self.step_count > 0 && self.step_count % 100 == 0 {
            if let Err(err) = self.brain.save_weights(&self.weights_path) {
                warn!(?err, "Failed to checkpoint weights");
            }
        }

        if self.step_count > 0 && self.step_count % 100 == 0 {
            let avg_tick_us = self.total_tick_us / self.step_count.max(1);
            let (x, y, z, health, food) = self
                .prev_obs
                .as_ref()
                .map(|o| (o.x, o.y, o.z, o.health, o.food))
                .unwrap_or((0.0, 0.0, 0.0, 0.0, 0.0));
            info!(
                step = self.step_count,
                x,
                y,
                z,
                health,
                food,
                avg_tick_us,
                max_tick_us = self.max_tick_us,
                over_budget_ticks = self.over_budget_ticks,
                deaths = self.deaths,
                cumulative_reward = self.cumulative_reward,
                replay_len = self.replay.len(),
                "Aivel tick health report"
            );
        }

        next_action
    }

    fn flush_all(&mut self) -> Result<()> {
        self.logger.flush()?;
        self.brain.save_weights(&self.weights_path)
    }
}

fn run_dry_run(cfg: &Config) -> Result<()> {
    let mut runtime = AgentRuntime::new(cfg)?;
    let mut sim = Observation::default();

    // Seed initial state so exactly `cfg.steps` transitions are logged.
    let mut action = runtime.step_with_obs(sim.clone());

    for step_idx in 0..cfg.steps {
        let mut dx = 0.0f32;
        let mut dz = 0.0f32;
        match action {
            Action::MoveForward | Action::JumpForward => dz = 0.22,
            Action::MoveBackward => dz = -0.18,
            Action::StrafeLeft => dx = -0.18,
            Action::StrafeRight => dx = 0.18,
            Action::TurnLeft => sim.yaw = (sim.yaw - 15.0).rem_euclid(360.0) - 180.0,
            Action::TurnRight => sim.yaw = (sim.yaw + 15.0).rem_euclid(360.0) - 180.0,
            _ => {}
        }

        sim.x += dx as f64;
        sim.z += dz as f64;
        sim.dx = dx;
        sim.dz = dz;

        if step_idx > 0 && step_idx % 12 == 0 {
            sim.health = (sim.health - 1.0).max(1.0);
            sim.in_combat = true;
        } else {
            sim.in_combat = false;
        }

        let tick_start = Instant::now();
        action = runtime.step_with_obs(sim.clone());
        let elapsed_us = tick_start.elapsed().as_micros() as u64;
        runtime.record_tick_latency(elapsed_us);
    }

    runtime.flush_all()?;
    let avg_tick_us = runtime.total_tick_us / runtime.step_count.max(1);
    println!(
        "Dry-run complete: steps={}, cumulative_reward={:.4}, avg_tick_us={}, max_tick_us={}, over_budget_ticks={}, weights={}, log={}",
        runtime.step_count,
        runtime.cumulative_reward,
        avg_tick_us,
        runtime.max_tick_us,
        runtime.over_budget_ticks,
        cfg.weights_path.display(),
        runtime.logger.path().display()
    );
    Ok(())
}

fn observe_bot(bot: &Client, prev: Option<&Observation>) -> Observation {
    let pos = bot.position().unwrap_or_default();
    let health = bot.health().unwrap_or(20.0);
    let food = bot.hunger().map(|h| h.food as f32).unwrap_or(20.0);
    let look = bot.direction().unwrap_or_default();
    let on_ground = bot.physics().map(|p| p.on_ground()).unwrap_or(true);

    let (dx, dy, dz) = if let Some(p) = prev {
        (
            (pos.x - p.x) as f32,
            (pos.y - p.y) as f32,
            (pos.z - p.z) as f32,
        )
    } else {
        (0.0, 0.0, 0.0)
    };

    let (nearest_entity_dist, nearest_entity_angle, nearest_entity_hostile) = bot
        .nearest_entity_by::<&Position, (Without<LocalEntity>, Without<Dead>)>(|p: &Position| {
            pos.distance_to(**p) <= 32.0
        })
        .ok()
        .flatten()
        .and_then(|entity_ref| {
            let e_pos = entity_ref.position().ok()?;
            let dist = pos.distance_to(e_pos).min(32.0) as f32;
            let rel_x = e_pos.x - pos.x;
            let rel_z = e_pos.z - pos.z;
            let target_yaw = (-rel_x).atan2(rel_z).to_degrees() as f32;
            let delta = (target_yaw - look.y_rot() + 180.0).rem_euclid(360.0) - 180.0;
            let hostile = entity_ref.get_component::<AbstractMonster>().is_some();
            Some((dist, delta, hostile))
        })
        .unwrap_or((32.0, 0.0, false));

    Observation {
        health,
        food,
        x: pos.x,
        y: pos.y,
        z: pos.z,
        dx,
        dy,
        dz,
        yaw: look.y_rot(),
        pitch: look.x_rot(),
        on_ground,
        nearest_entity_dist,
        nearest_entity_angle,
        nearest_entity_hostile,
        in_combat: prev.is_some_and(|p| health < p.health),
    }
}

fn apply_action(bot: &Client, action: Action) {
    if action != Action::JumpForward {
        let _ = bot.set_jumping(false);
    }

    match action {
        Action::Idle => bot.walk(WalkDirection::None),
        Action::MoveForward => bot.walk(WalkDirection::Forward),
        Action::MoveBackward => bot.walk(WalkDirection::Backward),
        Action::StrafeLeft => bot.walk(WalkDirection::Left),
        Action::StrafeRight => bot.walk(WalkDirection::Right),
        Action::JumpForward => {
            bot.walk(WalkDirection::Forward);
            let _ = bot.set_jumping(true);
        }
        Action::TurnLeft => {
            if let Ok(look) = bot.direction() {
                let _ = bot.set_direction(look.y_rot() - 15.0, look.x_rot());
            }
        }
        Action::TurnRight => {
            if let Ok(look) = bot.direction() {
                let _ = bot.set_direction(look.y_rot() + 15.0, look.x_rot());
            }
        }
        Action::Attack => {
            bot.walk(WalkDirection::None);
            if !bot.has_attack_cooldown() {
                if let Ok(pos) = bot.position() {
                    if let Ok(Some(target)) =
                        bot.nearest_entity_by::<&Position, (Without<LocalEntity>, Without<Dead>)>(
                            |p: &Position| pos.distance_to(**p) <= 4.0,
                        )
                    {
                        target.attack();
                    }
                }
            }
        }
        Action::UseItem => {
            bot.walk(WalkDirection::None);
            bot.start_use_item();
        }
    }
}

async fn handle(bot: Client, event: Event, state: AgentState) -> Result<()> {
    match event {
        Event::Init => {
            info!("Aivel body initialized and connected");
        }
        Event::Chat(msg) => {
            info!(chat = %msg.message().to_ansi(), "Chat received");
        }
        Event::Tick => {
            let tick_start = Instant::now();
            let (action, should_stop) = {
                let mut guard = state.runtime.lock().expect("runtime mutex poisoned");
                let Some(rt) = guard.as_mut() else {
                    return Ok(());
                };
                let obs = observe_bot(&bot, rt.prev_obs.as_ref());
                let action = rt.step_with_obs(obs);
                let elapsed_us = tick_start.elapsed().as_micros() as u64;
                rt.record_tick_latency(elapsed_us);
                (action, rt.should_stop())
            };
            apply_action(&bot, action);
            if should_stop {
                let mut guard = state.runtime.lock().expect("runtime mutex poisoned");
                if let Some(rt) = guard.as_mut() {
                    if let Err(err) = rt.flush_all() {
                        warn!(?err, "Failed to flush telemetry/weights on stop");
                    }
                    let avg_tick_us = rt.total_tick_us / rt.step_count.max(1);
                    info!(
                        steps = rt.step_count,
                        cumulative_reward = rt.cumulative_reward,
                        avg_tick_us,
                        max_tick_us = rt.max_tick_us,
                        over_budget_ticks = rt.over_budget_ticks,
                        log = %rt.logger.path().display(),
                        weights = %rt.weights_path.display(),
                        "Stop condition reached; flushed telemetry and exiting cleanly"
                    );
                }
                bot.disconnect();
                bot.exit();
                std::process::exit(0);
            }
        }
        Event::Disconnect(_) => {
            let mut guard = state.runtime.lock().expect("runtime mutex poisoned");
            if let Some(rt) = guard.as_mut() {
                if let Err(err) = rt.flush_all() {
                    warn!(?err, "Failed to save weights/telemetry on disconnect");
                }
            }
        }
        _ => {}
    }
    Ok(())
}

#[tokio::main]
async fn main() -> Result<()> {
    let cfg = Config::from_args_and_env();

    if cfg.dry_run {
        let _ = tracing_subscriber::fmt().try_init();
        return run_dry_run(&cfg);
    }

    let runtime = Arc::new(Mutex::new(Some(AgentRuntime::new(&cfg)?)));
    let state = AgentState {
        runtime: Arc::clone(&runtime),
    };

    let account = Account::offline(&cfg.username);
    info!(
        server = %cfg.server,
        username = %cfg.username,
        "Starting Aivel headless azalea client"
    );

    let exit = ClientBuilder::new()
        .set_handler(handle)
        .set_state(state)
        .start(account, cfg.server.as_str())
        .await;

    let mut guard = runtime.lock().expect("runtime mutex poisoned");
    if let Some(rt) = guard.as_mut() {
        rt.flush_all()?;
    }
    info!(?exit, "Aivel body stopped");
    Ok(())
}
