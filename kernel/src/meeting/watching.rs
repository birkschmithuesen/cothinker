use super::Meeting;
use crate::clients::{ClientEvent, ClientId};
use crate::meeting_folder::StorageError;
use crate::websocket_messages::{FromKernel, ToKernel};

impl Meeting {
    pub(super) fn handle_client(
        &mut self,
        id: ClientId,
        event: ClientEvent,
    ) -> Result<(), StorageError> {
        match event {
            ClientEvent::Connected(outbox) => {
                self.clients.add(id, outbox);
                self.clients
                    .send(id, FromKernel::Meeting(self.meeting_report()));
            }
            ClientEvent::Message(ToKernel::Watch { node }) => self.watch(id, node),
            ClientEvent::Message(ToKernel::Page { node, before }) => self.page(id, node, before),
            ClientEvent::Message(ToKernel::Call(call)) => self.handle_call(id, call)?,
            ClientEvent::Gone => self.clients.remove(id),
        }
        Ok(())
    }

    fn watch(&mut self, id: ClientId, node: String) {
        let Some(run) = self.nodes.get(&node) else {
            self.refuse_unknown_node(id, &node);
            return;
        };
        let newest = self.log.newest(&node);
        self.clients.watch(id, &node);
        self.clients.send(
            id,
            FromKernel::Snapshot {
                node,
                status: run.status,
                state: run.state.clone(),
                entries: newest.entries,
                more: newest.more,
            },
        );
    }

    fn page(&mut self, id: ClientId, node: String, before: u64) {
        if !self.nodes.contains_key(&node) {
            self.refuse_unknown_node(id, &node);
            return;
        }
        let older = self.log.newest_before(before, &node);
        self.clients.send(
            id,
            FromKernel::Outputs {
                node,
                entries: older.entries,
                more: older.more,
            },
        );
    }

    fn refuse_unknown_node(&mut self, id: ClientId, node: &str) {
        self.clients
            .refuse(id, format!("the setup has no plugin node {node}"));
    }
}
