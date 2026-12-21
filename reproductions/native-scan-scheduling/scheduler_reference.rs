fn visit_original(
    paths: &[PathBuf],
    lanes: usize,
    read: &(impl Fn(&Path) -> Result<FileStamp> + Sync),
    commit: &mut impl FnMut(FileStamp) -> Result<()>,
) -> Result<()> {
    for batch in paths.chunks(lanes * SCAN_BATCH) {
        if lanes == 1 || batch.len() < SCAN_BATCH {
            for path in batch {
                commit(read(path)?)?;
            }
            continue;
        }
        std::thread::scope(|scope| -> Result<()> {
            let mut parts = batch.chunks(batch.len().div_ceil(lanes));
            let first = parts.next().ok_or(INVALID)?;
            let mut pending = Vec::with_capacity(lanes - 1);
            for part in parts {
                let task = std::thread::Builder::new().spawn_scoped(scope, move || {
                    part.iter().map(|p| read(p)).collect::<Result<Vec<_>>>()
                });
                pending.push((part, task));
            }
            for path in first {
                commit(read(path)?)?;
            }
            for (part, task) in pending {
                if let Ok(handle) = task {
                    for stamp in handle.join().map_err(|_| UNAVAILABLE)?? {
                        commit(stamp)?;
                    }
                } else {
                    // Thread creation failed. Finish this slice synchronously.
                    for path in part {
                        commit(read(path)?)?;
                    }
                }
            }
            Ok(())
        })?;
    }
    Ok(())
}
