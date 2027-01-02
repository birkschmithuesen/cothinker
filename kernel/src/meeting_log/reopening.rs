use std::fs::{File, OpenOptions};
use std::io::{self, ErrorKind, Read};
use std::path::{Path, PathBuf};

use serde::Deserialize;

use super::MeetingLog;
use crate::no_return::NoReturn;
use crate::websocket_messages::Entry;

#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case")]
enum SavedRecord {
    Output(Entry),
    Call { time: f64 },
    Rejected { time: f64 },
}

pub struct Reopened {
    pub log: MeetingLog,
    pub last_time: f64,
}

impl MeetingLog {
    pub fn reopen(path: PathBuf) -> Result<Reopened, NoReturn> {
        let (file, text) = match open_alone(&path).and_then(read_whole_lines) {
            Ok(read) => read,
            Err(error) if error.kind() == ErrorKind::WouldBlock => {
                return Err(NoReturn::StillRunning);
            }
            Err(error) => return Err(NoReturn::Unreadable { path, error }),
        };
        let mut entries: Vec<Entry> = Vec::new();
        let mut last_time = 0.0;
        for record in serde_json::Deserializer::from_slice(&text).into_iter() {
            match record {
                Ok(SavedRecord::Output(entry)) => {
                    last_time = entry.time;
                    entries.push(entry);
                }
                Ok(SavedRecord::Call { time } | SavedRecord::Rejected { time }) => {
                    last_time = time;
                }
                Err(error) => return Err(NoReturn::Broken { path, error }),
            }
        }
        let log = Self {
            path,
            file,
            next_entry: entries.last().map_or(0, |entry| entry.entry) + 1,
            entries,
        };
        Ok(Reopened { log, last_time })
    }
}

fn open_alone(path: &Path) -> io::Result<File> {
    let file = OpenOptions::new().read(true).append(true).open(path)?;
    file.try_lock()?;
    Ok(file)
}

fn read_whole_lines(mut file: File) -> io::Result<(File, Vec<u8>)> {
    let mut text = Vec::new();
    file.read_to_end(&mut text)?;
    let whole = text
        .iter()
        .rposition(|&byte| byte == b'\n')
        .map_or(0, |end| end + 1);
    if whole < text.len() {
        text.truncate(whole);
        file.set_len(whole as u64)?;
    }
    Ok((file, text))
}
