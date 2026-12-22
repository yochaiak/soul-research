use std::{
    alloc::{GlobalAlloc, Layout, System},
    hint::black_box,
    sync::atomic::{AtomicUsize, Ordering},
    time::Instant,
};

mod operator;
use operator::{Cell, Program, Refusal};
include!("tables.rs");

struct CountAlloc;
static ALLOCATIONS: AtomicUsize = AtomicUsize::new(0);
// The probe forwards the original layout and pointer unmodified to System.
unsafe impl GlobalAlloc for CountAlloc {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        ALLOCATIONS.fetch_add(1, Ordering::Relaxed);
        unsafe { System.alloc(layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        ALLOCATIONS.fetch_add(1, Ordering::Relaxed);
        unsafe { System.realloc(ptr, layout, size) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static ALLOCATOR: CountAlloc = CountAlloc;

#[derive(Clone, Copy)]
struct Case {
    scope: u64,
    x: i64,
    expected: Result<i64, Refusal>,
}

fn parse(path: &str) -> Vec<Vec<Case>> {
    let mut cases = vec![vec![]; PROGRAMS.len()];
    for line in std::fs::read_to_string(path).unwrap().lines() {
        let mut words = line.split_whitespace();
        let i: usize = words.next().unwrap().parse().unwrap();
        let scope = words.next().unwrap().parse().unwrap();
        let x = words.next().unwrap().parse().unwrap();
        let expected = match words.next().unwrap() {
            "scope" => Err(Refusal::Scope),
            "grid" => Err(Refusal::Grid),
            "domain" => Err(Refusal::Domain),
            "nonintegral" => Err(Refusal::NonIntegral),
            "overflow" => Err(Refusal::Overflow),
            integer => Ok(integer.parse().unwrap()),
        };
        assert!(words.next().is_none());
        cases[i].push(Case { scope, x, expected });
    }
    cases
}

fn main() {
    let arg = std::env::args().nth(1).expect("fixture path");
    let cases = parse(&arg);
    print!("{{\"cellBytes\":{},\"programHeaderBytes\":{},\"programs\":[",
        std::mem::size_of::<Cell>(), std::mem::size_of::<Program>());
    for (i,(program, rows)) in PROGRAMS.iter().zip(cases.iter()).enumerate() {
        let before_allocations = ALLOCATIONS.load(Ordering::Relaxed);
        let mut accepted = 0;
        let mut refusals = [0; 6];
        let mut timings = [0u64; 9];
        for case in rows {
            let actual = program.evaluate(case.scope, case.x);
            assert_eq!(actual, case.expected, "program {i} at {}", case.x);
            match actual {
                Ok(_) => accepted += 1,
                Err(kind) => refusals[kind as usize] += 1,
            }
        }
        let repetitions = (120_000 / rows.len()).max(1);
        for time in &mut timings {
            let started = Instant::now();
            for _ in 0..repetitions {
                for case in rows {
                    let program = black_box(program);
                    let _ = black_box(program.evaluate(black_box(case.scope), black_box(case.x)));
                }
            }
            *time = started.elapsed().as_nanos() as u64;
        }
        let allocation_calls = ALLOCATIONS.load(Ordering::Relaxed) - before_allocations;
        assert_eq!(allocation_calls, 0);
        timings.sort_unstable();
        let timed = rows.len() * repetitions;
        print!("{}{{\"heldCalls\":{},\"acceptedExactOutputs\":{},\"scopeRefusals\":{},\"gridRefusals\":{},\"domainRefusals\":{},\"nonintegralRefusals\":{},\"overflowRefusals\":{},\"operatorBytes\":{},\"timedCallsPerRound\":{},\"warmNanosecondsPerCall\":{:.2},\"operatorHeapAllocations\":{}}}",
            if i == 0 { "" } else { "," }, rows.len(), accepted, refusals[1], refusals[2],
            refusals[3], refusals[4], refusals[5],
            std::mem::size_of::<Program>() + std::mem::size_of_val(program.cells),
            timed, timings[timings.len()/2] as f64 / timed as f64,
            allocation_calls);
    }
    println!("]}}");
}
