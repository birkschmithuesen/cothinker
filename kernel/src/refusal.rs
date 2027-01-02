use std::io;
use std::path::PathBuf;

use thiserror::Error;

use crate::plugin_definition::DefinitionError;
use crate::plugin_messages::Source;
use crate::setup::NodeName;
use crate::setup_file::{Wire, WireEnd};
use crate::types::Mismatch;

#[derive(Debug, Error)]
pub enum Refusal {
    #[error("{} can't be read: {error}", path.display())]
    Unreadable { path: PathBuf, error: io::Error },
    #[error("{} is not a valid setup file: {reason}", path.display())]
    NotASetupFile { path: PathBuf, reason: String },
    #[error("a plugin node has the ID \"{0}\", but an ID is made of letters, digits, - and _")]
    NodeId(String),
    #[error("the ID {0} is given more than once")]
    DuplicateNode(String),
    #[error("{}: {error}", NodeName(node))]
    Definition {
        node: String,
        error: DefinitionError,
    },
    #[error("{}: configuration{mismatch}", NodeName(node))]
    Configuration { node: String, mismatch: Mismatch },
    #[error("a wire starts at {0}, but the setup has no plugin node {node}", node = .0.node)]
    WireFromUnknownNode(Source),
    #[error("a wire ends at {0}, but the setup has no plugin node {node}", node = .0.node)]
    WireToUnknownNode(WireEnd),
    #[error("a wire starts at {0}, which has no such output")]
    WireFromUnknownOutput(Source),
    #[error("a wire ends at {0}, which has no such input")]
    WireToUnknownInput(WireEnd),
    #[error("the wire from {} to {} does not fit: content{mismatch}", wire.from, wire.to)]
    WireDoesNotFit { wire: Box<Wire>, mismatch: Mismatch },
    #[error("{0} is mandatory, but no wire ends there")]
    UnwiredInput(WireEnd),
}
