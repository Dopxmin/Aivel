use std::collections::VecDeque;

use crate::telemetry::TransitionRecord;

pub const DEFAULT_REPLAY_CAPACITY: usize = 4096;

/// Fixed-capacity in-memory ring buffer storing recent transition records.
#[derive(Debug, Clone)]
pub struct ReplayBuffer {
    capacity: usize,
    entries: VecDeque<TransitionRecord>,
}

impl Default for ReplayBuffer {
    fn default() -> Self {
        Self::new(DEFAULT_REPLAY_CAPACITY)
    }
}

impl ReplayBuffer {
    pub fn new(capacity: usize) -> Self {
        let cap = capacity.max(1);
        Self {
            capacity: cap,
            entries: VecDeque::with_capacity(cap),
        }
    }

    pub fn push(&mut self, record: TransitionRecord) {
        if self.entries.len() == self.capacity {
            self.entries.pop_front();
        }
        self.entries.push_back(record);
    }

    pub fn len(&self) -> usize {
        self.entries.len()
    }

    pub fn is_empty(&self) -> bool {
        self.entries.is_empty()
    }

    pub fn capacity(&self) -> usize {
        self.capacity
    }

    pub fn get(&self, index: usize) -> Option<&TransitionRecord> {
        self.entries.get(index)
    }

    pub fn recent(&self, count: usize) -> Vec<&TransitionRecord> {
        let start = self.entries.len().saturating_sub(count);
        self.entries.iter().skip(start).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Action, Observation};

    fn dummy_record(step: u64) -> TransitionRecord {
        TransitionRecord {
            step,
            prev: Observation::default(),
            action: Action::MoveForward,
            reward: step as f32,
            next: Observation::default(),
            done: false,
        }
    }

    #[test]
    fn replay_buffer_evicts_oldest_on_overflow() {
        let mut buf = ReplayBuffer::new(3);
        assert!(buf.is_empty());
        assert_eq!(buf.capacity(), 3);

        for s in 1..=5 {
            buf.push(dummy_record(s));
        }

        assert_eq!(buf.len(), 3);
        assert_eq!(buf.get(0).unwrap().step, 3);
        assert_eq!(buf.get(1).unwrap().step, 4);
        assert_eq!(buf.get(2).unwrap().step, 5);
        assert!(buf.get(3).is_none());

        let recent: Vec<u64> = buf.recent(2).into_iter().map(|r| r.step).collect();
        assert_eq!(recent, vec![4, 5]);
    }
}
