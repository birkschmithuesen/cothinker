use super::Meeting;
use crate::kernel_command::CommandReply;
use crate::meeting_folder::StorageError;
use crate::plugin_messages::ToPlugin;
use crate::websocket_messages::NodeStatus;

pub(super) const ALREADY_ENDED: &str = "The meeting has already ended";

impl Meeting {
    pub(super) fn end(&mut self) -> Result<CommandReply, StorageError> {
        if self.facts.ended {
            return Ok(CommandReply::refused(ALREADY_ENDED));
        }
        self.facts.ended = true;
        self.save_facts()?;
        let nodes: Vec<String> = self.nodes.keys().cloned().collect();
        for node in nodes {
            self.tell_if_ended(&node);
        }
        self.tell_all_about_the_meeting();
        Ok(CommandReply::done("The meeting has ended"))
    }

    pub(super) fn tell_if_ended(&self, node: &str) {
        let run = &self.nodes[node];
        if self.facts.ended && run.status == NodeStatus::Running {
            run.send(ToPlugin::Ended {});
        }
    }
}
