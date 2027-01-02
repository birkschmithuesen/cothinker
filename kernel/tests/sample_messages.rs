use std::collections::BTreeSet;
use std::fs;
use std::path::Path;

use cothinker::plugin_messages::{FromPlugin, ToPlugin};
use cothinker::websocket_messages::{FromKernel, ToKernel};
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

const OBJECTS_WITH_FIXED_FIELDS: [&str; 6] = [
    "",
    "/from",
    "/entry",
    "/entry/from",
    "/entries/0",
    "/entries/0/from",
];

struct Sample {
    name: String,
    message: Value,
}

fn samples(folder: &str) -> Vec<Sample> {
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../protocol/samples")
        .join(folder);
    let samples: Vec<Sample> = fs::read_dir(&path)
        .unwrap()
        .map(|file| {
            let file = file.unwrap().path();
            Sample {
                name: file.display().to_string(),
                message: serde_json::from_str(&fs::read_to_string(&file).unwrap()).unwrap(),
            }
        })
        .collect();
    assert!(!samples.is_empty(), "{} is empty", path.display());
    samples
}

fn assert_rewrites_every_sample<Message: Serialize + DeserializeOwned>(folder: &str) {
    for Sample { name, message } in samples(folder) {
        let read: Message = serde_json::from_str(&message.to_string())
            .unwrap_or_else(|error| panic!("{name}: {error}"));
        let written = serde_json::to_string(&read).unwrap();
        assert_eq!(
            serde_json::from_str::<Value>(&written).unwrap(),
            message,
            "{name}"
        );
    }
}

#[test]
fn rewrites_every_sample_to_a_plugin() {
    assert_rewrites_every_sample::<ToPlugin>("plugin/to-plugin");
}

#[test]
fn rewrites_every_sample_from_a_plugin() {
    assert_rewrites_every_sample::<FromPlugin>("plugin/from-plugin");
}

#[test]
fn rewrites_every_sample_to_the_kernel() {
    assert_rewrites_every_sample::<ToKernel>("websocket/to-kernel");
}

#[test]
fn rewrites_every_sample_from_the_kernel() {
    assert_rewrites_every_sample::<FromKernel>("websocket/from-kernel");
}

fn assert_refuses_unknown_fields<Message: DeserializeOwned>(folder: &str) {
    for Sample { name, message } in samples(folder) {
        for pointer in OBJECTS_WITH_FIXED_FIELDS {
            let mut changed = message.clone();
            if let Some(Value::Object(object)) = changed.pointer_mut(pointer) {
                object.insert("surprise".to_owned(), Value::from(1));
                let error = serde_json::from_str::<Message>(&changed.to_string())
                    .err()
                    .unwrap_or_else(|| panic!("{name}: accepted a surprise at '{pointer}'"));
                assert!(error.to_string().contains("surprise"), "{name}: {error}");
            }
        }
    }
}

#[test]
fn refuses_an_unknown_field_in_every_message() {
    assert_refuses_unknown_fields::<ToPlugin>("plugin/to-plugin");
    assert_refuses_unknown_fields::<FromPlugin>("plugin/from-plugin");
    assert_refuses_unknown_fields::<ToKernel>("websocket/to-kernel");
    assert_refuses_unknown_fields::<FromKernel>("websocket/from-kernel");
}

fn assert_refuses_missing_fields<Message: DeserializeOwned>(folder: &str) {
    for Sample { name, message } in samples(folder) {
        for pointer in OBJECTS_WITH_FIXED_FIELDS {
            let Some(Value::Object(object)) = message.pointer(pointer) else {
                continue;
            };
            for field in object.keys() {
                if message["type"] == "done" && field == "state" {
                    continue;
                }
                let mut changed = message.clone();
                changed
                    .pointer_mut(pointer)
                    .and_then(Value::as_object_mut)
                    .unwrap()
                    .remove(field);
                assert!(
                    serde_json::from_str::<Message>(&changed.to_string()).is_err(),
                    "{name}: accepted without '{pointer}/{field}'"
                );
            }
        }
    }
}

#[test]
fn refuses_a_missing_field_in_every_message() {
    assert_refuses_missing_fields::<ToPlugin>("plugin/to-plugin");
    assert_refuses_missing_fields::<FromPlugin>("plugin/from-plugin");
    assert_refuses_missing_fields::<ToKernel>("websocket/to-kernel");
    assert_refuses_missing_fields::<FromKernel>("websocket/from-kernel");
}

fn assert_types_with_samples(folder: &str, types: &[&str]) {
    let samples = samples(folder);
    let found: BTreeSet<&str> = samples
        .iter()
        .map(|sample| sample.message["type"].as_str().unwrap())
        .collect();
    assert_eq!(found, types.iter().copied().collect(), "{folder}");
}

#[test]
fn every_message_has_a_sample() {
    assert_types_with_samples(
        "plugin/to-plugin",
        &[
            "start", "input", "call", "rejected", "time", "ended", "stop", "pause", "resume",
        ],
    );
    assert_types_with_samples("plugin/from-plugin", &["ready", "output", "state", "done"]);
    assert_types_with_samples("websocket/to-kernel", &["watch", "page", "call"]);
    assert_types_with_samples(
        "websocket/from-kernel",
        &[
            "meeting", "snapshot", "outputs", "output", "state", "status", "receipt",
        ],
    );
}
