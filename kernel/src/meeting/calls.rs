use thiserror::Error;

use super::Meeting;
use crate::clients::ClientId;
use crate::meeting_folder::StorageError;
use crate::meeting_log::LoggedCall;
use crate::plugin_messages::ToPlugin;
use crate::setup::NodeName;
use crate::types::Mismatch;
use crate::websocket_messages::{Call, FromKernel, NodeStatus};

#[derive(Debug, Error)]
enum CallRefusal {
    #[error("the setup has no plugin node {0}")]
    UnknownNode(String),
    #[error("the {} is not running", NodeName(.0))]
    NotRunning(String),
    #[error("the {} has no function {function}", NodeName(node))]
    UnknownFunction { node: String, function: String },
    #[error("argument{0}")]
    ArgumentDoesNotFit(Mismatch),
}

impl Meeting {
    pub(super) fn handle_call(&mut self, id: ClientId, call: Call) -> Result<(), StorageError> {
        let refusal = self.check_call(&call).err();
        let logged = LoggedCall {
            time: self.clock.now(),
            call,
            delivered: refusal.is_none(),
            reason: refusal.map(|refusal| refusal.to_string()),
        };
        self.log.add_call(&logged)?;
        let LoggedCall {
            time,
            call,
            delivered,
            reason,
        } = logged;
        if delivered {
            self.nodes[&call.node].send(ToPlugin::Call {
                function: call.function,
                argument: call.argument,
                time,
            });
        }
        let receipt = FromKernel::Receipt {
            call: call.call,
            delivered,
            reason,
        };
        self.clients.send(id, receipt);
        Ok(())
    }

    fn check_call(&self, call: &Call) -> Result<(), CallRefusal> {
        let Call { node, function, .. } = call;
        let definition = match self.setup.node(node) {
            Some(node) => &node.definition,
            None => return Err(CallRefusal::UnknownNode(node.clone())),
        };
        if self.nodes[node].status != NodeStatus::Running {
            return Err(CallRefusal::NotRunning(node.clone()));
        }
        let Some(offered) = definition.function(function) else {
            return Err(CallRefusal::UnknownFunction {
                node: node.clone(),
                function: function.clone(),
            });
        };
        offered
            .argument
            .check(&call.argument)
            .map_err(CallRefusal::ArgumentDoesNotFit)
    }
}
