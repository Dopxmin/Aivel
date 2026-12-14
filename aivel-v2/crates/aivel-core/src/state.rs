use serde::{Deserialize, Serialize};

pub const FEATURE_DIM: usize = 12;

/// Compact numeric state vector observed by Aivel each tick.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Observation {
    pub health: f32,
    pub food: f32,
    pub x: f64,
    pub y: f64,
    pub z: f64,
    pub dx: f32,
    pub dy: f32,
    pub dz: f32,
    pub yaw: f32,
    pub pitch: f32,
    pub on_ground: bool,
    pub nearest_entity_dist: f32,
    pub nearest_entity_angle: f32,
    pub nearest_entity_hostile: bool,
    pub in_combat: bool,
}

impl Default for Observation {
    fn default() -> Self {
        Self {
            health: 20.0,
            food: 20.0,
            x: 0.0,
            y: 64.0,
            z: 0.0,
            dx: 0.0,
            dy: 0.0,
            dz: 0.0,
            yaw: 0.0,
            pitch: 0.0,
            on_ground: true,
            nearest_entity_dist: 32.0,
            nearest_entity_angle: 0.0,
            nearest_entity_hostile: false,
            in_combat: false,
        }
    }
}

impl Observation {
    /// Converts the observation into a normalized `f32` feature vector in roughly `[-1.0, 1.0]`.
    pub fn to_feature_vec(&self) -> [f32; FEATURE_DIM] {
        [
            (self.health / 20.0).clamp(0.0, 1.0),
            (self.food / 20.0).clamp(0.0, 1.0),
            (self.dx / 2.0).clamp(-1.0, 1.0),
            (self.dy / 2.0).clamp(-1.0, 1.0),
            (self.dz / 2.0).clamp(-1.0, 1.0),
            (self.yaw / 180.0).clamp(-1.0, 1.0),
            (self.pitch / 90.0).clamp(-1.0, 1.0),
            if self.on_ground { 1.0 } else { 0.0 },
            (self.nearest_entity_dist / 32.0).clamp(0.0, 1.0),
            (self.nearest_entity_angle / 180.0).clamp(-1.0, 1.0),
            if self.nearest_entity_hostile { 1.0 } else { 0.0 },
            if self.in_combat { 1.0 } else { 0.0 },
        ]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn feature_vec_normalizes_bounds() {
        let obs = Observation {
            health: 10.0,
            food: 15.0,
            dx: 4.0,
            dy: -4.0,
            dz: 1.0,
            yaw: 90.0,
            pitch: -45.0,
            on_ground: false,
            nearest_entity_dist: 16.0,
            nearest_entity_angle: -90.0,
            nearest_entity_hostile: true,
            in_combat: true,
            ..Default::default()
        };

        let vec = obs.to_feature_vec();
        assert_eq!(vec.len(), FEATURE_DIM);
        assert!((vec[0] - 0.5).abs() < 1e-6);
        assert!((vec[1] - 0.75).abs() < 1e-6);
        assert!((vec[2] - 1.0).abs() < 1e-6);
        assert!((vec[3] + 1.0).abs() < 1e-6);
        assert!((vec[4] - 0.5).abs() < 1e-6);
        assert!((vec[5] - 0.5).abs() < 1e-6);
        assert!((vec[6] + 0.5).abs() < 1e-6);
        assert_eq!(vec[7], 0.0);
        assert!((vec[8] - 0.5).abs() < 1e-6);
        assert!((vec[9] + 0.5).abs() < 1e-6);
        assert_eq!(vec[10], 1.0);
        assert_eq!(vec[11], 1.0);
    }
}
