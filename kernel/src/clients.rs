use std::collections::{BTreeMap, BTreeSet};

use tokio::sync::mpsc::UnboundedSender;

use crate::websocket_messages::{FromKernel, ToKernel};

pub type ClientId = u64;

pub enum ClientEvent {
    Connected(UnboundedSender<ToClient>),
    Message(ToKernel),
    Gone,
}

pub enum ToClient {
    Message(FromKernel),
    Refusal(String),
}

#[derive(Default)]
pub struct Clients(BTreeMap<ClientId, Client>);

struct Client {
    outbox: UnboundedSender<ToClient>,
    watched: BTreeSet<String>,
}

impl Clients {
    pub fn add(&mut self, id: ClientId, outbox: UnboundedSender<ToClient>) {
        let watched = BTreeSet::new();
        self.0.insert(id, Client { outbox, watched });
    }

    pub fn remove(&mut self, id: ClientId) {
        self.0.remove(&id);
    }

    pub fn refuse(&mut self, id: ClientId, reason: String) {
        if let Some(client) = self.0.remove(&id) {
            let _ = client.outbox.send(ToClient::Refusal(reason));
        }
    }

    pub fn watch(&mut self, id: ClientId, node: &str) {
        if let Some(client) = self.0.get_mut(&id) {
            client.watched.insert(node.to_owned());
        }
    }

    pub fn send(&self, id: ClientId, message: FromKernel) {
        if let Some(client) = self.0.get(&id) {
            client.send(message);
        }
    }

    pub fn send_to_watchers(&self, node: &str, message: &FromKernel) {
        for client in self
            .0
            .values()
            .filter(|client| client.watched.contains(node))
        {
            client.send(message.clone());
        }
    }

    pub fn send_to_all(&self, message: &FromKernel) {
        for client in self.0.values() {
            client.send(message.clone());
        }
    }
}

impl Client {
    fn send(&self, message: FromKernel) {
        let _ = self.outbox.send(ToClient::Message(message));
    }
}
