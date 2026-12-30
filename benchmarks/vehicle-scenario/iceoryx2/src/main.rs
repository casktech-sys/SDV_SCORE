// Vehicle scenario, iceoryx2 side. The LoLa side (../lola) has the same roles, arguments,
// payload layout and record format, so run_scenario.sh and analyze.py treat both alike.
//
//   scenario-iceoryx2 pub  <topic> <seconds> <epoch> <record_file>
//   scenario-iceoryx2 sub  <topic>[,<topic>...] <seconds> <hold_ms> <record_file_prefix>
//   scenario-iceoryx2 burn <seconds>      busy loop on one core (CPU load)
//   scenario-iceoryx2 now                 CLOCK_MONOTONIC in ns
//
// Payload: u64 words. [0] = sequence number, [1] = send time, the first word of every other
// cache line = sequence number, which the subscriber checks.
use core::time::Duration;
use iceoryx2::prelude::*;
use std::error::Error;
use std::fs::OpenOptions;
use std::os::fd::AsRawFd;

type Res<T> = Result<T, Box<dyn Error>>;

struct Topic {
    name: &'static str,
    words: usize,
    period_ns: u64,
    burst: u64,
    depth: usize, // newest samples a subscriber can still read after a delay
}

// Keep in sync with ../lola/scenario_lola.cpp and ../analyze.py
const TOPICS: [Topic; 4] = [
    Topic { name: "camera", words: 4 * 1024 * 1024 / 8, period_ns: 33_333_333, burst: 1, depth: 3 },
    Topic { name: "radar", words: 64 * 1024 / 8, period_ns: 50_000_000, burst: 1, depth: 3 },
    Topic { name: "state", words: 256 / 8, period_ns: 1_000_000, burst: 1, depth: 64 },
    Topic { name: "diag", words: 1024 / 8, period_ns: 100_000_000, burst: 16, depth: 32 },
];
const WORDS_PER_LINE: usize = 8;
const MAX_SUBSCRIBERS: usize = 8;

fn topic(name: &str) -> Res<&'static Topic> {
    TOPICS.iter().find(|t| t.name == name).ok_or_else(|| format!("unknown topic {name}").into())
}

fn now_ns() -> u64 {
    let mut t = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut t) };
    t.tv_sec as u64 * 1_000_000_000 + t.tv_nsec as u64
}

fn sleep_until(ns: u64) {
    let t = libc::timespec {
        tv_sec: (ns / 1_000_000_000) as _,
        tv_nsec: (ns % 1_000_000_000) as _,
    };
    unsafe { libc::clock_nanosleep(libc::CLOCK_MONOTONIC, libc::TIMER_ABSTIME, &t, core::ptr::null_mut()) };
}

// Records of 4 u64 {seq, t_send, t_done, status} in a mapped file: no system call per record, and
// the data survives when the process is killed. seq is stored + 1, so 0 marks unused records.
struct Recorder {
    data: *mut [u64; 4],
    capacity: usize,
    used: usize,
}

impl Recorder {
    fn new(path: &str, topic: &Topic, seconds: u64) -> Res<Self> {
        let expected = seconds * 1_000_000_000 / topic.period_ns * topic.burst;
        let capacity = expected as usize * 2 + 1000;
        let bytes = capacity * core::mem::size_of::<[u64; 4]>();
        let file = OpenOptions::new().read(true).write(true).create(true).truncate(true).open(path)?;
        file.set_len(bytes as u64)?;
        let data = unsafe {
            libc::mmap(
                core::ptr::null_mut(),
                bytes,
                libc::PROT_READ | libc::PROT_WRITE,
                libc::MAP_SHARED | libc::MAP_POPULATE,
                file.as_raw_fd(),
                0,
            )
        };
        if data == libc::MAP_FAILED {
            return Err(std::io::Error::last_os_error().into());
        }
        Ok(Self { data: data.cast(), capacity, used: 0 })
    }

    fn add(&mut self, seq: u64, t_send: u64, t_done: u64, status: u64) {
        if self.used < self.capacity {
            unsafe { self.data.add(self.used).write([seq + 1, t_send, t_done, status]) };
            self.used += 1;
        }
    }
}

// A killed process cannot release its shared resources; iceoryx2 leaves that to the next one.
fn remove_dead_nodes() -> Res<()> {
    Node::<ipc::Service>::list(Config::global_config(), |state| {
        if let NodeState::<ipc::Service>::Dead(view) = state {
            if let Err(e) = view.remove_stale_resources() {
                eprintln!("could not clean up a dead node: {e:?}");
            }
        }
        CallbackProgression::Continue
    })?;
    Ok(())
}

