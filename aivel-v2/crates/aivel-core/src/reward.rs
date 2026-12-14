use serde::{Deserialize, Serialize};

use crate::state::Observation;

/// Tunable reward weights for tick-by-tick reinforcement learning.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct RewardConfig {
    pub survival_tick: f32,
    pub damage_penalty_per_hp: f32,
    pub heal_bonus_per_hp: f32,
    pub food_bonus_per_point: f32,
    pub movement_bonus: f32,
    pub death_penalty: f32,
}

impl Default for RewardConfig {
    fn default() -> Self {
        Self {
            survival_tick: 0.01,
            damage_penalty_per_hp: 1.0,
            heal_bonus_per_hp: 0.2,
            food_bonus_per_point: 0.1,
            movement_bonus: 0.02,
            death_penalty: 10.0,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RewardBreakdown {
    pub survival: f32,
    pub damage_penalty: f32,
    pub heal_bonus: f32,
    pub food_bonus: f32,
    pub movement_bonus: f32,
    pub death_penalty: f32,
    pub total: f32,
}

/// Computes the scalar reward and component breakdown for a transition `(prev -> curr)`.
pub fn compute_reward(
    prev: &Observation,
    curr: &Observation,
    cfg: &RewardConfig,
) -> RewardBreakdown {
    let survival = if curr.health > 0.0 {
        cfg.survival_tick
    } else {
        0.0
    };

    let hp_delta = curr.health - prev.health;
    let damage_penalty = if hp_delta < 0.0 {
        hp_delta * cfg.damage_penalty_per_hp
    } else {
        0.0
    };
    let heal_bonus = if hp_delta > 0.0 {
        hp_delta * cfg.heal_bonus_per_hp
    } else {
        0.0
    };

    let food_delta = curr.food - prev.food;
    let food_bonus = if food_delta > 0.0 {
        food_delta * cfg.food_bonus_per_point
    } else {
        0.0
    };

    let horiz_dist = ((curr.dx * curr.dx) + (curr.dz * curr.dz)).sqrt();
    let movement_bonus = if horiz_dist > 0.05 {
        cfg.movement_bonus
    } else {
        0.0
    };

    let death_penalty = if prev.health > 0.0 && curr.health <= 0.0 {
        -cfg.death_penalty
    } else {
        0.0
    };

    let total =
        survival + damage_penalty + heal_bonus + food_bonus + movement_bonus + death_penalty;

    RewardBreakdown {
        survival,
        damage_penalty,
        heal_bonus,
        food_bonus,
        movement_bonus,
        death_penalty,
        total,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reward_handles_survival_damage_and_death() {
        let cfg = RewardConfig::default();
        let prev = Observation {
            health: 20.0,
            ..Default::default()
        };

        let alive = Observation {
            health: 20.0,
            dx: 0.2,
            ..Default::default()
        };
        let r_alive = compute_reward(&prev, &alive, &cfg);
        assert!((r_alive.total - (cfg.survival_tick + cfg.movement_bonus)).abs() < 1e-6);

        let damaged = Observation {
            health: 15.0,
            ..Default::default()
        };
        let r_dmg = compute_reward(&prev, &damaged, &cfg);
        assert!(r_dmg.damage_penalty < 0.0);
        assert!((r_dmg.total - (cfg.survival_tick - 5.0)).abs() < 1e-6);

        let dead = Observation {
            health: 0.0,
            ..Default::default()
        };
        let r_dead = compute_reward(&prev, &dead, &cfg);
        assert_eq!(r_dead.survival, 0.0);
        assert!((r_dead.death_penalty + cfg.death_penalty).abs() < 1e-6);
        assert!((r_dead.total - (-20.0 - cfg.death_penalty)).abs() < 1e-6);
    }
}
