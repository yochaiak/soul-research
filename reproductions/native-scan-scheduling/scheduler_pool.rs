fn visit_file_batches(
    paths: &[PathBuf],
    lanes: usize,
    read: &(impl Fn(&Path) -> Result<FileStamp> + Sync),
    commit: &mut impl FnMut(FileStamp) -> Result<()>,
) -> Result<()> {
    use std::sync::mpsc::sync_channel;

    std::thread::scope(|scope| {
        let mut workers = Vec::with_capacity(lanes - 1);
        let mut children = Vec::with_capacity(lanes - 1);
        for _ in 1..lanes {
            let (assign, assigned) = sync_channel::<&[PathBuf]>(1);
            let (done, result) = sync_channel(1);
            let worker = std::thread::Builder::new().spawn_scoped(scope, move || {
                while let Ok(part) = assigned.recv() {
                    let answer = part.iter().map(|p| read(p)).collect::<Result<Vec<_>>>();
                    if done.send(answer).is_err() {
                        break;
                    }
                }
            });
            if let Ok(child) = worker {
                children.push(child);
                workers.push(Some((assign, result)));
            } else {
                workers.push(None);
            }
        }
        let scan = (|| {
            for batch in paths.chunks(lanes * SCAN_BATCH) {
                if batch.len() < SCAN_BATCH {
                    for path in batch {
                        commit(read(path)?)?;
                    }
                    continue;
                }
                let mut parts = batch.chunks(batch.len().div_ceil(lanes));
                let first = parts.next().ok_or(INVALID)?;
                for (part, worker) in parts.clone().zip(&workers) {
                    if let Some((assign, _)) = worker {
                        assign.send(part).map_err(|_| UNAVAILABLE)?;
                    }
                }
                for path in first {
                    commit(read(path)?)?;
                }
                for (part, worker) in parts.zip(&workers) {
                    if let Some((_, result)) = worker {
                        for stamp in result.recv().map_err(|_| UNAVAILABLE)?? {
                            commit(stamp)?;
                        }
                    } else {
                        // Thread creation failed. Finish this slice synchronously.
                        for path in part {
                            commit(read(path)?)?;
                        }
                    }
                }
            }
            Ok(())
        })();
        // Drop both channel ends before joining, including after a failed read or commit.
        drop(workers);
        let mut joined = Ok(());
        for child in children {
            if child.join().is_err() {
                joined = Err(UNAVAILABLE);
            }
        }
        scan.and(joined)
    })
}
