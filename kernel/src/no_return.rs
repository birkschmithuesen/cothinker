use std::io;
use std::path::PathBuf;

use thiserror::Error;

#[derive(Debug, Error)]
pub enum NoReturn {
    #[error("{} holds no meeting with the ID {meeting_id}", data.display())]
    UnknownMeeting { data: PathBuf, meeting_id: String },
    #[error("a person has ended it")]
    Ended,
    #[error("it is still running")]
    StillRunning,
    #[error("{} can't be read: {error}", path.display())]
    Unreadable { path: PathBuf, error: io::Error },
    #[error("{} is broken: {error}", path.display())]
    Broken {
        path: PathBuf,
        error: serde_json::Error,
    },
}
