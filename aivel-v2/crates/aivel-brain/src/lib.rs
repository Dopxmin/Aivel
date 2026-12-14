use std::fs;
use std::path::Path;

use aivel_core::{Action, Observation, ReplayBuffer, FEATURE_DIM, NUM_ACTIONS};
use anyhow::Result;
use rand::Rng;
use serde::{Deserialize, Serialize};

/// Decoupled decision-making interface for Aivel.
pub trait Brain: Send + Sync {
    fn act(&mut self, obs: &Observation) -> Action;
    fn learn_step(
        &mut self,
        prev: &Observation,
        action: Action,
        reward: f32,
        next: &Observation,
        done: bool,
    );
    fn save_weights(&self, path: &Path) -> Result<()>;
    fn load_weights(&mut self, path: &Path) -> Result<()>;
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct LinearWeights {
    weights: [[f32; FEATURE_DIM]; NUM_ACTIONS],
    biases: [f32; NUM_ACTIONS],
    learning_rate: f32,
    gamma: f32,
    epsilon: f32,
    steps_trained: u64,
}

impl Default for LinearWeights {
    fn default() -> Self {
        Self {
            weights: [[0.0; FEATURE_DIM]; NUM_ACTIONS],
            biases: [0.0; NUM_ACTIONS],
            learning_rate: 0.01,
            gamma: 0.95,
            epsilon: 0.15,
            steps_trained: 0,
        }
    }
}

/// Lightweight linear Q-policy with epsilon-greedy exploration and online TD(0) updates.
#[derive(Debug, Clone, Default)]
pub struct LinearPolicyBrain {
    inner: LinearWeights,
}

impl LinearPolicyBrain {
    pub fn new(learning_rate: f32, gamma: f32, epsilon: f32) -> Self {
        Self {
            inner: LinearWeights {
                learning_rate,
                gamma,
                epsilon,
                ..Default::default()
            },
        }
    }

    pub fn steps_trained(&self) -> u64 {
        self.inner.steps_trained
    }

    pub fn learn_from_replay(&mut self, buffer: &ReplayBuffer, batch_size: usize) {
        if buffer.is_empty() || batch_size == 0 {
            return;
        }
        let mut rng = rand::thread_rng();
        let len = buffer.len();
        let samples = batch_size.min(len);
        for _ in 0..samples {
            let idx = rng.gen_range(0..len);
            if let Some(rec) = buffer.get(idx) {
                self.learn_step(&rec.prev, rec.action, rec.reward, &rec.next, rec.done);
            }
        }
    }

    fn q_values(&self, features: &[f32; FEATURE_DIM]) -> [f32; NUM_ACTIONS] {
        let mut out = [0.0f32; NUM_ACTIONS];
        for (a_idx, q) in out.iter_mut().enumerate() {
            let mut sum = self.inner.biases[a_idx];
            for (f_idx, &f) in features.iter().enumerate() {
                sum += self.inner.weights[a_idx][f_idx] * f;
            }
            *q = sum;
        }
        out
    }

    fn best_action_index(&self, features: &[f32; FEATURE_DIM]) -> usize {
        let qs = self.q_values(features);
        let mut best_idx = 0;
        let mut best_val = if qs[0].is_finite() {
            qs[0]
        } else {
            f32::NEG_INFINITY
        };
        for (idx, &val) in qs.iter().enumerate().skip(1) {
            if val.is_finite() && val > best_val {
                best_val = val;
                best_idx = idx;
            }
        }
        best_idx
    }
}

impl Brain for LinearPolicyBrain {
    fn act(&mut self, obs: &Observation) -> Action {
        let mut rng = rand::thread_rng();
        if rng.gen::<f32>() < self.inner.epsilon {
            return Action::from_index(rng.gen_range(0..NUM_ACTIONS));
        }
        let features = obs.to_feature_vec();
        Action::from_index(self.best_action_index(&features))
    }

