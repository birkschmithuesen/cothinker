use std::fmt::{self, Display, Formatter};

use clap::Subcommand;
use serde::{Deserialize, Serialize};
use tokio::sync::oneshot;

use crate::setup::NodeName;
use crate::websocket_messages::{MeetingReport, NodeStatus};

#[derive(Debug, Deserialize, Serialize, Subcommand)]
#[serde(tag = "command", rename_all = "snake_case", deny_unknown_fields)]
pub enum KernelCommand {
    #[command(
        about = "Shows the meeting, the speech layer and each plugin node, with their unread entries"
    )]
    Status {},
    #[command(about = "Pauses the meeting: nothing new is heard, and the meeting time goes on")]
    Pause {},
    #[command(about = "Goes on after a pause, from the same spot")]
    Resume {},
    #[command(about = "Ends the meeting; the system runs on until it is switched off")]
    End {},
    #[command(about = "Restarts a failed plugin node or the failed speech layer")]
    Restart {
        #[arg(help = "ID of the plugin node in the setup, or speech for the speech layer")]
        node: String,
    },
    #[command(about = "Switches the system off")]
    Stop {
        #[arg(long)]
        #[arg(help = "Switches off even when entries are unread or items are open")]
        #[serde(default)]
        anyway: bool,
    },
}

pub struct GivenCommand {
    pub command: KernelCommand,
    pub reply_to: oneshot::Sender<CommandReply>,
}

#[derive(Debug, Serialize)]
pub struct CommandReply {
    pub ok: bool,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub data: Option<StatusReport>,
}

#[derive(Debug, Serialize)]
pub struct StatusReport {
    pub meeting: MeetingReport,
    pub nodes: Vec<NodeReport>,
}

#[derive(Debug, Serialize)]
pub struct NodeReport {
    pub node: String,
    pub status: NodeStatus,
    pub unread: usize,
}

impl CommandReply {
    #[must_use]
    pub fn done(message: impl Into<String>) -> Self {
        Self {
            ok: true,
            message: message.into(),
            data: None,
        }
    }

    #[must_use]
    pub fn refused(reason: impl Into<String>) -> Self {
        Self {
            ok: false,
            message: reason.into(),
            data: None,
        }
    }
}

impl From<StatusReport> for CommandReply {
    fn from(report: StatusReport) -> Self {
        Self {
            ok: true,
            message: report.to_string(),
            data: Some(report),
        }
    }
}

impl Display for StatusReport {
    fn fmt(&self, formatter: &mut Formatter) -> fmt::Result {
        let MeetingReport {
            id,
            status,
            listening,
            ..
        } = &self.meeting;
        let listening = if *listening { "yes" } else { "no" };
        write!(
            formatter,
            "Meeting ID: {id}\nStatus: {status}\nListening: {listening}"
        )?;
        for NodeReport {
            node,
            status,
            unread,
        } in &self.nodes
        {
            write!(
                formatter,
                "\nStatus of the {}: {status}, unread entries: {unread}",
                NodeName(node)
            )?;
        }
        Ok(())
    }
}
