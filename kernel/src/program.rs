use std::future;
use std::io;
use std::path::Path;
use std::process::{ExitStatus, Stdio};
use std::time::Duration;

use thiserror::Error;
use tokio::io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader};
use tokio::process::{Child, ChildStdin, ChildStdout, Command};
use tokio::sync::mpsc::{Sender, UnboundedReceiver, UnboundedSender, unbounded_channel};
use tokio::task::JoinSet;
use tokio::time::timeout;

use crate::event::Event;
use crate::plugin_definition::PluginCommand;
use crate::plugin_messages::{FromPlugin, ToPlugin};
use crate::setup::Node;

const READY_LIMIT: Duration = Duration::from_secs(30);
const EXIT_LIMIT: Duration = Duration::from_secs(1);
const SILENCE_AFTER_EXIT: Duration = Duration::from_millis(100);
const MESSAGE_LIMIT: usize = 1_000_000;

pub struct Program {
    messages: UnboundedSender<ToPlugin>,
    _killed_on_drop: JoinSet<()>,
}

pub enum ProgramEvent {
    Ready,
    Message(FromPlugin),
    Crashed(Crash),
}

#[derive(Debug, Error)]
pub enum Crash {
    #[error("could not be started: {0}")]
    NotStarted(io::Error),
    #[error("was not ready within {} seconds", READY_LIMIT.as_secs())]
    NotReady,
    #[error("sent another message before it was ready")]
    NotReadyFirst,
    #[error("sent a broken message: {0}")]
    BrokenMessage(serde_json::Error),
    #[error("sent a message of more than {MESSAGE_LIMIT} bytes")]
    MessageTooBig,
    #[error("ended with {0}")]
    Ended(ExitStatus),
    #[error("closed its output")]
    ClosedOutput,
}

impl Program {
    #[must_use]
    pub fn start(
        node: &Node,
        environment: &[(&str, &Path)],
        start: ToPlugin,
        events: Sender<Event>,
    ) -> Self {
        let mut command = command(node);
        command.envs(environment.iter().copied());
        let reports = Reports {
            node: node.id.clone(),
            events,
        };
        let (messages, outgoing) = unbounded_channel();
        let mut task = JoinSet::new();
        task.spawn(async move {
            let crash = run(command, outgoing, &reports).await;
            reports.send(ProgramEvent::Crashed(crash)).await;
        });
        let program = Self {
            messages,
            _killed_on_drop: task,
        };
        program.send(start);
        program
    }

    pub fn send(&self, message: ToPlugin) {
        let _ = self.messages.send(message);
    }
}

struct Reports {
    node: String,
    events: Sender<Event>,
}

impl Reports {
    async fn send(&self, event: ProgramEvent) {
        let node = self.node.clone();
        let _ = self.events.send(Event::Program { node, event }).await;
    }
}

fn command(node: &Node) -> Command {
    let PluginCommand { program, arguments } = &node.definition.command;
    let mut command = if program.contains('/') {
        Command::new(node.folder.join(program))
    } else {
        Command::new(program)
    };
    command
        .args(arguments)
        .current_dir(&node.folder)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .process_group(0)
        .kill_on_drop(true);
    command
}

async fn run(
    mut command: Command,
    outgoing: UnboundedReceiver<ToPlugin>,
    reports: &Reports,
) -> Crash {
    let mut process = match command.spawn() {
        Ok(process) => process,
        Err(error) => return Crash::NotStarted(error),
    };
    let input = process.stdin.take().expect("stdin is piped");
    let output = process.stdout.take().expect("stdout is piped");
    let mut messages = Messages {
        process,
        output: BufReader::new(output),
        line: Vec::new(),
    };
    let crash = tokio::select! {
        result = messages.report_to(reports) => result.err(),
        never = write_messages(input, outgoing) => never,
    };
    match crash {
        Some(crash) => crash,
        None => end_of(messages.process).await,
    }
}

async fn end_of(mut process: Child) -> Crash {
    match timeout(EXIT_LIMIT, process.wait()).await {
        Ok(Ok(status)) => Crash::Ended(status),
        _ => Crash::ClosedOutput,
    }
}

async fn write_messages<Never>(
    mut input: ChildStdin,
    mut outgoing: UnboundedReceiver<ToPlugin>,
) -> Never {
    while let Some(message) = outgoing.recv().await {
        let mut line = serde_json::to_vec(&message).expect("every message can be written as JSON");
        line.push(b'\n');
        if input.write_all(&line).await.is_err() {
            break;
        }
    }
    drop(input);
    future::pending().await
}

struct Messages {
    process: Child,
    output: BufReader<ChildStdout>,
    line: Vec<u8>,
}

impl Messages {
    async fn report_to(&mut self, reports: &Reports) -> Result<(), Crash> {
        let first = timeout(READY_LIMIT, self.next())
            .await
            .map_err(|_| Crash::NotReady)?;
        match first? {
            Some(FromPlugin::Ready { .. }) => reports.send(ProgramEvent::Ready).await,
            Some(_) => return Err(Crash::NotReadyFirst),
            None => return Ok(()),
        }
        while let Some(message) = self.next().await? {
            reports.send(ProgramEvent::Message(message)).await;
        }
        Ok(())
    }

    async fn next(&mut self) -> Result<Option<FromPlugin>, Crash> {
        let Self {
            process,
            output,
            line,
        } = self;
        tokio::select! {
            biased;
            message = read_message(output, line) => message,
            _ = process.wait() => timeout(SILENCE_AFTER_EXIT, read_message(output, line))
                .await
                .unwrap_or(Ok(None)),
        }
    }
}

async fn read_message(
    output: &mut BufReader<ChildStdout>,
    line: &mut Vec<u8>,
) -> Result<Option<FromPlugin>, Crash> {
    let mut limited = output.take((MESSAGE_LIMIT + 1 - line.len()) as u64);
    if limited.read_until(b'\n', line).await.is_err() {
        return Ok(None);
    }
    if line.len() > MESSAGE_LIMIT {
        return Err(Crash::MessageTooBig);
    }
    if !line.ends_with(b"\n") {
        return Ok(None);
    }
    let message = serde_json::from_slice(line);
    line.clear();
    message.map(Some).map_err(Crash::BrokenMessage)
}
