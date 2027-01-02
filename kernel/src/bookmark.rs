use std::collections::VecDeque;

use serde::{Deserialize, Serialize};

const UNFINISHED_LIMIT: usize = 100;

#[derive(Clone, Default, Deserialize, Serialize)]
#[serde(transparent)]
pub struct Bookmark {
    position: u64,
    #[serde(skip)]
    unfinished: VecDeque<u64>,
}

impl Bookmark {
    #[must_use]
    pub fn position(&self) -> u64 {
        self.position
    }

    #[must_use]
    pub fn last_sent(&self) -> u64 {
        self.unfinished.back().copied().unwrap_or(self.position)
    }

    #[must_use]
    pub fn room(&self) -> usize {
        UNFINISHED_LIMIT - self.unfinished.len()
    }

    pub fn forget_what_was_sent(&mut self) {
        self.unfinished.clear();
    }

    pub fn sent(&mut self, entry: u64) {
        self.unfinished.push_back(entry);
    }

    #[must_use]
    pub fn move_to(&mut self, entry: u64) -> bool {
        let Ok(finished) = self.unfinished.binary_search(&entry) else {
            return false;
        };
        self.unfinished.drain(..=finished);
        self.position = entry;
        true
    }
}
