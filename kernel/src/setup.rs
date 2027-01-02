use std::fmt::{self, Display, Formatter};
use std::path::{self, Path, PathBuf};

use serde_json::Value;

use crate::plugin_definition::PluginDefinition;
use crate::refusal::Refusal;
use crate::setup_check;
use crate::setup_file::{SetupFile, SpeechEntry, Wire};

pub const SPEECH: &str = "speech";

pub struct NodeName<'id>(pub &'id str);

impl Display for NodeName<'_> {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        match self.0 {
            SPEECH => formatter.write_str("speech layer"),
            id => write!(formatter, "plugin node {id}"),
        }
    }
}

pub struct Setup {
    pub folder: PathBuf,
    pub speech: Node,
    pub nodes: Vec<Node>,
    pub wires: Vec<Wire>,
}

pub struct Node {
    pub id: String,
    pub folder: PathBuf,
    pub definition: PluginDefinition,
    pub configuration: Value,
}

impl Setup {
    pub fn load(path: &Path) -> Result<Self, Refusal> {
        Self::load_with_paths_from(folder_of(path)?, path)
    }

    pub fn load_with_paths_from(folder: PathBuf, path: &Path) -> Result<Self, Refusal> {
        let file = SetupFile::read(path)?;
        let SpeechEntry {
            plugin,
            configuration,
        } = file.speech;
        let setup = Self {
            speech: Node::load(SPEECH.to_owned(), folder.join(plugin), configuration)?,
            nodes: file
                .nodes
                .into_iter()
                .map(|node| Node::load(node.id, folder.join(node.plugin), node.configuration))
                .collect::<Result<_, _>>()?,
            folder,
            wires: file.wires,
        };
        setup_check::check(&setup)?;
        Ok(setup)
    }

    pub fn speech_and_nodes(&self) -> impl Iterator<Item = &Node> {
        std::iter::once(&self.speech).chain(&self.nodes)
    }

    #[must_use]
    pub fn node(&self, id: &str) -> Option<&Node> {
        self.speech_and_nodes().find(|node| node.id == id)
    }
}

impl Node {
    fn load(id: String, folder: PathBuf, mut configuration: Value) -> Result<Self, Refusal> {
        let definition = match PluginDefinition::load(&folder) {
            Ok(definition) => definition,
            Err(error) => return Err(Refusal::Definition { node: id, error }),
        };
        definition.configuration.fill_defaults(&mut configuration);
        if let Err(mismatch) = definition.configuration.check(&configuration) {
            return Err(Refusal::Configuration { node: id, mismatch });
        }
        Ok(Self {
            id,
            folder,
            definition,
            configuration,
        })
    }
}

fn folder_of(setup_file: &Path) -> Result<PathBuf, Refusal> {
    let mut path = path::absolute(setup_file).map_err(|error| Refusal::Unreadable {
        path: setup_file.to_owned(),
        error,
    })?;
    path.pop();
    Ok(path)
}
