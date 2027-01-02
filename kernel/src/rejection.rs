use thiserror::Error;

use crate::types::Mismatch;

#[derive(Debug, Error)]
pub enum Rejection {
    #[error("the number {number} does not go up, the last one was {last}")]
    NumberDoesNotGoUp { number: u64, last: u64 },
    #[error("the plugin has no output {0}")]
    UnknownOutput(String),
    #[error("output {output}{mismatch}")]
    OutputDoesNotFit { output: String, mismatch: Mismatch },
    #[error("state{0}")]
    StateDoesNotFit(Mismatch),
    #[error("state{mismatch}, so input {input} is not done with entry {entry}")]
    DoneWithMismatchingState {
        mismatch: Mismatch,
        input: String,
        entry: u64,
    },
}
