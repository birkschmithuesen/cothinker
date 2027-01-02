use std::fmt::{self, Display, Formatter};
use std::fs;
use std::path::Path;

use serde::Deserialize;
use serde_json::Value;

use crate::plugin_messages::Source;
use crate::refusal::Refusal;
use crate::setup::NodeName;

const FORMAT: &str = "cothinker-setup";
const VERSION: u32 = 1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SetupFile {
    format: String,
    version: u32,
    pub title: String,
    pub speech: SpeechEntry,
    pub nodes: Vec<NodeEntry>,
    pub wires: Vec<Wire>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SpeechEntry {
    pub plugin: String,
    pub configuration: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NodeEntry {
    pub id: String,
    pub name: String,
    pub plugin: String,
    pub configuration: Value,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Wire {
    pub from: Source,
    pub to: WireEnd,
}

#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WireEnd {
    pub node: String,
    pub input: String,
}

impl Display for Source {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        write!(
            formatter,
            "output {} of the {}",
            self.output,
            NodeName(&self.node)
        )
    }
}

impl Display for WireEnd {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        write!(
            formatter,
            "input {} of the {}",
            self.input,
            NodeName(&self.node)
        )
    }
}

impl SetupFile {
    pub fn read(path: &Path) -> Result<Self, Refusal> {
        let text = fs::read_to_string(path).map_err(|error| Refusal::Unreadable {
            path: path.to_owned(),
            error,
        })?;
        Self::parse(&text).map_err(|reason| Refusal::NotASetupFile {
            path: path.to_owned(),
            reason,
        })
    }

    fn parse(text: &str) -> Result<Self, String> {
        let file: Self = serde_json::from_str(text).map_err(|error| error.to_string())?;
        if file.format != FORMAT {
            return Err(format!("the format is not {FORMAT}"));
        }
        if file.version != VERSION {
            return Err(format!(
                "version {} is not supported, only version {VERSION}",
                file.version
            ));
        }
        Ok(file)
    }
}