macro_rules! data_service {
    ($node:expr, $topic:expr) => {
        $node
            .service_builder(&format!("scenario/{}", $topic.name).as_str().try_into()?)
            .publish_subscribe::<[u64]>()
            .enable_safe_overflow(true)
            .history_size(0)
            .subscriber_max_buffer_size($topic.depth)
            .subscriber_max_borrowed_samples(1)
            .max_publishers(2)
            .max_subscribers(MAX_SUBSCRIBERS)
            .open_or_create()?
    };
}

macro_rules! event_service {
    ($node:expr, $topic:expr) => {
        $node
            .service_builder(&format!("scenario/{}/new", $topic.name).as_str().try_into()?)
            .event()
            .max_notifiers(2)
            .max_listeners(MAX_SUBSCRIBERS)
            .open_or_create()?
    };
}

fn publish(topic: &Topic, seconds: u64, epoch: u64, path: &str) -> Res<()> {
    let mut records = Recorder::new(path, topic, seconds)?;
    let node = NodeBuilder::new().create::<ipc::Service>()?;
    let service = data_service!(node, topic);
    let events = event_service!(node, topic);
    let publisher = service
        .publisher_builder()
        .initial_max_slice_len(topic.words)
        .unable_to_deliver_strategy(UnableToDeliverStrategy::DiscardSample)
        .create()?;
    let notifier = events.notifier_builder().create()?;

    let mut seq = epoch << 32;
    let start = now_ns();
    let end = start + seconds * 1_000_000_000;
    let mut next = start;
    while next < end {
        sleep_until(next);
        for _ in 0..topic.burst {
            let status = match publisher.loan_slice_uninit(topic.words) {
                Ok(mut sample) => {
                    let payload = sample.payload_mut();
                    for word in payload.iter_mut() {
                        word.write(seq);
                    }
                    let t_send = now_ns();
                    payload[1].write(t_send);
                    let sample = unsafe { sample.assume_init() };
                    let ok = sample.send().is_ok();
                    let notified = notifier.notify().is_ok();
                    records.add(seq, t_send, now_ns(), if !ok { 2 } else if !notified { 3 } else { 0 });
                    None
                }
                Err(_) => Some(1),
            };
            if let Some(status) = status {
                let t = now_ns();
                records.add(seq, t, t, status);
            }
            seq += 1;
        }
        next += topic.period_ns;
    }
    Ok(())
}

fn subscribe(topic: &Topic, seconds: u64, hold: Duration, path: &str) -> Res<()> {
    let mut records = Recorder::new(path, topic, seconds)?;
    let node = NodeBuilder::new().create::<ipc::Service>()?;
    let service = data_service!(node, topic);
    let events = event_service!(node, topic);
    let subscriber = service.subscriber_builder().buffer_size(topic.depth).create()?;
    let listener = events.listener_builder().create()?;

    let end = now_ns() + seconds * 1_000_000_000;
    while now_ns() < end {
        // the timeout only lets the loop see the end of the run
        listener.timed_wait_all(|_| {}, Duration::from_millis(100))?;
        while let Some(sample) = subscriber.receive()? {
            let t_recv = now_ns();
            let words = sample.payload();
            let seq = words[0];
            let intact = words.iter().skip(WORDS_PER_LINE).step_by(WORDS_PER_LINE).all(|w| *w == seq);
            records.add(seq, words[1], t_recv, u64::from(!intact));
            if !hold.is_zero() {
                std::thread::sleep(hold);
            }
            if t_recv >= end {
                break;
            }
        }
    }
    Ok(())
}

fn main() -> Res<()> {
    // failures are in the records; writing warnings would disturb the timing
    set_log_level(LogLevel::Error);
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args[..] {
        ["pub", name, seconds, epoch, path] => {
            remove_dead_nodes()?;
            publish(topic(name)?, seconds.parse()?, epoch.parse()?, path)
        }
        ["sub", names, seconds, hold_ms, prefix] => {
            remove_dead_nodes()?;
            let seconds = seconds.parse()?;
            let hold = Duration::from_millis(hold_ms.parse()?);
            let mut threads = Vec::new();
            for name in names.split(',') {
                let topic = topic(name)?;
                let path = format!("{prefix}.{name}.rec");
                threads.push(std::thread::spawn(move || {
                    subscribe(topic, seconds, hold, &path).map_err(|e| format!("{}: {e}", topic.name))
                }));
            }
            for thread in threads {
                thread.join().map_err(|_| "subscriber thread panicked")??;
            }
            Ok(())
        }
        ["burn", seconds] => {
            let end = now_ns() + seconds.parse::<u64>()? * 1_000_000_000;
            let mut x = 1u64;
            while now_ns() < end {
                for _ in 0..100_000 {
                    x = core::hint::black_box(x.wrapping_mul(6364136223846793005).wrapping_add(1));
                }
            }
            Ok(())
        }
        ["now"] => {
            println!("{}", now_ns());
            Ok(())
        }
        _ => Err("usage: see the comment at the top of main.rs".into()),
    }
}
