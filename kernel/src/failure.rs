use std::io;

use thiserror::Error;

use crate::meeting_folder::StorageError;
use crate::no_return::NoReturn;
use crate::program::Crash;
use crate::refusal::Refusal;

#[derive(Debug, Error)]
pub enum Failure {
    #[error("The setup is refused: {0}")]
    SetupRefused(#[from] Refusal),
    #[error("Can't return to the meeting: {0}")]
    NoReturn(#[from] NoReturn),
    #[error("The meeting did not start: port {port} can't be used: {error}")]
    PortNotUsable { port: u16, error: io::Error },
    #[error("The meeting did not start: the speech layer {0}")]
    NoSpeechLayer(Crash),
    #[error("No meeting runs at http://127.0.0.1:{port}")]
    NoMeeting { port: u16 },
    #[error("What runs at http://127.0.0.1:{port} did not answer like a meeting: {reason}")]
    NoReply { port: u16, reason: String },
    #[error("{0}")]
    CommandRefused(String),
    #[error("The meeting can't go on: {0}")]
    NotStored(#[from] StorageError),
    #[error("The meeting can't go on: nobody can connect: {0}")]
    NotReachable(#[from] io::Error),
}
