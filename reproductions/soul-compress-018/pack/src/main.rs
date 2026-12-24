//! Write every variant of one table that the study compares.
//!
//!     tablepack INPUT NAME OUTDIR
//!
//! OUTDIR receives NAME.<variant> for each distinct payload, and NAME.json with
//! the rules, exceptions and times. A file that is no table gives only the JSON.
use std::fmt::Write as _;
use std::time::Instant;
use tablepack::{
    cell::Column,
    csv,
    find::Search,
    payload::{write, Layout},
    rule::{Rule, View},
    select::{verify, Selector},
};

fn text(value: &str) -> String {
    let mut out = String::from("\"");
    for c in value.chars() {
        match c {
            '"' | '\\' => out.extend(['\\', c]),
            c if (c as u32) < 32 => write!(out, "\\u{:04x}", c as u32).unwrap(),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let [input, name, folder] = &args[..] else {
        eprintln!("tablepack INPUT NAME OUTDIR");
        std::process::exit(2);
    };
    let data = std::fs::read(input).expect("input");
    let path = |suffix: &str| format!("{folder}/{name}.{suffix}");
    let start = Instant::now();
    let table = match csv::parse(&data) {
        Ok(table) if table.rows > 0 && table.width < u16::MAX as usize => table,
        other => {
            let reason = other.err().unwrap_or("empty".into());
            let record = format!("{{\"name\":{},\"refused\":{}}}\n", text(name), text(&reason));
            std::fs::write(path("json"), record).expect("record");
            return;
        }
    };
    let columns: Vec<Column> = (0..table.width).map(|j| Column::read(&data, &table, j)).collect();
    let view = View {
        data: &data,
        table: &table,
        columns: &columns,
    };
    let parsing = start.elapsed().as_secs_f64();

    let names: Vec<String> = data[..table.header]
        .split(|&b| b == view.delimiter())
        .map(|cell| String::from_utf8_lossy(cell).trim_matches('"').to_string())
        .collect();
    let names = if names.len() == table.width {
        names
    } else {
        (0..table.width).map(|j| format!("column {j}")).collect()
    };

    let start = Instant::now();
    let mut selector = Selector::new();
    let targets: Vec<usize> = (0..table.width)
        .filter(|&j| !columns[j].constant && selector.stored(&view, j) >= 64.0)
        .collect();
    let costing = start.elapsed().as_secs_f64();
    let search = Search::new(&view, targets);
    // Searches are slow, so their rules are kept beside the payloads.
    let found = |arm: &str, find: &dyn Fn() -> Vec<Rule>| -> (Vec<Rule>, f64) {
        let path = path(&format!("found-{arm}"));
        if let Ok(text) = std::fs::read_to_string(&path) {
            let mut lines = text.lines();
            let seconds = lines.next().and_then(|s| s.parse().ok()).expect("seconds");
            return (lines.map(|line| Rule::load(line).expect("rule")).collect(), seconds);
        }
        let start = Instant::now();
        let rules = find();
        let seconds = start.elapsed().as_secs_f64();
        let lines: Vec<String> = rules.iter().map(|rule| rule.save() + "\n").collect();
        std::fs::write(&path, format!("{seconds}\n{}", lines.concat())).expect("cache");
        (rules, seconds)
    };
    let costs: Vec<f64> = (0..table.width).map(|j| selector.stored(&view, j)).collect();
    let engine = found("engine", &|| search.engine());
    let simple = found("simple", &|| search.simple());
    let ransac = found("ransac", &|| search.ransac());
    let linear = found("linear", &|| search.linear(&|j| costs[j]));
    let mut choose = |parts: &[&(Vec<Rule>, f64)]| {
        let rules: Vec<Rule> = parts.iter().flat_map(|p| p.0.iter().cloned()).collect();
        let seconds: f64 = parts.iter().map(|p| p.1).sum();
        let start = Instant::now();
        let candidates = verify(&view, &rules);
        let chosen = selector.choose(&view, &candidates);
        (rules, chosen, seconds, start.elapsed().as_secs_f64())
    };
    let arms = [
        ("engine", choose(&[&engine])),
        ("simple", choose(&[&simple])),
        ("ransac", choose(&[&ransac])),
        ("simple+ransac", choose(&[&simple, &ransac])),
        ("simple+engine", choose(&[&simple, &engine])),
        ("all", choose(&[&simple, &ransac, &engine])),
        ("conventional", choose(&[&simple, &ransac, &linear])),
        ("engine-for-ransac", choose(&[&simple, &engine, &linear])),
        ("everything", choose(&[&simple, &ransac, &linear, &engine])),
    ];

    let mut record = format!(
        "{{\"name\":{},\"bytes\":{},\"rows\":{},\"columns\":{},\"numeric\":{},\"targets\":{},\"seconds\":{{\"parse\":{parsing:.4},\"cost\":{costing:.4}}},\"arms\":{{",
        text(name),
        data.len(),
        table.rows,
        table.width,
        search.inputs.len() + search.repeats.len(),
        search.targets.len(),
    );
    let mut written: Vec<(Vec<Rule>, String)> = Vec::new();
    let mut variants = String::new();
    let mut emit = |arm: &str, rules: Vec<Rule>| {
        for (layout, prefix) in [(Layout::Columns, "col"), (Layout::Rows, "row")] {
            let variant = format!("{prefix}-{arm}");
            let same = written.iter().find(|(r, v)| *r == rules && v.starts_with(prefix));
            let source = match same {
                Some((_, source)) => source.clone(),
                None => {
                    let refs: Vec<&Rule> = rules.iter().collect();
                    std::fs::write(path(&variant), write(&view, layout, &refs)).expect("payload");
                    written.push((rules.clone(), variant.clone()));
                    variant.clone()
                }
            };
            let comma = if variants.is_empty() { "" } else { "," };
            write!(variants, "{comma}{}:{}", text(&variant), text(&source)).unwrap();
        }
    };
    emit("none", Vec::new());
    for (k, (arm, (rules, chosen, found, chose))) in arms.iter().enumerate() {
        let comma = if k == 0 { "" } else { "," };
        write!(
            record,
            "{comma}{}:{{\"offered\":{},\"find\":{found:.4},\"choose\":{chose:.4},\"rules\":[",
            text(arm),
            rules.len()
        )
        .unwrap();
        for (k, (candidate, saved)) in chosen.iter().enumerate() {
            let comma = if k == 0 { "" } else { "," };
            write!(
                record,
                "{comma}{{\"rule\":{},\"exceptions\":{},\"saved\":{saved:.0}}}",
                text(&candidate.rule.describe(&names)),
                candidate.exceptions,
            )
            .unwrap();
        }
        record.push_str("]}");
        emit(arm, chosen.iter().map(|(c, _)| c.rule.clone()).collect());
    }
    writeln!(record, "}},\"variants\":{{{variants}}}}}").unwrap();
    std::fs::write(path("json"), record).expect("record");
}
