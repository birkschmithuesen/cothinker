mod keywords;
mod mismatch;

use std::collections::{BTreeMap, BTreeSet};
use std::fmt::{self, Display, Formatter};

use serde::Deserialize;
use serde_json::{Map, Value};

pub use mismatch::Mismatch;

#[derive(Clone, Debug, Deserialize)]
#[serde(try_from = "Map<String, Value>")]
pub struct Type {
    shape: Shape,
    default: Option<Value>,
}

#[derive(Clone, Debug)]
enum Shape {
    Object(Fields),
    List(Box<Type>),
    String,
    Enum(BTreeSet<String>),
    Number,
    Integer,
}

type Fields = BTreeMap<String, Field>;

#[derive(Clone, Debug)]
struct Field {
    r#type: Type,
    required: bool,
}

impl Type {
    pub fn fits(&self, input: &Self) -> Result<(), Mismatch> {
        match (&self.shape, &input.shape) {
            (Shape::Object(sent), Shape::Object(asked_for)) => fields_fit(sent, asked_for),
            (Shape::List(sent), Shape::List(asked_for)) => {
                sent.fits(asked_for).map_err(Mismatch::in_every_element)
            }
            (Shape::Enum(sent), Shape::Enum(asked_for)) if sent.is_subset(asked_for) => Ok(()),
            (Shape::String | Shape::Enum(_), Shape::String)
            | (Shape::Number | Shape::Integer, Shape::Number)
            | (Shape::Integer, Shape::Integer) => Ok(()),
            _ => Err(Mismatch::new(format!(
                "is {self}, but the input asks for {input}"
            ))),
        }
    }

    pub fn check(&self, value: &Value) -> Result<(), Mismatch> {
        match (&self.shape, value) {
            (Shape::Object(fields), Value::Object(object)) => check_fields(fields, object),
            (Shape::List(r#type), Value::Array(elements)) => elements
                .iter()
                .enumerate()
                .try_for_each(|(index, element)| {
                    r#type
                        .check(element)
                        .map_err(|mismatch| mismatch.in_element(index))
                }),
            (Shape::Enum(allowed), Value::String(text)) if allowed.contains(text) => Ok(()),
            (Shape::Integer, Value::Number(number)) if number.is_i64() || number.is_u64() => Ok(()),
            (Shape::String, Value::String(_)) | (Shape::Number, Value::Number(_)) => Ok(()),
            _ => Err(Mismatch::new(format!("must be {self}"))),
        }
    }

    pub fn fill_defaults(&self, value: &mut Value) {
        match (&self.shape, value) {
            (Shape::Object(fields), Value::Object(object)) => {
                for (name, field) in fields {
                    if let Some(value) = object.get_mut(name) {
                        field.r#type.fill_defaults(value);
                    } else if let Some(default) = &field.r#type.default {
                        object.insert(name.clone(), default.clone());
                    }
                }
            }
            (Shape::List(r#type), Value::Array(elements)) => {
                for element in elements {
                    r#type.fill_defaults(element);
                }
            }
            _ => {}
        }
    }

    pub fn remove_unasked_fields(&self, value: &mut Value) {
        match (&self.shape, value) {
            (Shape::Object(fields), Value::Object(object)) => {
                object.retain(|name, value| match fields.get(name) {
                    Some(field) => {
                        field.r#type.remove_unasked_fields(value);
                        true
                    }
                    None => false,
                });
            }
            (Shape::List(r#type), Value::Array(elements)) => {
                for element in elements {
                    r#type.remove_unasked_fields(element);
                }
            }
            _ => {}
        }
    }
}

fn fields_fit(sent: &Fields, asked_for: &Fields) -> Result<(), Mismatch> {
    asked_for.iter().try_for_each(|(name, field)| {
        match sent.get(name) {
            None if field.required => Err(Mismatch::new("is missing, but the input requires it")),
            None => Ok(()),
            Some(sent) if field.required && !sent.required => Err(Mismatch::new(
                "is not always sent, but the input requires it",
            )),
            Some(sent) => sent.r#type.fits(&field.r#type),
        }
        .map_err(|mismatch| mismatch.in_field(name))
    })
}

fn check_fields(fields: &Fields, object: &Map<String, Value>) -> Result<(), Mismatch> {
    if let Some(name) = object.keys().find(|name| !fields.contains_key(*name)) {
        return Err(Mismatch::new("is not a known field").in_field(name));
    }
    fields.iter().try_for_each(|(name, field)| {
        match object.get(name) {
            None if field.required => Err(Mismatch::new("is missing")),
            None => Ok(()),
            Some(value) => field.r#type.check(value),
        }
        .map_err(|mismatch| mismatch.in_field(name))
    })
}

impl Display for Type {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        match &self.shape {
            Shape::Object(_) => write!(formatter, "an object"),
            Shape::List(_) => write!(formatter, "a list"),
            Shape::String => write!(formatter, "a string"),
            Shape::Enum(allowed) => {
                let allowed: Vec<&str> = allowed.iter().map(String::as_str).collect();
                write!(formatter, "one of {}", allowed.join(", "))
            }
            Shape::Number => write!(formatter, "a number"),
            Shape::Integer => write!(formatter, "an integer"),
        }
    }
}
