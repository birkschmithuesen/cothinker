use std::collections::BTreeMap;

use serde_json::Value;

use super::Meeting;
use crate::bookmark::Bookmark;
use crate::meeting_folder::StorageError;
use crate::plugin_messages::{PROTOCOL, ToPlugin};
use crate::program::{Program, ProgramEvent};
use crate::restarts::Restarts;
use crate::setup::{Node, SPEECH};
use crate::websocket_messages::NodeStatus;

pub struct NodeRun {
    pub status: NodeStatus,
    pub state: Option<Value>,
    pub bookmarks: BTreeMap<String, Bookmark>,
    pub last_output: u64,
    pub program: Option<Program>,
    pub restarts: Restarts,
}

impl NodeRun {
    pub fn of(node: &Node) -> Self {
        Self {
            status: NodeStatus::Starting,
            state: None,
            bookmarks: node
                .definition
                .inputs
                .iter()
                .map(|input| (input.name.clone(), Bookmark::default()))
                .collect(),
            last_output: 0,
            program: None,
            restarts: Restarts::default(),
        }
    }

    pub fn send(&self, message: ToPlugin) {
        if let Some(program) = &self.program {
            program.send(message);
        }
    }
}

impl Meeting {
    pub(super) fn start_program(&mut self, node: &str) {
        let run = self.nodes.get_mut(node).expect("the setup has this node");
        for bookmark in run.bookmarks.values_mut() {
            bookmark.forget_what_was_sent();
        }
        let node = self.setup.node(node).expect("the setup has this node");
        let start = ToPlugin::Start {
            protocol: PROTOCOL,
            node: node.id.clone(),
            configuration: node.configuration.clone(),
            next_output: run.last_output + 1,
            state: run.state.clone(),
            continued: self.continued,
            time: self.clock.now(),
        };
        let environment: &[_] = if node.id == SPEECH {
            &[("COTHINKER_SETUP_DIR", self.setup.folder.as_path())]
        } else {
            &[]
        };
        let program = Program::start(node, environment, start, self.events.clone());
        run.program = Some(program);
    }

    pub(super) fn handle_program(
        &mut self,
        node: &str,
        event: ProgramEvent,
    ) -> Result<(), StorageError> {
        match event {
            ProgramEvent::Ready => {
                let time = self.clock.now();
                self.node_mut(node).restarts.ready(time);
                self.set_status(node, NodeStatus::Running);
                self.deliver_to_every_input_of(node);
                if node == SPEECH {
                    self.tell_speech_every_pause();
                }
                self.tell_if_ended(node);
            }
            ProgramEvent::Message(message) => return self.handle_message(node, message),
            ProgramEvent::Crashed(crash) => return self.handle_crash(node, &crash),
        }
        Ok(())
    }

    pub(super) fn node_mut(&mut self, node: &str) -> &mut NodeRun {
        self.nodes.get_mut(node).expect("the setup has this node")
    }
}
