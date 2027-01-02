use std::fmt::{self, Display, Formatter};

#[derive(Clone, Debug)]
pub struct Mismatch {
    place: String,
    problem: String,
}

impl Mismatch {
    pub(super) fn new(problem: impl Into<String>) -> Self {
        Self {
            place: String::new(),
            problem: problem.into(),
        }
    }

    pub(super) fn in_field(self, name: &str) -> Self {
        self.inside(&format!(".{name}"))
    }

    pub(super) fn in_element(self, index: usize) -> Self {
        self.inside(&format!("[{index}]"))
    }

    pub(super) fn in_every_element(self) -> Self {
        self.inside("[]")
    }

    fn inside(self, step: &str) -> Self {
        Self {
            place: format!("{step}{}", self.place),
            ..self
        }
    }
}

impl Display for Mismatch {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        write!(formatter, "{} {}", self.place, self.problem)
    }
}
