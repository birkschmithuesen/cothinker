use super::Meeting;
use super::ending::ALREADY_ENDED;
use crate::kernel_command::CommandReply;
use crate::meeting_folder::{Pause, StorageError};
use crate::plugin_messages::ToPlugin;
use crate::setup::SPEECH;
use crate::websocket_messages::{MeetingStatus, NodeStatus};

impl Meeting {
    pub(super) fn pause(&mut self) -> Result<CommandReply, StorageError> {
        match self.facts.status() {
            MeetingStatus::Ended => Ok(CommandReply::refused(ALREADY_ENDED)),
            MeetingStatus::Paused => Ok(CommandReply::refused("The meeting is already paused")),
            MeetingStatus::Running => {
                let time = self.clock.now();
                self.facts.pauses.push(Pause {
                    from: time,
                    to: None,
                });
                self.save_and_tell(ToPlugin::Pause { time })?;
                Ok(CommandReply::done("The meeting is paused"))
            }
        }
    }

    pub(super) fn resume(&mut self) -> Result<CommandReply, StorageError> {
        match self.facts.status() {
            MeetingStatus::Ended => Ok(CommandReply::refused(ALREADY_ENDED)),
            MeetingStatus::Running => Ok(CommandReply::refused("The meeting is not paused")),
            MeetingStatus::Paused => {
                let time = self.clock.now();
                if let Some(pause) = self.facts.pauses.last_mut() {
                    pause.to = Some(time);
                }
                self.save_and_tell(ToPlugin::Resume { time })?;
                Ok(CommandReply::done("The meeting goes on"))
            }
        }
    }

    pub(super) fn tell_speech_every_pause(&self) {
        if self.facts.ended {
            return;
        }
        for &Pause { from, to } in &self.facts.pauses {
            self.nodes[SPEECH].send(ToPlugin::Pause { time: from });
            if let Some(time) = to {
                self.nodes[SPEECH].send(ToPlugin::Resume { time });
            }
        }
    }

    fn save_and_tell(&mut self, message: ToPlugin) -> Result<(), StorageError> {
        self.save_facts()?;
        self.tell_all_about_the_meeting();
        let speech = &self.nodes[SPEECH];
        if speech.status == NodeStatus::Running {
            speech.send(message);
        }
        Ok(())
    }
}
