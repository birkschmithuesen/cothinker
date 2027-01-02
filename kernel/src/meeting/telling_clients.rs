use super::Meeting;
use crate::setup::SPEECH;
use crate::websocket_messages::{FromKernel, MeetingReport, MeetingStatus, NodeStatus};

impl Meeting {
    pub(super) fn meeting_report(&self) -> MeetingReport {
        MeetingReport {
            id: self.folder.meeting_id.clone(),
            started_at: self.facts.started_at.clone(),
            status: self.facts.status(),
            listening: self.listens(),
        }
    }

    pub(super) fn tell_all_about_the_meeting(&self) {
        let message = FromKernel::Meeting(self.meeting_report());
        self.clients.send_to_all(&message);
    }

    fn listens(&self) -> bool {
        self.facts.status() == MeetingStatus::Running
            && self.nodes[SPEECH].status == NodeStatus::Running
    }

    pub(super) fn set_status(&mut self, node: &str, status: NodeStatus) {
        self.node_mut(node).status = status;
        let message = FromKernel::Status {
            node: node.to_owned(),
            status,
        };
        self.clients.send_to_watchers(node, &message);
        if node == SPEECH {
            self.tell_all_about_the_meeting();
        }
    }
}
