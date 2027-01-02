mod reopening;

pub use reopening::Reopened;

use std::fs::File;
use std::io::{self, Write};
use std::path::PathBuf;

use serde::Serialize;
use serde_json::Value;

use crate::meeting_folder::StorageError;
use crate::plugin_messages::{RejectedPart, Source, Status};
use crate::websocket_messages::{Call, Entry};

const EXCERPT_LENGTH: usize = 100;

pub struct MeetingLog {
    path: PathBuf,
    file: File,
    entries: Vec<Entry>,
    next_entry: u64,
}

pub struct NewEntry {
    pub time: f64,
    pub from: Source,
    pub number: u64,
    pub item: String,
    pub status: Status,
    pub content: Value,
}

pub struct Excerpt {
    pub entries: Vec<Entry>,
    pub more: bool,
}

#[derive(Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
enum Record<'record> {
    Output(&'record Entry),
    Call(&'record LoggedCall),
    Rejected(&'record LoggedRejection),
}

#[derive(Serialize)]
pub struct LoggedCall {
    pub time: f64,
    #[serde(flatten)]
    pub call: Call,
    pub delivered: bool,
    pub reason: Option<String>,
}

#[derive(Serialize)]
pub struct LoggedRejection {
    pub time: f64,
    pub node: String,
    pub what: RejectedPart,
    pub number: Option<u64>,
    pub reason: String,
}

impl MeetingLog {
    pub fn create(path: PathBuf) -> Result<Self, StorageError> {
        let file = File::create_new(&path)
            .and_then(|file| file.try_lock().map(|()| file).map_err(io::Error::from))
            .map_err(StorageError::at(&path))?;
        Ok(Self {
            path,
            file,
            entries: Vec::new(),
            next_entry: 1,
        })
    }

    pub fn add(&mut self, new: NewEntry) -> Result<Option<Entry>, StorageError> {
        let replaced = match self.newest_version(&new.from, &new.item) {
            Some((_, Status::Final)) => return Ok(None),
            Some((open, Status::Open)) => Some(open),
            Some((_, Status::Cut)) | None => None,
        };
        let entry = Entry {
            entry: self.next_entry,
            id: format!("{}:{}", new.from.node, new.number),
            time: new.time,
            from: new.from,
            item: new.item,
            status: new.status,
            content: new.content,
        };
        self.append(entry, replaced).map(Some)
    }

    pub fn cut(&mut self, open: Entry, time: f64) -> Result<Entry, StorageError> {
        let replaced = self
            .entries
            .binary_search_by_key(&open.entry, |entry| entry.entry)
            .ok();
        let cut = Entry {
            entry: self.next_entry,
            time,
            status: Status::Cut,
            ..open
        };
        self.append(cut, replaced)
    }

    fn append(&mut self, entry: Entry, replaced: Option<usize>) -> Result<Entry, StorageError> {
        if entry.status != Status::Open {
            self.write(&Record::Output(&entry))?;
        }
        self.next_entry += 1;
        if let Some(replaced) = replaced {
            self.entries.remove(replaced);
        }
        self.entries.push(entry.clone());
        Ok(entry)
    }

    pub fn add_call(&mut self, call: &LoggedCall) -> Result<(), StorageError> {
        self.write(&Record::Call(call))
    }

    pub fn add_rejection(&mut self, rejection: &LoggedRejection) -> Result<(), StorageError> {
        self.write(&Record::Rejected(rejection))
    }

    pub fn jump_ahead_of(&mut self, last_read: u64, by: u64) {
        self.next_entry = self.next_entry.max(last_read + 1) + by;
    }

    #[must_use]
    pub fn newest(&self, node: &str) -> Excerpt {
        self.newest_before(self.next_entry, node)
    }

    #[must_use]
    pub fn newest_before(&self, entry: u64, node: &str) -> Excerpt {
        let end = self
            .entries
            .partition_point(|earlier| earlier.entry < entry);
        let mut of_node = self.entries[..end]
            .iter()
            .rev()
            .filter(|entry| entry.from.node == node);
        let mut entries: Vec<Entry> = of_node.by_ref().take(EXCERPT_LENGTH).cloned().collect();
        entries.reverse();
        Excerpt {
            entries,
            more: of_node.next().is_some(),
        }
    }

    #[must_use]
    pub fn open_items(&self, node: &str) -> Vec<Entry> {
        self.entries
            .iter()
            .filter(|entry| entry.from.node == node && entry.status == Status::Open)
            .cloned()
            .collect()
    }

    #[must_use]
    pub fn last_output_of(&self, node: &str) -> u64 {
        self.entries
            .iter()
            .filter(|entry| entry.from.node == node)
            .filter_map(|entry| entry.id.rsplit_once(':')?.1.parse().ok())
            .max()
            .unwrap_or(0)
    }

    pub fn after(&self, entry: u64) -> impl Iterator<Item = &Entry> {
        let first = self
            .entries
            .partition_point(|earlier| earlier.entry <= entry);
        self.entries[first..].iter()
    }

    fn newest_version(&self, from: &Source, item: &str) -> Option<(usize, Status)> {
        self.entries
            .iter()
            .enumerate()
            .rfind(|(_, entry)| entry.item == item && entry.from == *from)
            .map(|(index, entry)| (index, entry.status))
    }

    fn write(&mut self, record: &Record) -> Result<(), StorageError> {
        let mut line = serde_json::to_vec(record).expect("every record can be written as JSON");
        line.push(b'\n');
        self.file
            .write_all(&line)
            .map_err(StorageError::at(&self.path))
    }
}
