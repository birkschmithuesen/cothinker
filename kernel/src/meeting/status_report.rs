use super::Meeting;
use crate::kernel_command::{NodeReport, StatusReport};
use crate::setup_file::WireEnd;

impl Meeting {
    pub(super) fn status_report(&self) -> StatusReport {
        StatusReport {
            meeting: self.meeting_report(),
            nodes: self
                .setup
                .speech_and_nodes()
                .map(|node| NodeReport {
                    node: node.id.clone(),
                    status: self.nodes[&node.id].status,
                    unread: self.unread_entries_of(&node.id),
                })
                .collect(),
        }
    }

    pub(super) fn unread_entries_of(&self, node: &str) -> usize {
        self.nodes[node]
            .bookmarks
            .iter()
            .map(|(input, bookmark)| {
                let end = WireEnd {
                    node: node.to_owned(),
                    input: input.clone(),
                };
                self.log
                    .after(bookmark.position())
                    .filter(|entry| self.setup.feeds(&entry.from, &end))
                    .count()
            })
            .sum()
    }
}
