use std::borrow::Cow;

use super::Meeting;
use super::node_run::NodeRun;
use crate::meeting_folder::{Progress, StorageError};

impl Meeting {
    pub(super) fn save_facts(&mut self) -> Result<(), StorageError> {
        self.facts.time = self.clock.now();
        self.folder.save_facts(&self.facts)
    }

    pub(super) fn save_progress(&self, node: &str) -> Result<(), StorageError> {
        let NodeRun {
            bookmarks, state, ..
        } = &self.nodes[node];
        self.folder.save_node(
            node,
            &Progress {
                time: self.clock.now(),
                bookmarks: Cow::Borrowed(bookmarks),
                state: Cow::Borrowed(state),
            },
        )
    }
}
