use crate::clients::{ClientEvent, ClientId};
use crate::kernel_command::GivenCommand;
use crate::program::ProgramEvent;

pub enum Event {
    Program { node: String, event: ProgramEvent },
    Client { id: ClientId, event: ClientEvent },
    Command(GivenCommand),
    RestartDue { node: String },
}
