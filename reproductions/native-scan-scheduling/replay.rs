//! Replay the exact prior and candidate schedulers with identical file checks.
use std::env;
use std::fs::{self, OpenOptions};
use std::io;
use std::os::macos::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::time::Instant;

const SCAN_BATCH: usize = 256;
const INVALID: &str = "invalid";
const UNAVAILABLE: &str = "unavailable";
const O_NOFOLLOW_ANY: i32 = 0x20000000;
type Result<T> = std::result::Result<T, &'static str>;

#[derive(Debug, Eq, PartialEq)]
struct FileStamp {
    id: (u64, u64),
    bytes: u64,
    times: [i64; 6],
}

include!("scheduler_reference.rs");
include!("scheduler_pool.rs");

fn gather(dir: &Path, files: &mut Vec<PathBuf>) -> io::Result<()> {
    for entry in fs::read_dir(dir)? {
        let entry = entry?;
        let kind = entry.file_type()?;
        let path = entry.path();
        if kind.is_dir() {
            gather(&path, files)?;
        } else if kind.is_file() && path.extension().is_some_and(|e| e == "pdf" || e == "xml") {
            files.push(path);
        }
    }
    Ok(())
}

fn observed(path: &Path) -> Result<FileStamp> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(O_NOFOLLOW_ANY)
        .open(path)
        .map_err(|_| "open failed")?;
    let md = file.metadata().map_err(|_| "metadata failed")?;
    if !md.is_file() {
        return Err("not a file");
    }
    Ok(FileStamp {
        id: (md.st_dev() as u64, md.st_ino() as u64),
        bytes: md.len(),
        times: [
            md.st_birthtime(),
            md.st_birthtime_nsec(),
            md.st_mtime(),
            md.st_mtime_nsec(),
            md.st_ctime(),
            md.st_ctime_nsec(),
        ],
    })
}

fn schedule_only(path: &Path) -> Result<FileStamp> {
    let ordinal = path
        .file_name()
        .and_then(|s| s.to_str())
        .and_then(|s| s.parse::<u64>().ok())
        .ok_or("bad ordinal")?;
    Ok(FileStamp {
        id: (0, ordinal),
        bytes: 0,
        times: [0; 6],
    })
}

fn run(
    paths: &[PathBuf],
    lanes: usize,
    pooled: bool,
    read: fn(&Path) -> Result<FileStamp>,
) -> (u128, Vec<FileStamp>) {
    let start = Instant::now();
    let mut output = Vec::with_capacity(paths.len());
    let mut commit = |stamp| {
        output.push(stamp);
        Ok(())
    };
    let result = if pooled {
        visit_file_batches(paths, lanes, &read, &mut commit)
    } else {
        visit_original(paths, lanes, &read, &mut commit)
    };
    let elapsed = start.elapsed().as_nanos();
    result.expect("scan succeeds");
    (elapsed, output)
}

fn controls() {
    let paths: Vec<_> = (0..(3 * SCAN_BATCH * 2 + 33))
        .map(|i| PathBuf::from(i.to_string()))
        .collect();
    let one = run(&paths, 3, false, schedule_only).1;
    assert_eq!(one, run(&paths, 3, true, schedule_only).1);
    assert_eq!(
        one.iter().map(|s| s.id.1).collect::<Vec<_>>(),
        (0..paths.len() as u64).collect::<Vec<_>>()
    );
    let read = |path: &Path| {
        let item = schedule_only(path)?;
        if item.id.1 == 929 {
            Err("read refused")
        } else {
            Ok(item)
        }
    };
    let mut old = Vec::new();
    let mut new = Vec::new();
    assert_eq!(
        visit_original(&paths, 3, &read, &mut |s| {
            old.push(s);
            Ok(())
        }),
        Err("read refused")
    );
    assert_eq!(
        visit_file_batches(&paths, 3, &read, &mut |s| {
            new.push(s);
            Ok(())
        }),
        Err("read refused")
    );
    assert_eq!(old, new);
    let mut old = 0;
    let mut new = 0;
    assert_eq!(
        visit_original(&paths, 3, &schedule_only, &mut |_| {
            old += 1;
            if old == 925 {
                Err("commit refused")
            } else {
                Ok(())
            }
        }),
        Err("commit refused")
    );
    assert_eq!(
        visit_file_batches(&paths, 3, &schedule_only, &mut |_| {
            new += 1;
            if new == 925 {
                Err("commit refused")
            } else {
                Ok(())
            }
        }),
        Err("commit refused")
    );
    assert_eq!(old, new);
}

fn main() -> io::Result<()> {
    controls();
    let args: Vec<_> = env::args().collect();
    if args.get(1).map(String::as_str) == Some("--verify") {
        println!("Exact sorted commits, short tails, and read/commit error prefixes agree.");
        return Ok(());
    }
    let root = PathBuf::from(args.get(1).expect("public PMC corpus directory"));
    let trials: usize = args.get(2).map(|s| s.parse().unwrap()).unwrap_or(12);
    let mut corpus = Vec::new();
    gather(&root, &mut corpus)?;
    corpus.sort_unstable();
    assert!(corpus.len() >= 8192);
    let synthetic: Vec<_> = (0..corpus.len())
        .map(|i| PathBuf::from(i.to_string()))
        .collect();
    println!("path,documents,lanes,trial,pool_first,original_ns,pool_ns");
    let workloads: [(&str, &[PathBuf], fn(&Path) -> Result<FileStamp>); 2] = [
        ("descriptors", &corpus, observed),
        ("scheduling", &synthetic, schedule_only),
    ];
    for (tag, input, read) in workloads {
        for size in [256, 1024, 8192, corpus.len()] {
            let scope = &input[..size];
            for lanes in [3, 4] {
                let expected = run(scope, lanes, false, read).1;
                for trial in 0..trials {
                    let first_pool = (trial + lanes + size) % 2 == 0;
                    let (first_time, first) = run(scope, lanes, first_pool, read);
                    let (second_time, second) = run(scope, lanes, !first_pool, read);
                    assert_eq!(first, expected);
                    assert_eq!(second, expected);
                    let (old, new) = if first_pool {
                        (second_time, first_time)
                    } else {
                        (first_time, second_time)
                    };
                    println!("{tag},{size},{lanes},{trial},{first_pool},{old},{new}");
                }
            }
        }
    }
    Ok(())
}
