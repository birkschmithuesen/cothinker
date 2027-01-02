use crate::plugin_definition::Input;
use crate::plugin_messages::Source;
use crate::setup::Setup;
use crate::setup_file::WireEnd;

impl Setup {
    pub fn inputs_fed_by(&self, source: &Source) -> impl Iterator<Item = &WireEnd> {
        self.wires
            .iter()
            .filter(|wire| wire.from == *source)
            .map(|wire| &wire.to)
    }

    #[must_use]
    pub fn feeds(&self, source: &Source, end: &WireEnd) -> bool {
        self.inputs_fed_by(source).any(|fed| fed == end)
    }

    #[must_use]
    pub fn input(&self, end: &WireEnd) -> Option<&Input> {
        self.node(&end.node)?.definition.input(&end.input)
    }
}
