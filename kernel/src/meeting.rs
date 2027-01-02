mod calls;
mod commands;
mod crashing;
mod cutting;
mod delivery;
mod ending;
mod node_run;
mod outputs;
mod pausing;
mod rejections;
mod returning;
mod saving;
mod status_report;
mod switching_off;
mod telling_clients;
mod unfinished_work;
mod watching;

use std::collections::BTreeMap;

use tokio::sync::mpsc::{Receiver, Sender, channel};
use tokio::sync::oneshot;

use crate::clients::Clients;
use crate::clock::Clock;
use crate::event::Event;
use crate::failure::Failure;
use crate::kernel_command::CommandReply;
use crate::meeting_folder::{Facts, MeetingFolder, StorageError};
use crate::meeting_log::MeetingLog;
use crate::plugin_messages::ToPlugin;
use crate::program::ProgramEvent;
use crate::setup::{SPEECH, Setup};
use crate::websocket_messages::NodeStatus;

use node_run::NodeRun;

const WAITING_EVENTS: usize = 100;

pub struct Meeting {
    setup: Setup,
    folder: MeetingFolder,
    facts: Facts,
    continued: bool,
    clock: Clock,
    log: MeetingLog,
    nodes: BTreeMap<String, NodeRun>,
    clients: Clients,
    events: Sender<Event>,
    inbox: Receiver<Event>,
    switch_off_asked_by: Option<oneshot::Sender<CommandReply>>,
}

impl Meeting {
    pub fn new(setup: Setup, folder: MeetingFolder, facts: Facts) -> Result<Self, StorageError> {
        let log = MeetingLog::create(folder.log_file())?;
        Ok(Self::with_log(log, setup, folder, facts))
    }

    fn with_log(log: MeetingLog, setup: Setup, folder: MeetingFolder, facts: Facts) -> Self {
        let (events, inbox) = channel(WAITING_EVENTS);
        Self {
            log,
            clock: Clock::standing_at(0.0, facts.speed),
            nodes: setup
                .speech_and_nodes()
                .map(|node| (node.id.clone(), NodeRun::of(node)))
                .collect(),
            clients: Clients::default(),
            setup,
            folder,
            facts,
            continued: false,
            events,
            inbox,
            switch_off_asked_by: None,
        }
    }

    #[must_use]
    pub fn events(&self) -> Sender<Event> {
        self.events.clone()
    }

    pub async fn start(&mut self) -> Result<(), Failure> {
        self.start_program(SPEECH);
        while self.nodes[SPEECH].status != NodeStatus::Running {
            match next_event(&mut self.inbox).await {
                Event::Program {
                    node,
                    event: ProgramEvent::Crashed(crash),
                } if node == SPEECH => return Err(Failure::NoSpeechLayer(crash)),
                event => self.handle(event)?,
            }
        }
        self.clock.start();
        let nodes: Vec<String> = self
            .setup
            .nodes
            .iter()
            .map(|node| node.id.clone())
            .collect();
        for node in nodes {
            self.start_program(&node);
        }
        Ok(())
    }

    pub async fn run(mut self) -> Result<(), StorageError> {
        let asked_by = loop {
            if let Some(asked_by) = self.switch_off_asked_by.take() {
                break asked_by;
            }
            tokio::select! {
                event = next_event(&mut self.inbox) => self.handle(event)?,
                time = self.clock.next_second() => self.send_time(time),
            }
        };
        self.switch_off().await?;
        let _ = asked_by.send(CommandReply::done("The system is switched off"));
        Ok(())
    }

    fn handle(&mut self, event: Event) -> Result<(), StorageError> {
        match event {
            Event::Program { node, event } => self.handle_program(&node, event),
            Event::Client { id, event } => self.handle_client(id, event),
            Event::Command(given) => self.handle_command(given),
            Event::RestartDue { node } => {
                self.start_program(&node);
                Ok(())
            }
        }
    }

    fn send_time(&self, time: f64) {
        for node in self.setup.speech_and_nodes() {
            let run = &self.nodes[&node.id];
            if node.definition.needs_time && run.status == NodeStatus::Running {
                run.send(ToPlugin::Time { time });
            }
        }
    }
}

async fn next_event(inbox: &mut Receiver<Event>) -> Event {
    inbox.recv().await.expect("the meeting holds a sender")
}
