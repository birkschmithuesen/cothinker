use super::Meeting;
use crate::meeting_folder::StorageError;

impl Meeting {
    pub(super) fn cut_open_items_of(&mut self, node: &str) -> Result<(), StorageError> {
        for open in self.log.open_items(node) {
            let cut = self.log.cut(open, self.clock.now())?;
            self.send_on(cut);
        }
        Ok(())
    }
}
