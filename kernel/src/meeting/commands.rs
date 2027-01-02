use super::Meeting;
use crate::kernel_command::{CommandReply, GivenCommand, KernelCommand};
use crate::meeting_folder::StorageError;

impl Meeting {
    pub(super) fn handle_command(&mut self, given: GivenCommand) -> Result<(), StorageError> {
        let GivenCommand { command, reply_to } = given;
        let reply = match command {
            KernelCommand::Status {} => self.status_report().into(),
            KernelCommand::Pause {} => self.pause()?,
            KernelCommand::Resume {} => self.resume()?,
            KernelCommand::End {} => self.end()?,
            KernelCommand::Restart { node } => self.restart(&node),
            KernelCommand::Stop { anyway } => match self.unfinished_work() {
                Some(work) if !anyway => CommandReply::refused(work.to_string()),
                _ => {
                    self.switch_off_asked_by = Some(reply_to);
                    return Ok(());
                }
            },
        };
        let _ = reply_to.send(reply);
        Ok(())
    }
}
