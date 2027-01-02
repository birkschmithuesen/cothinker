use tokio::time::sleep;

use super::Meeting;
use crate::event::Event;
use crate::kernel_command::CommandReply;
use crate::meeting_folder::StorageError;
use crate::program::Crash;
use crate::restarts::Restarts;
use crate::setup::NodeName;
use crate::websocket_messages::NodeStatus;

impl Meeting {
    pub(super) fn handle_crash(&mut self, node: &str, crash: &Crash) -> Result<(), StorageError> {
        let time = self.clock.now();
        let run = self.node_mut(node);
        run.program = None;
        if let Some(delay) = run.restarts.delay_after_crash(time) {
            eprintln!("The {} {crash}", NodeName(node));
            self.set_status(node, NodeStatus::Starting);
            self.restart_after(delay, node);
        } else {
            eprintln!("The {} {crash} and is marked failed", NodeName(node));
            self.set_status(node, NodeStatus::Failed);
        }
        self.cut_open_items_of(node)
    }

    pub(super) fn restart(&mut self, node: &str) -> CommandReply {
        let Some(run) = self.nodes.get_mut(node) else {
            return CommandReply::refused(format!("The setup has no plugin node {node}"));
        };
        if run.status != NodeStatus::Failed {
            return CommandReply::refused(format!("The {} has not failed", NodeName(node)));
        }
        run.restarts = Restarts::default();
        self.set_status(node, NodeStatus::Starting);
        self.start_program(node);
        CommandReply::done(format!("The {} is started again", NodeName(node)))
    }

    fn restart_after(&self, delay: f64, node: &str) {
        let delay = self.clock.real_duration(delay);
        let events = self.events.clone();
        let node = node.to_owned();
        tokio::spawn(async move {
            sleep(delay).await;
            let _ = events.send(Event::RestartDue { node }).await;
        });
    }
}
