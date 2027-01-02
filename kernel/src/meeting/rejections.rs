use serde_json::Value;

use super::Meeting;
use crate::meeting_folder::StorageError;
use crate::meeting_log::LoggedRejection;
use crate::plugin_definition::PluginDefinition;
use crate::plugin_messages::{RejectedPart, ToPlugin};
use crate::rejection::Rejection;
use crate::types::Mismatch;

impl Meeting {
    pub(super) fn take_number(&mut self, node: &str, number: u64) -> Result<(), Rejection> {
        let last = &mut self.node_mut(node).last_output;
        if number <= *last {
            return Err(Rejection::NumberDoesNotGoUp {
                number,
                last: *last,
            });
        }
        *last = number;
        Ok(())
    }

    pub(super) fn check_output(
        &self,
        node: &str,
        output: &str,
        content: &Value,
    ) -> Result<(), Rejection> {
        let declared = self
            .definition_of(node)
            .output(output)
            .ok_or_else(|| Rejection::UnknownOutput(output.to_owned()))?;
        declared
            .r#type
            .check(content)
            .map_err(|mismatch| Rejection::OutputDoesNotFit {
                output: output.to_owned(),
                mismatch,
            })
    }

    pub(super) fn check_state(&self, node: &str, state: &Value) -> Result<(), Mismatch> {
        self.definition_of(node).state.check(state)
    }

    pub(super) fn reject(
        &mut self,
        node: &str,
        what: RejectedPart,
        number: Option<u64>,
        rejection: &Rejection,
    ) -> Result<(), StorageError> {
        let logged = LoggedRejection {
            time: self.clock.now(),
            node: node.to_owned(),
            what,
            number,
            reason: rejection.to_string(),
        };
        self.log.add_rejection(&logged)?;
        self.nodes[node].send(ToPlugin::Rejected {
            what,
            number,
            reason: logged.reason,
        });
        Ok(())
    }

    fn definition_of(&self, node: &str) -> &PluginDefinition {
        let node = self.setup.node(node).expect("the setup has this node");
        &node.definition
    }
}
