const DELAYS: [f64; 3] = [0.0, 5.0, 30.0];
const RUNS_WELL_AFTER: f64 = 60.0;

#[derive(Default)]
pub struct Restarts {
    used: usize,
    ready_since: Option<f64>,
}

impl Restarts {
    pub fn ready(&mut self, time: f64) {
        self.ready_since = Some(time);
    }

    pub fn delay_after_crash(&mut self, time: f64) -> Option<f64> {
        if self
            .ready_since
            .take()
            .is_some_and(|since| time - since >= RUNS_WELL_AFTER)
        {
            self.used = 0;
        }
        let delay = DELAYS.get(self.used).copied();
        self.used += 1;
        delay
    }
}
