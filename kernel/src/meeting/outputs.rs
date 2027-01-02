use serde_json::Value;

use super::Meeting;
use crate::meeting_folder::StorageError;
use crate::meeting_log::NewEntry;
use crate::plugin_messages::{FromPlugin, RejectedPart, Source};
use crate::rejection::Rejection;
use crate::websocket_messages::{Entry, FromKernel};

impl Meeting {
    pub(super) fn handle_message(
        &mut self,
        node: &str,
        message: FromPlugin,
    ) -> Result<(), StorageError> {
        match message {
            FromPlugin::Output {
                number,
                output,
                item,
                status,
                content,
            } => {
                let checked = self
                    .take_number(node, number)
                    .and_then(|()| self.check_output(node, &output, &content));
                if let Err(rejection) = checked {
                    return self.reject(node, RejectedPart::Output, Some(number), &rejection);
                }
                let added = self.log.add(NewEntry {
                    time: self.clock.now(),
                    from: Source {
                        node: node.to_owned(),
                        output,
                    },
                    number,
                    item,
                    status,
                    content,
                })?;
                if let Some(entry) = added {
                    self.send_on(entry);
                }
            }
            FromPlugin::State { state } => {
                if let Err(mismatch) = self.check_state(node, &state) {
                    let rejection = Rejection::StateDoesNotFit(mismatch);
                    return self.reject(node, RejectedPart::State, None, &rejection);
                }
                self.change_state(node, state)?;
            }
            FromPlugin::Done {
                input,
                entry,
                state,
            } => self.handle_done(node, input, entry, state)?,
            FromPlugin::Ready { .. } => {}
        }
        Ok(())
    }

    pub(super) fn send_on(&mut self, entry: Entry) {
        let from = entry.from.clone();
        self.clients.send_to_watchers(
            &from.node,
            &FromKernel::Output {
                node: from.node.clone(),
                entry,
            },
        );
        self.deliver_from(&from);
    }

    pub(super) fn change_state(&mut self, node: &str, state: Value) -> Result<(), StorageError> {
        self.node_mut(node).state = Some(state.clone());
        self.save_progress(node)?;
        self.clients.send_to_watchers(
            node,
            &FromKernel::State {
                node: node.to_owned(),
                state,
            },
        );
        Ok(())
    }
}
