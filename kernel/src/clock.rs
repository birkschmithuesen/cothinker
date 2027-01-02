use std::future;
use std::time::Duration;

use tokio::time::{Instant, sleep_until};

pub struct Clock {
    speed: f64,
    stood_at: f64,
    started: Option<Instant>,
    last_tick: f64,
}

impl Clock {
    #[must_use]
    pub fn standing_at(time: f64, speed: f64) -> Self {
        Self {
            speed,
            stood_at: time,
            started: None,
            last_tick: time,
        }
    }

    pub fn start(&mut self) {
        self.started = Some(Instant::now());
    }

    #[must_use]
    pub fn now(&self) -> f64 {
        let run = self
            .started
            .map_or(0.0, |started| started.elapsed().as_secs_f64() * self.speed);
        let seconds = self.stood_at + run;
        (seconds * 1000.0).round() / 1000.0
    }

    #[must_use]
    pub fn real_duration(&self, seconds: f64) -> Duration {
        Duration::from_secs_f64(seconds / self.speed)
    }

    pub async fn next_second(&mut self) -> f64 {
        let Some(started) = self.started else {
            return future::pending().await;
        };
        let due = self.last_tick.floor() + 1.0;
        sleep_until(started + self.real_duration(due - self.stood_at)).await;
        self.last_tick = self.now().max(due);
        self.last_tick
    }
}
