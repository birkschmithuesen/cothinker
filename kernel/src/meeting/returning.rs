use super::Meeting;
use super::node_run::NodeRun;
use crate::bookmark::Bookmark;
use crate::clock::Clock;
use crate::meeting_folder::{Facts, MeetingFolder, Progress};
use crate::meeting_log::Reopened;
use crate::no_return::NoReturn;
use crate::setup::Setup;

const NUMBERS_THAT_MAY_BE_LOST: u64 = 1000;

impl Meeting {
    pub fn return_to(
        Reopened { log, last_time }: Reopened,
        setup: Setup,
        folder: MeetingFolder,
        facts: Facts,
    ) -> Result<Self, NoReturn> {
        let mut last_time = last_time.max(facts.time);
        let speed = facts.speed;
        let mut meeting = Self::with_log(log, setup, folder, facts);
        meeting.continued = true;
        for (id, node) in &mut meeting.nodes {
            node.last_output = meeting.log.last_output_of(id) + NUMBERS_THAT_MAY_BE_LOST;
            if let Some(progress) = meeting.folder.progress_of(id)? {
                last_time = last_time.max(progress.time);
                node.go_on_from(progress);
            }
        }
        meeting.clock = Clock::standing_at(last_time, speed);
        let last_read = meeting.nodes.values().map(NodeRun::last_read).max();
        meeting
            .log
            .jump_ahead_of(last_read.unwrap_or(0), NUMBERS_THAT_MAY_BE_LOST);
        Ok(meeting)
    }
}

impl NodeRun {
    fn go_on_from(&mut self, progress: Progress) {
        for (input, saved) in progress.bookmarks.into_owned() {
            if let Some(bookmark) = self.bookmarks.get_mut(&input) {
                *bookmark = saved;
            }
        }
        self.state = progress.state.into_owned();
    }

    fn last_read(&self) -> u64 {
        self.bookmarks
            .values()
            .map(Bookmark::position)
            .max()
            .unwrap_or(0)
    }
}
