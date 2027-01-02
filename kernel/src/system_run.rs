use std::path::{Path, PathBuf};
use std::pin::pin;
use std::time::Duration;

use tokio::sync::oneshot;
use tokio::time::timeout;

use crate::failure::Failure;
use crate::meeting::Meeting;
use crate::meeting_folder::{Facts, MeetingFolder};
use crate::meeting_log::MeetingLog;
use crate::no_return::NoReturn;
use crate::server::Server;
use crate::setup::Setup;

const GOODBYE_LIMIT: Duration = Duration::from_secs(5);

pub struct Options {
    pub speed: f64,
    pub data: PathBuf,
    pub port: u16,
}

pub async fn start(setup_file: &Path, options: Options) -> Result<(), Failure> {
    let Options { speed, data, port } = options;
    let setup = Setup::load(setup_file)?;
    let server = listen(port).await?;
    let facts = Facts::of_a_new_meeting(&setup, speed);
    let folder = MeetingFolder::create(&data, setup_file, &facts)?;
    let mut meeting = Meeting::new(setup, folder.clone(), facts)?;
    if let Err(failure) = meeting.start().await {
        folder.remove()?;
        return Err(failure);
    }
    announce(&folder, &server)?;
    run(meeting, server).await
}

pub async fn return_to(meeting_id: &str, data: &Path, port: u16) -> Result<(), Failure> {
    let folder = MeetingFolder::find(data, meeting_id)?;
    let log = MeetingLog::reopen(folder.log_file())?;
    let facts = folder.facts()?;
    if facts.ended {
        return Err(NoReturn::Ended.into());
    }
    let setup_folder = PathBuf::from(&facts.setup_folder);
    let setup = Setup::load_with_paths_from(setup_folder, &folder.setup_copy())?;
    let server = listen(port).await?;
    let mut meeting = Meeting::return_to(log, setup, folder.clone(), facts)?;
    meeting.start().await?;
    announce(&folder, &server)?;
    run(meeting, server).await
}

async fn listen(port: u16) -> Result<Server, Failure> {
    Server::listen(port)
        .await
        .map_err(|error| Failure::PortNotUsable { port, error })
}

fn announce(folder: &MeetingFolder, server: &Server) -> Result<(), Failure> {
    println!("Meeting ID: {}", folder.meeting_id);
    println!("Address: {}", server.address()?);
    Ok(())
}

async fn run(meeting: Meeting, server: Server) -> Result<(), Failure> {
    let (switch_off, switched_off) = oneshot::channel::<()>();
    let mut serving = pin!(server.serve(meeting.events(), async {
        let _ = switched_off.await;
    }));
    tokio::select! {
        result = meeting.run() => result?,
        result = &mut serving => return result.map_err(Failure::from),
    }
    drop(switch_off);
    let _ = timeout(GOODBYE_LIMIT, serving).await;
    Ok(())
}
