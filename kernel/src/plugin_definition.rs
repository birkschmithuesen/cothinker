use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::{fs, io};

use serde::Deserialize;
use serde_json::Value;
use thiserror::Error;

use crate::plugin_messages::PROTOCOL;
use crate::types::Type;

const FILE_NAME: &str = "plugin.json";

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PluginDefinition {
    pub id: String,
    pub version: String,
    pub protocol: u32,
    pub display: Display,
    pub command: PluginCommand,
    pub inputs: Vec<Input>,
    pub outputs: Vec<Output>,
    pub functions: Vec<Function>,
    pub state: Type,
    pub configuration: Type,
    pub needs_time: bool,
    pub permissions: Vec<Value>,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Display {
    pub en: DisplayText,
    #[serde(flatten)]
    pub other_languages: BTreeMap<String, DisplayText>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DisplayText {
    pub name: String,
    pub description: String,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "Vec<String>")]
pub struct PluginCommand {
    pub program: String,
    pub arguments: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "InputEntry")]
pub struct Input {
    pub name: String,
    pub mandatory: bool,
    pub r#type: Type,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "OutputEntry")]
pub struct Output {
    pub name: String,
    pub r#type: Type,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "FunctionEntry")]
pub struct Function {
    pub name: String,
    pub argument: Type,
}

#[derive(Debug, Error)]
pub enum DefinitionError {
    #[error("{} can't be read: {error}", path.display())]
    Unreadable { path: PathBuf, error: io::Error },
    #[error("{} is not a valid plugin definition: {error}", path.display())]
    Invalid {
        path: PathBuf,
        error: serde_json::Error,
    },
    #[error("{} is not a valid plugin definition: two {side} have the name {name}", path.display())]
    SameName {
        path: PathBuf,
        side: &'static str,
        name: String,
    },
    #[error("the plugin speaks protocol {0}, but the kernel speaks protocol {PROTOCOL}")]
    OtherProtocol(u32),
    #[error("the plugin asks for permissions, and the kernel can't grant any yet")]
    AsksForPermissions,
}

impl PluginDefinition {
    pub fn load(folder: &Path) -> Result<Self, DefinitionError> {
        let path = folder.join(FILE_NAME);
        let text = match fs::read_to_string(&path) {
            Ok(text) => text,
            Err(error) => return Err(DefinitionError::Unreadable { path, error }),
        };
        if let Ok(ProtocolNumber { protocol }) = serde_json::from_str(&text)
            && protocol != PROTOCOL
        {
            return Err(DefinitionError::OtherProtocol(protocol));
        }
        let definition: Self = match serde_json::from_str(&text) {
            Ok(definition) => definition,
            Err(error) => return Err(DefinitionError::Invalid { path, error }),
        };
        if let Some((side, name)) = definition.name_given_twice() {
            let name = name.to_owned();
            return Err(DefinitionError::SameName { path, side, name });
        }
        if !definition.permissions.is_empty() {
            return Err(DefinitionError::AsksForPermissions);
        }
        Ok(definition)
    }

    fn name_given_twice(&self) -> Option<(&'static str, &str)> {
        let inputs = self.inputs.iter().map(|input| &*input.name);
        let outputs = self.outputs.iter().map(|output| &*output.name);
        let functions = self.functions.iter().map(|function| &*function.name);
        first_repeated(inputs)
            .map(|name| ("inputs", name))
            .or_else(|| first_repeated(outputs).map(|name| ("outputs", name)))
            .or_else(|| first_repeated(functions).map(|name| ("functions", name)))
    }

    #[must_use]
    pub fn input(&self, name: &str) -> Option<&Input> {
        self.inputs.iter().find(|input| input.name == name)
    }

    #[must_use]
    pub fn output(&self, name: &str) -> Option<&Output> {
        self.outputs.iter().find(|output| output.name == name)
    }

    #[must_use]
    pub fn function(&self, name: &str) -> Option<&Function> {
        self.functions.iter().find(|function| function.name == name)
    }
}

fn first_repeated<'name>(mut names: impl Iterator<Item = &'name str>) -> Option<&'name str> {
    let mut seen = BTreeSet::new();
    names.find(|&name| !seen.insert(name))
}

#[derive(Deserialize)]
struct ProtocolNumber {
    protocol: u32,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct InputEntry {
    name: String,
    mandatory: bool,
    r#type: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct OutputEntry {
    name: String,
    r#type: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct FunctionEntry {
    name: String,
    argument: Value,
}

impl TryFrom<Vec<String>> for PluginCommand {
    type Error = &'static str;

    fn try_from(words: Vec<String>) -> Result<Self, &'static str> {
        let mut words = words.into_iter();
        Ok(Self {
            program: words.next().ok_or("the command is empty")?,
            arguments: words.collect(),
        })
    }
}

impl TryFrom<InputEntry> for Input {
    type Error = String;

    fn try_from(entry: InputEntry) -> Result<Self, String> {
        Ok(Self {
            r#type: read_type(&entry.r#type, "input", &entry.name)?,
            name: entry.name,
            mandatory: entry.mandatory,
        })
    }
}

impl TryFrom<OutputEntry> for Output {
    type Error = String;

    fn try_from(entry: OutputEntry) -> Result<Self, String> {
        Ok(Self {
            r#type: read_type(&entry.r#type, "output", &entry.name)?,
            name: entry.name,
        })
    }
}

impl TryFrom<FunctionEntry> for Function {
    type Error = String;

    fn try_from(entry: FunctionEntry) -> Result<Self, String> {
        Ok(Self {
            argument: read_type(&entry.argument, "function", &entry.name)?,
            name: entry.name,
        })
    }
}

fn read_type(value: &Value, part: &str, name: &str) -> Result<Type, String> {
    Type::deserialize(value).map_err(|error| format!("{part} {name}: {error}"))
}
