use std::collections::BTreeSet;

use crate::plugin_definition::{Input, Output};
use crate::plugin_messages::Source;
use crate::refusal::Refusal;
use crate::setup::Setup;
use crate::setup_file::{Wire, WireEnd};

pub fn check(setup: &Setup) -> Result<(), Refusal> {
    check_node_ids(setup)?;
    for wire in &setup.wires {
        check_wire(setup, wire)?;
    }
    check_mandatory_inputs(setup)
}

fn check_node_ids(setup: &Setup) -> Result<(), Refusal> {
    if let Some(node) = setup.nodes.iter().find(|node| !can_name_a_file(&node.id)) {
        return Err(Refusal::NodeId(node.id.clone()));
    }
    let mut seen = BTreeSet::new();
    match setup.speech_and_nodes().find(|node| !seen.insert(&node.id)) {
        Some(node) => Err(Refusal::DuplicateNode(node.id.clone())),
        None => Ok(()),
    }
}

fn can_name_a_file(id: &str) -> bool {
    !id.is_empty()
        && id
            .chars()
            .all(|character| character.is_ascii_alphanumeric() || "-_".contains(character))
}

fn check_wire(setup: &Setup, wire: &Wire) -> Result<(), Refusal> {
    let output = output_of(setup, &wire.from)?;
    let input = input_of(setup, &wire.to)?;
    output
        .r#type
        .fits(&input.r#type)
        .map_err(|mismatch| Refusal::WireDoesNotFit {
            wire: Box::new(wire.clone()),
            mismatch,
        })
}

fn check_mandatory_inputs(setup: &Setup) -> Result<(), Refusal> {
    for node in setup.speech_and_nodes() {
        for input in node
            .definition
            .inputs
            .iter()
            .filter(|input| input.mandatory)
        {
            let end = WireEnd {
                node: node.id.clone(),
                input: input.name.clone(),
            };
            if !setup.wires.iter().any(|wire| wire.to == end) {
                return Err(Refusal::UnwiredInput(end));
            }
        }
    }
    Ok(())
}

fn output_of<'setup>(setup: &'setup Setup, start: &Source) -> Result<&'setup Output, Refusal> {
    let Some(node) = setup.node(&start.node) else {
        return Err(Refusal::WireFromUnknownNode(start.clone()));
    };
    node.definition
        .output(&start.output)
        .ok_or_else(|| Refusal::WireFromUnknownOutput(start.clone()))
}

fn input_of<'setup>(setup: &'setup Setup, end: &WireEnd) -> Result<&'setup Input, Refusal> {
    let Some(node) = setup.node(&end.node) else {
        return Err(Refusal::WireToUnknownNode(end.clone()));
    };
    node.definition
        .input(&end.input)
        .ok_or_else(|| Refusal::WireToUnknownInput(end.clone()))
}