    fn learn_step(
        &mut self,
        prev: &Observation,
        action: Action,
        reward: f32,
        next: &Observation,
        done: bool,
    ) {
        if !reward.is_finite() {
            return;
        }

        let prev_f = prev.to_feature_vec();
        let next_f = next.to_feature_vec();
        let a_idx = action.index();

        let current_q = self.q_values(&prev_f)[a_idx];
        let next_max_q = if done {
            0.0
        } else {
            let next_qs = self.q_values(&next_f);
            let max_q = next_qs
                .into_iter()
                .filter(|q| q.is_finite())
                .fold(f32::NEG_INFINITY, f32::max);
            if max_q.is_finite() {
                max_q
            } else {
                0.0
            }
        };

        let target = reward + self.inner.gamma * next_max_q;
        let raw_td = target - current_q;
        if !raw_td.is_finite() {
            return;
        }
        let td_error = raw_td.clamp(-10.0, 10.0);
        let lr = self.inner.learning_rate;

        self.inner.biases[a_idx] = (self.inner.biases[a_idx] + lr * td_error).clamp(-100.0, 100.0);
        for (f_idx, &f) in prev_f.iter().enumerate() {
            if f.is_finite() {
                self.inner.weights[a_idx][f_idx] =
                    (self.inner.weights[a_idx][f_idx] + lr * td_error * f).clamp(-100.0, 100.0);
            }
        }
        self.inner.steps_trained += 1;
    }

    fn save_weights(&self, path: &Path) -> Result<()> {
        if let Some(parent) = path.parent() {
            if !parent.as_os_str().is_empty() {
                fs::create_dir_all(parent)?;
            }
        }
        let json = serde_json::to_string_pretty(&self.inner)?;
        fs::write(path, json)?;
        Ok(())
    }

    fn load_weights(&mut self, path: &Path) -> Result<()> {
        let content = fs::read_to_string(path)?;
        self.inner = serde_json::from_str(&content)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn greedy_action_selects_highest_bias_when_weights_zero() {
        let mut brain = LinearPolicyBrain::new(0.05, 0.95, 0.0);
        brain.inner.biases[Action::JumpForward.index()] = 1.5;
        let obs = Observation::default();
        assert_eq!(brain.act(&obs), Action::JumpForward);
    }

    #[test]
    fn learn_step_updates_weights_and_round_trips() {
        let mut brain = LinearPolicyBrain::new(0.1, 0.9, 0.0);
        let prev = Observation::default();
        let next = Observation {
            dx: 0.5,
            ..Default::default()
        };

        brain.learn_step(&prev, Action::MoveForward, 2.0, &next, false);
        assert_eq!(brain.steps_trained(), 1);
        assert!(brain.inner.biases[Action::MoveForward.index()] > 0.0);
        assert_eq!(brain.act(&prev), Action::MoveForward);

        let path = std::env::temp_dir().join(format!(
            "aivel_brain_test_{}.json",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        brain.save_weights(&path).unwrap();

        let mut loaded = LinearPolicyBrain::default();
        loaded.load_weights(&path).unwrap();
        assert_eq!(loaded.steps_trained(), 1);
        assert_eq!(loaded.inner.biases, brain.inner.biases);
        assert_eq!(loaded.inner.weights, brain.inner.weights);

        let _ = fs::remove_file(&path);
    }

    #[test]
    fn learn_step_ignores_non_finite_rewards() {
        let mut brain = LinearPolicyBrain::new(0.1, 0.9, 0.0);
        let obs = Observation::default();
        brain.learn_step(&obs, Action::Attack, f32::NAN, &obs, false);
        brain.learn_step(&obs, Action::Attack, f32::INFINITY, &obs, false);
        assert_eq!(brain.steps_trained(), 0);
        assert!(brain.inner.biases.iter().all(|b| b.is_finite()));
    }

    #[test]
    fn learn_from_replay_trains_from_buffer() {
        let mut brain = LinearPolicyBrain::new(0.1, 0.9, 0.0);
        let mut buf = ReplayBuffer::new(16);
        for step in 1..=8 {
            buf.push(aivel_core::TransitionRecord {
                step,
                prev: Observation::default(),
                action: Action::MoveForward,
                reward: 1.0,
                next: Observation::default(),
                done: false,
            });
        }

        brain.learn_from_replay(&buf, 4);
        assert_eq!(brain.steps_trained(), 4);
        assert!(brain.inner.biases[Action::MoveForward.index()] > 0.0);
    }
}
