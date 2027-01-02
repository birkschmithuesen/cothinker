use std::collections::BTreeMap;
use std::pin::pin;
use std::time::Duration;

use tokio::time::sleep;

use super::{Meeting, next_event};
use crate::event::Event;
use crate::meeting_folder::StorageError;
use crate::plugin_messages::ToPlugin;
use crate::program::{Program, ProgramEvent};
use crate::setup::NodeName;

const STOP_LIMIT: Duration = Duration::from_secs(10);

impl Meeting {
    pub(super) async fn switch_off(&mut self) -> Result<(), StorageError> {
        let mut stopping = self.stop_programs();
        let mut limit = pin!(sleep(STOP_LIMIT));
        while !stopping.is_empty() {
            tokio::select! {
                event = next_event(&mut self.inbox) => match event {
                    Event::Program { node, event: ProgramEvent::Crashed(_) } => {
                        stopping.remove(&node);
                    }
                    Event::Program { node, event } => self.handle_program(&node, event)?,
                    Event::Client { .. } | Event::Command(_) | Event::RestartDue { .. } => {}
                },
                () = &mut limit => break,
            }
        }
        for (node, program) in stopping {
            eprintln!(
                "The {} did not stop within {} seconds and is killed",
                NodeName(&node),
                STOP_LIMIT.as_secs()
            );
            drop(program);
        }
        let nodes: Vec<String> = self
            .setup
            .speech_and_nodes()
            .map(|node| node.id.clone())
            .collect();
        for node in nodes {
            self.cut_open_items_of(&node)?;
        }
        Ok(())
    }

    fn stop_programs(&mut self) -> BTreeMap<String, Program> {
        let mut stopping = BTreeMap::new();
        for (node, run) in &mut self.nodes {
            if let Some(program) = run.program.take() {
                program.send(ToPlugin::Stop {});
                stopping.insert(node.clone(), program);
            }
        }
        stopping
    }
}
