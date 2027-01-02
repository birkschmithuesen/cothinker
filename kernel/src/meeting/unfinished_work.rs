use thiserror::Error;

use super::Meeting;

#[derive(Debug, Error)]
#[error(
    "Not switched off, because work is unfinished\n\
     Unread entries: {unread}\n\
     Open items: {open}\n\
     Use --anyway to switch off all the same"
)]
pub struct UnfinishedWork {
    unread: usize,
    open: usize,
}

impl Meeting {
    pub(super) fn unfinished_work(&self) -> Option<UnfinishedWork> {
        let unread = self
            .nodes
            .keys()
            .map(|node| self.unread_entries_of(node))
            .sum();
        let open = self
            .nodes
            .keys()
            .map(|node| self.log.open_items(node).len())
            .sum();
        (unread + open > 0).then_some(UnfinishedWork { unread, open })
    }
}
