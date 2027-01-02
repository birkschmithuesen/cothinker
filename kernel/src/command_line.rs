use std::path::PathBuf;
use std::process::ExitCode;

use clap::{Args, Parser, Subcommand};
use tokio::runtime::Runtime;

use crate::kernel_command::KernelCommand;
use crate::system_run::{self, Options};
use crate::terminal;

#[derive(Parser)]
#[command(about = "Runs meetings in which plugins listen, think and show results")]
struct CommandLine {
    #[arg(long, global = true, default_value_t = 4700)]
    #[arg(help = "Port of the meeting on this machine; start and return take any free one for 0")]
    port: u16,
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    #[command(about = "Checks a setup and starts its meeting")]
    Start {
        #[arg(help = "Path of the setup file")]
        setup: PathBuf,
        #[command(flatten)]
        options: StartOptions,
    },
    #[command(about = "Returns to a meeting after a crash or a switch-off, where it stopped")]
    Return {
        #[arg(help = "ID that start printed")]
        meeting_id: String,
        #[command(flatten)]
        folder: DataFolder,
    },
    #[command(flatten)]
    Kernel(KernelCommand),
}

#[derive(Args)]
struct StartOptions {
    #[arg(long, default_value_t = 1.0, value_parser = parse_speed)]
    #[arg(help = "How many times faster than real time the meeting time runs")]
    speed: f64,
    #[command(flatten)]
    folder: DataFolder,
}

#[derive(Args)]
struct DataFolder {
    #[arg(long, value_name = "FOLDER", default_value = "meetings")]
    #[arg(help = "Folder that holds one folder per meeting")]
    data: PathBuf,
}

pub fn run() -> ExitCode {
    let runtime = Runtime::new().expect("the system lets the kernel start its threads");
    let CommandLine { port, command } = CommandLine::parse();
    let result = match command {
        Command::Start {
            setup,
            options: StartOptions { speed, folder },
        } => {
            let data = folder.data;
            runtime.block_on(system_run::start(&setup, Options { speed, data, port }))
        }
        Command::Return { meeting_id, folder } => {
            runtime.block_on(system_run::return_to(&meeting_id, &folder.data, port))
        }
        Command::Kernel(command) => runtime.block_on(terminal::give(&command, port)),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("{failure}");
            ExitCode::FAILURE
        }
    }
}

fn parse_speed(text: &str) -> Result<f64, &'static str> {
    match text.parse() {
        Ok(speed) if f64::is_finite(speed) && speed > 0.0 => Ok(speed),
        _ => Err("the speed has to be a number above 0"),
    }
}
