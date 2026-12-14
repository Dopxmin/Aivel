use std::fs::{self, File, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};

use anyhow::Result;
use serde::{Deserialize, Serialize};

use crate::action::Action;
use crate::state::Observation;

/// Single step transition persisted to JSONL telemetry.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TransitionRecord {
    pub step: u64,
    pub prev: Observation,
    pub action: Action,
    pub reward: f32,
    pub next: Observation,
    pub done: bool,
}

pub const DEFAULT_FLUSH_EVERY: usize = 20;

/// Appends transition records as JSON Lines into `<dir>/<episode_id>.jsonl`.
pub struct EpisodeLogger {
    path: PathBuf,
    writer: BufWriter<File>,
    flush_every: usize,
    pending_writes: usize,
}

impl EpisodeLogger {
    pub fn new(dir: impl AsRef<Path>, episode_id: &str) -> Result<Self> {
        Self::with_flush_every(dir, episode_id, DEFAULT_FLUSH_EVERY)
    }

    pub fn with_flush_every(
        dir: impl AsRef<Path>,
        episode_id: &str,
        flush_every: usize,
    ) -> Result<Self> {
        let dir_ref = dir.as_ref();
        fs::create_dir_all(dir_ref)?;
        let path = dir_ref.join(format!("{episode_id}.jsonl"));
        let file = OpenOptions::new().create(true).append(true).open(&path)?;
        Ok(Self {
            path,
            writer: BufWriter::new(file),
            flush_every: flush_every.max(1),
            pending_writes: 0,
        })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    pub fn log(&mut self, record: &TransitionRecord) -> Result<()> {
        serde_json::to_writer(&mut self.writer, record)?;
        self.writer.write_all(b"\n")?;
        self.pending_writes += 1;
        if self.pending_writes >= self.flush_every {
            self.flush()?;
        }
        Ok(())
    }

    pub fn flush(&mut self) -> Result<()> {
        self.writer.flush()?;
        self.pending_writes = 0;
        Ok(())
    }
}

impl Drop for EpisodeLogger {
    fn drop(&mut self) {
        let _ = self.writer.flush();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn episode_logger_writes_valid_jsonl() {
        let tmp_dir = std::env::temp_dir().join(format!(
            "aivel_core_test_{}",
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));

        let mut logger = EpisodeLogger::with_flush_every(&tmp_dir, "ep_test", 2).unwrap();
        let rec1 = TransitionRecord {
            step: 1,
            prev: Observation::default(),
            action: Action::MoveForward,
            reward: 0.03,
            next: Observation::default(),
            done: false,
        };
        let rec2 = TransitionRecord {
            step: 2,
            prev: Observation::default(),
            action: Action::Idle,
            reward: 0.01,
            next: Observation::default(),
            done: false,
        };
        logger.log(&rec1).unwrap();
        logger.log(&rec2).unwrap();
        logger.flush().unwrap();

        let content = fs::read_to_string(logger.path()).unwrap();
        let lines: Vec<&str> = content.lines().collect();
        assert_eq!(lines.len(), 2);
        let decoded1: TransitionRecord = serde_json::from_str(lines[0]).unwrap();
        let decoded2: TransitionRecord = serde_json::from_str(lines[1]).unwrap();
        assert_eq!(decoded1, rec1);
        assert_eq!(decoded2, rec2);

        let _ = fs::remove_dir_all(&tmp_dir);
    }
}
