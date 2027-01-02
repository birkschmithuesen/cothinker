use std::fmt::{self, Display, Formatter};

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::plugin_messages::{Source, Status};

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum ToKernel {
    Watch { node: String },
    Page { node: String, before: u64 },
    Call(Call),
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Call {
    pub call: String,
    pub node: String,
    pub function: String,
    pub argument: Value,
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum FromKernel {
    Meeting(MeetingReport),
    Snapshot {
        node: String,
        status: NodeStatus,
        #[serde(deserialize_with = "Option::deserialize")]
        state: Option<Value>,
        entries: Vec<Entry>,
        more: bool,
    },
    Outputs {
        node: String,
        entries: Vec<Entry>,
        more: bool,
    },
    Output {
        node: String,
        entry: Entry,
    },
    State {
        node: String,
        state: Value,
    },
    Status {
        node: String,
        status: NodeStatus,
    },
    Receipt {
        call: String,
        delivered: bool,
        #[serde(deserialize_with = "Option::deserialize")]
        reason: Option<String>,
    },
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingReport {
    pub id: String,
    pub started_at: String,
    pub status: MeetingStatus,
    pub listening: bool,
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Entry {
    pub entry: u64,
    pub id: String,
    pub time: f64,
    pub from: Source,
    pub item: String,
    pub status: Status,
    pub content: Value,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum MeetingStatus {
    Running,
    Paused,
    Ended,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NodeStatus {
    Starting,
    Running,
    Failed,
}

impl Display for MeetingStatus {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        self.serialize(formatter)
    }
}

impl Display for NodeStatus {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        self.serialize(formatter)
    }
}
