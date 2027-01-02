use std::collections::{BTreeMap, BTreeSet};

use serde::Deserialize;
use serde_json::{Map, Value};

use super::{Field, Fields, Shape, Type};

#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "lowercase", deny_unknown_fields)]
enum ShapeKeywords {
    Object {
        #[serde(default)]
        properties: BTreeMap<String, Type>,
        #[serde(default)]
        required: BTreeSet<String>,
    },
    Array {
        items: Box<Type>,
    },
    String {
        r#enum: Option<BTreeSet<String>>,
    },
    Number {},
    Integer {},
}

impl TryFrom<Map<String, Value>> for Type {
    type Error = String;

    fn try_from(mut keywords: Map<String, Value>) -> Result<Self, String> {
        if let Some(description) = keywords.remove("description")
            && !description.is_string()
        {
            return Err("the description of a type must be a string".to_owned());
        }
        let default = keywords.remove("default");
        let shape = ShapeKeywords::deserialize(Value::Object(keywords))
            .map_err(|error| error.to_string())?
            .try_into()?;
        Ok(Self { shape, default })
    }
}

impl TryFrom<ShapeKeywords> for Shape {
    type Error = String;

    fn try_from(keywords: ShapeKeywords) -> Result<Self, String> {
        Ok(match keywords {
            ShapeKeywords::Object {
                properties,
                required,
            } => Self::Object(fields(properties, &required)?),
            ShapeKeywords::Array { items } => Self::List(items),
            ShapeKeywords::String { r#enum: None } => Self::String,
            ShapeKeywords::String {
                r#enum: Some(values),
            } => Self::Enum(values),
            ShapeKeywords::Number {} => Self::Number,
            ShapeKeywords::Integer {} => Self::Integer,
        })
    }
}

fn fields(
    properties: BTreeMap<String, Type>,
    required: &BTreeSet<String>,
) -> Result<Fields, String> {
    if let Some(name) = required.iter().find(|name| !properties.contains_key(*name)) {
        return Err(format!(
            "the type requires the field {name}, but does not describe it"
        ));
    }
    Ok(properties
        .into_iter()
        .map(|(name, r#type)| {
            let required = required.contains(&name);
            (name, Field { r#type, required })
        })
        .collect())
}
