use std::ffi::OsStr;
use std::fs;
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

use serde::de::DeserializeOwned;

use super::{FACTS, Facts, MeetingFolder, NODES, Progress};
use crate::no_return::NoReturn;

impl MeetingFolder {
    pub fn find(data: &Path, meeting_id: &str) -> Result<Self, NoReturn> {
        let path = data.join(meeting_id);
        let meeting_id = meeting_id.to_owned();
        if path.file_name() == Some(OsStr::new(&meeting_id)) && path.is_dir() {
            Ok(Self { meeting_id, path })
        } else {
            let data = data.to_owned();
            Err(NoReturn::UnknownMeeting { data, meeting_id })
        }
    }

    pub fn facts(&self) -> Result<Facts, NoReturn> {
        read(self.path.join(FACTS))
    }

    pub fn progress_of(&self, node: &str) -> Result<Option<Progress<'static>>, NoReturn> {
        match read(self.path.join(format!("{NODES}/{node}.json"))) {
            Err(NoReturn::Unreadable { error, .. }) if error.kind() == ErrorKind::NotFound => {
                Ok(None)
            }
            progress => progress.map(Some),
        }
    }
}

fn read<Record: DeserializeOwned>(path: PathBuf) -> Result<Record, NoReturn> {
    let text = match fs::read(&path) {
        Ok(text) => text,
        Err(error) => return Err(NoReturn::Unreadable { path, error }),
    };
    serde_json::from_slice(&text).map_err(|error| NoReturn::Broken { path, error })
}
