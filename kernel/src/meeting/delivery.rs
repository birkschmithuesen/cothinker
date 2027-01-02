use serde_json::Value;

use super::Meeting;
use super::node_run::NodeRun;
use crate::meeting_folder::StorageError;
use crate::plugin_messages::{RejectedPart, Source, ToPlugin};
use crate::rejection::Rejection;
use crate::setup::NodeName;
use crate::setup_file::WireEnd;
use crate::websocket_messages::{Entry, NodeStatus};

impl Meeting {
    pub(super) fn deliver_from(&mut self, source: &Source) {
        let fed: Vec<WireEnd> = self.setup.inputs_fed_by(source).cloned().collect();
        for end in fed {
            self.deliver(&end);
        }
    }

    pub(super) fn deliver_to_every_input_of(&mut self, node: &str) {
        let inputs: Vec<String> = self.nodes[node].bookmarks.keys().cloned().collect();
        for input in inputs {
            let node = node.to_owned();
            self.deliver(&WireEnd { node, input });
        }
    }

    pub(super) fn handle_done(
        &mut self,
        node: &str,
        input: String,
        entry: u64,
        state: Option<Value>,
    ) -> Result<(), StorageError> {
        if let Some(state) = &state
            && let Err(mismatch) = self.check_state(node, state)
        {
            let rejection = Rejection::DoneWithMismatchingState {
                mismatch,
                input,
                entry,
            };
            return self.reject(node, RejectedPart::State, None, &rejection);
        }
        let bookmark = self.node_mut(node).bookmarks.get_mut(&input);
        if !bookmark.is_some_and(|bookmark| bookmark.move_to(entry)) {
            eprintln!(
                "The {} is done with entry {entry} of input {input}, but it holds no such entry",
                NodeName(node)
            );
            return Ok(());
        }
        match state {
            Some(state) => self.change_state(node, state)?,
            None => self.save_progress(node)?,
        }
        let node = node.to_owned();
        self.deliver(&WireEnd { node, input });
        Ok(())
    }

    fn deliver(&mut self, end: &WireEnd) {
        let run = self
            .nodes
            .get_mut(&end.node)
            .expect("the setup has this node");
        if run.status != NodeStatus::Running {
            return;
        }
        let bookmark = &run.bookmarks[&end.input];
        let input = self.setup.input(end).expect("the setup has this input");
        let due: Vec<Entry> = self
            .log
            .after(bookmark.last_sent())
            .filter(|entry| self.setup.feeds(&entry.from, end))
            .take(bookmark.room())
            .cloned()
            .collect();
        for mut entry in due {
            input.r#type.remove_unasked_fields(&mut entry.content);
            run.hand_over(&end.input, entry);
        }
    }
}

impl NodeRun {
    fn hand_over(&mut self, input: &str, entry: Entry) {
        self.bookmarks
            .get_mut(input)
            .expect("the plugin node has this input")
            .sent(entry.entry);
        self.send(ToPlugin::Input {
            entry: entry.entry,
            input: input.to_owned(),
            id: entry.id,
            time: entry.time,
            from: entry.from,
            item: entry.item,
            status: entry.status,
            content: entry.content,
        });
    }
}
