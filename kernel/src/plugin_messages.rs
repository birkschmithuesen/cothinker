use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const PROTOCOL: u32 = 1;

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum ToPlugin {
    Start {
        protocol: u32,
        node: String,
        configuration: Value,
        next_output: u64,
        #[serde(deserialize_with = "Option::deserialize")]
        state: Option<Value>,
        continued: bool,
        time: f64,
    },
    Input {
        entry: u64,
        input: String,
        id: String,
        time: f64,
        from: Source,
        item: String,
        status: Status,
        content: Value,
    },
    Call {
        function: String,
        argument: Value,
        time: f64,
    },
    Rejected {
        what: RejectedPart,
        #[serde(deserialize_with = "Option::deserialize")]
        number: Option<u64>,
        reason: String,
    },
    Time {
        time: f64,
    },
    Ended {},
    Stop {},
    Pause {
        time: f64,
    },
    Resume {
        time: f64,
    },
}

#[derive(Clone, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Source {
    pub node: String,
    pub output: String,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    Open,
    Final,
    Cut,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RejectedPart {
    Output,
    State,
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
pub enum FromPlugin {
    Ready {
        plugin: String,
        version: String,
        protocol: u32,
    },
    Output {
        number: u64,
        output: String,
        item: String,
        status: Status,
        content: Value,
    },
    State {
        state: Value,
    },
    Done {
        input: String,
        entry: u64,
        #[serde(skip_serializing_if = "Option::is_none")]
        state: Option<Value>,
    },
}
