use serde::{Deserialize, Serialize};

pub const NUM_ACTIONS: usize = 10;

/// Discrete action space for Aivel's body.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Action {
    Idle,
    MoveForward,
    MoveBackward,
    StrafeLeft,
    StrafeRight,
    JumpForward,
    TurnLeft,
    TurnRight,
    Attack,
    UseItem,
}

impl Action {
    pub const ALL: [Action; NUM_ACTIONS] = [
        Action::Idle,
        Action::MoveForward,
        Action::MoveBackward,
        Action::StrafeLeft,
        Action::StrafeRight,
        Action::JumpForward,
        Action::TurnLeft,
        Action::TurnRight,
        Action::Attack,
        Action::UseItem,
    ];

    pub fn index(self) -> usize {
        match self {
            Action::Idle => 0,
            Action::MoveForward => 1,
            Action::MoveBackward => 2,
            Action::StrafeLeft => 3,
            Action::StrafeRight => 4,
            Action::JumpForward => 5,
            Action::TurnLeft => 6,
            Action::TurnRight => 7,
            Action::Attack => 8,
            Action::UseItem => 9,
        }
    }

    pub fn from_index(index: usize) -> Self {
        Self::ALL.get(index).copied().unwrap_or(Action::Idle)
    }
}
