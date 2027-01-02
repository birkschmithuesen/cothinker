mod reading;

use std::borrow::Cow;
use std::collections::BTreeMap;
use std::fs;
use std::io;
use std::iter::repeat_with;
use std::path::{Path, PathBuf};

use jiff::ZonedDateTime;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use thiserror::Error;

use crate::bookmark::Bookmark;
use crate::setup::Setup;
use crate::websocket_messages::MeetingStatus;

const SETUP: &str = "setup.json";
const FACTS: &str = "meeting.json";
const NODES: &str = "nodes";
const ID_CHARACTERS: &[u8] = b"abcdefghijklmnopqrstuvwxyz0123456789";

#[derive(Clone)]
pub struct MeetingFolder {
    pub meeting_id: String,
    path: PathBuf,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Facts {
    pub setup_folder: String,
    pub started_at: String,
    pub speed: f64,
    pub time: f64,
    pub pauses: Vec<Pause>,
    pub ended: bool,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct Pause {
    pub from: f64,
    pub to: Option<f64>,
}

#[derive(Deserialize, Serialize)]
pub struct Progress<'node> {
    pub time: f64,
    pub bookmarks: Cow<'node, BTreeMap<String, Bookmark>>,
    pub state: Cow<'node, Option<Value>>,
}

#[derive(Debug, Error)]
#[error("{} can't be written: {error}", path.display())]
pub struct StorageError {
    path: PathBuf,
    error: io::Error,
}

impl StorageError {
    pub fn at(path: &Path) -> impl FnOnce(io::Error) -> Self {
        move |error| Self {
            path: path.to_owned(),
            error,
        }
    }
}

impl Facts {
    #[must_use]
    pub fn of_a_new_meeting(setup: &Setup, speed: f64) -> Self {
        Self {
            setup_folder: setup.folder.display().to_string(),
            started_at: ZonedDateTime::now()
                .strftime("%Y-%m-%dT%H:%M:%S%.3f%:z")
                .to_string(),
            speed,
            time: 0.0,
            pauses: Vec::new(),
            ended: false,
        }
    }

    #[must_use]
    pub fn status(&self) -> MeetingStatus {
        if self.ended {
            MeetingStatus::Ended
        } else if self.pauses.last().is_some_and(|pause| pause.to.is_none()) {
            MeetingStatus::Paused
        } else {
            MeetingStatus::Running
        }
    }
}

impl MeetingFolder {
    pub fn create(data: &Path, setup_file: &Path, facts: &Facts) -> Result<Self, StorageError> {
        let meeting_id = new_meeting_id();
        let path = data.join(&meeting_id);
        fs::create_dir_all(data).map_err(StorageError::at(data))?;
        fs::create_dir(&path).map_err(StorageError::at(&path))?;
        let folder = Self { meeting_id, path };
        let setup_copy = folder.setup_copy();
        fs::copy(setup_file, &setup_copy).map_err(StorageError::at(&setup_copy))?;
        folder.save_facts(facts)?;
        let nodes = folder.path.join(NODES);
        fs::create_dir(&nodes).map_err(StorageError::at(&nodes))?;
        Ok(folder)
    }

    pub fn save_facts(&self, facts: &Facts) -> Result<(), StorageError> {
        self.replace(FACTS, facts)
    }

    pub fn save_node(&self, node: &str, progress: &Progress) -> Result<(), StorageError> {
        self.replace(&format!("{NODES}/{node}.json"), progress)
    }

    #[must_use]
    pub fn setup_copy(&self) -> PathBuf {
        self.path.join(SETUP)
    }

    #[must_use]
    pub fn log_file(&self) -> PathBuf {
        self.path.join("log.jsonl")
    }

    pub fn remove(&self) -> Result<(), StorageError> {
        fs::remove_dir_all(&self.path).map_err(StorageError::at(&self.path))
    }

    fn replace(&self, name: &str, content: &impl Serialize) -> Result<(), StorageError> {
        let path = self.path.join(name);
        let draft = path.with_extension("draft");
        let text = serde_json::to_vec_pretty(content).expect("every record can be written as JSON");
        fs::write(&draft, text)
            .and_then(|()| fs::rename(&draft, &path))
            .map_err(StorageError::at(&path))
    }
}

fn new_meeting_id() -> String {
    let minute = ZonedDateTime::now().strftime("%Y-%m-%d-%H%M");
    let characters: String =
        repeat_with(|| char::from(ID_CHARACTERS[fastrand::usize(..ID_CHARACTERS.len())]))
            .take(4)
            .collect();
    format!("{minute}-{characters}")
}
