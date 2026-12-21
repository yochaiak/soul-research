//! Exact singleton classification for bounded transportation receipts.

use std::collections::{HashSet, VecDeque};

mod directed;

type Result<T> = std::result::Result<T, &'static str>;
const NONE: usize = usize::MAX;

#[derive(Clone, Copy, Debug)]
pub struct Cell {
    pub row: usize,
    pub col: usize,
    pub lower: u64,
    pub upper: u64,
}

fn support(cells: &[Cell], vertices: usize) -> Result<Vec<i8>> {
    let mut roles = vec![0; vertices];
    let mut seen = HashSet::with_capacity(cells.len());
    for &Cell {
        row,
        col,
        lower,
        upper,
    } in cells
    {
        if row >= vertices || col >= vertices || row == col || lower > upper {
            return Err("invalid endpoints or bounds");
        }
        if roles[row] == -1 || roles[col] == 1 || !seen.insert((row, col)) {
            return Err("support must be simple and consistently oriented");
        }
        roles[row] = 1;
        roles[col] = -1;
    }
    Ok(roles)
}

#[derive(Clone, Copy)]
struct FlowArc {
    to: usize,
    reverse: usize,
    capacity: u128,
}

fn add_flow_arc(arcs: &mut [Vec<FlowArc>], from: usize, to: usize, capacity: u128) -> usize {
    let forward = arcs[from].len();
    let reverse = arcs[to].len();
    arcs[from].push(FlowArc {
        to,
        reverse,
        capacity,
    });
    arcs[to].push(FlowArc {
        to: from,
        reverse: forward,
        capacity: 0,
    });
    forward
}

fn blocking_flow(arcs: &mut [Vec<FlowArc>], source: usize, sink: usize, required: u128) -> u128 {
    let mut sent = 0;
    let mut levels = vec![NONE; arcs.len()];
    let mut cursor = vec![0; arcs.len()];
    let mut pending = VecDeque::new();
    let mut path = Vec::<(usize, usize)>::new();
    while sent < required {
        levels.fill(NONE);
        levels[source] = 0;
        pending.push_back(source);
        while let Some(vertex) = pending.pop_front() {
            if levels[sink] != NONE && levels[vertex] >= levels[sink] {
                break;
            }
            for arc in &arcs[vertex] {
                if arc.capacity > 0 && levels[arc.to] == NONE {
                    levels[arc.to] = levels[vertex] + 1;
                    pending.push_back(arc.to);
                }
            }
        }
        pending.clear();
        if levels[sink] == NONE {
            break;
        }
        cursor.fill(0);

        while sent < required {
            let mut current = source;
            while current != sink {
                let outgoing = &arcs[current];
                while cursor[current] < outgoing.len() {
                    let edge = outgoing[cursor[current]];
                    if edge.capacity > 0 && levels[edge.to] == levels[current] + 1 {
                        break;
                    }
                    cursor[current] += 1;
                }
                if cursor[current] < outgoing.len() {
                    path.push((current, cursor[current]));
                    current = outgoing[cursor[current]].to;
                } else if let Some((parent, _)) = path.pop() {
                    levels[current] = NONE;
                    current = parent;
                    cursor[current] += 1;
                } else {
                    break;
                }
            }
            if current != sink {
                break;
            }
            let amount = path
                .iter()
                .map(|&(v, edge)| arcs[v][edge].capacity)
                .fold(required - sent, u128::min);
            for (v, edge) in path.drain(..) {
                let arc = arcs[v][edge];
                arcs[v][edge].capacity -= amount;
                arcs[arc.to][arc.reverse].capacity += amount;
            }
            sent += amount;
        }
    }
    sent
}

/// Compute an integral witness from support, bounds and signed margins alone.
pub fn feasible_anchor(cells: &[Cell], margins: &[i128]) -> Result<Vec<u64>> {
    let roles = support(cells, margins.len())?;
    let mut balances = margins.to_vec();
    for &Cell {
        row, col, lower, ..
    } in cells
    {
        balances[row] = balances[row]
            .checked_sub(lower.into())
            .ok_or("margin overflow")?;
        balances[col] = balances[col]
            .checked_add(lower.into())
            .ok_or("margin overflow")?;
    }
    if roles.iter().zip(&balances).any(|(&role, &amount)| {
        (role == 0 && amount != 0) || (role == 1 && amount < 0) || (role == -1 && amount > 0)
    }) {
        return Err("lower bounds or isolates contradict margins");
    }
    let source = margins.len();
    let sink = source + 1;
    let mut arcs = vec![Vec::new(); sink + 1];
    let slots: Vec<_> = cells
        .iter()
        .map(|cell| {
            (cell.upper > cell.lower).then(|| {
                add_flow_arc(
                    &mut arcs,
                    cell.row,
                    cell.col,
                    (cell.upper - cell.lower).into(),
                )
            })
        })
        .collect();
    let mut supply = 0u128;
    let mut demand = 0u128;
    for (vertex, &amount) in balances.iter().enumerate() {
        if amount > 0 {
            let amount = amount as u128;
            supply = supply.checked_add(amount).ok_or("total supply overflow")?;
            add_flow_arc(&mut arcs, source, vertex, amount);
        } else if amount < 0 {
            let amount = amount.unsigned_abs();
            demand = demand.checked_add(amount).ok_or("total demand overflow")?;
            add_flow_arc(&mut arcs, vertex, sink, amount);
        }
    }
    if supply != demand || blocking_flow(&mut arcs, source, sink, supply) != supply {
        return Err("no feasible ledger under current margins and bounds");
    }
    Ok(cells
        .iter()
        .zip(slots)
        .map(|(cell, slot)| {
            slot.map_or(cell.lower, |slot| {
                // A forward residual never exceeds its original u64 cell capacity.
                cell.upper - arcs[cell.row][slot].capacity as u64
            })
        })
        .collect())
}

#[derive(Clone, Copy, Default)]
struct Arc {
    to: usize,
    id: usize,
}

struct Csr {
    offsets: Vec<usize>,
    arcs: Vec<Arc>,
}

impl Csr {
    fn new(vertices: usize, directed: impl Clone + Iterator<Item = (usize, Arc)>) -> Self {
        let mut offsets = vec![0; vertices + 1];
        for (from, _) in directed.clone() {
            offsets[from + 1] += 1;
        }
        for v in 0..vertices {
            offsets[v + 1] += offsets[v];
        }
        let mut arcs = vec![Arc::default(); offsets[vertices]];
        let mut cursor = offsets[..vertices].to_vec();
        for (from, arc) in directed {
            arcs[cursor[from]] = arc;
            cursor[from] += 1;
        }
        Self { offsets, arcs }
    }

    fn vertices(&self) -> usize {
        self.offsets.len() - 1
    }

    fn neighbors(&self, v: usize) -> &[Arc] {
        &self.arcs[self.offsets[v]..self.offsets[v + 1]]
    }
}

/// A checked witness and its sparse residual graph. Cells remain in input order.
pub struct Residual<'a> {
    cells: &'a [Cell],
    activity: Vec<u8>,
    forward: Csr,
    reverse: Csr,
}

impl<'a> Residual<'a> {
    pub fn checked(cells: &'a [Cell], margins: &[i128], witness: &[u64]) -> Result<Self> {
        support(cells, margins.len())?;
        Self::from_transport(cells, margins, witness)
    }

    fn from_transport(cells: &'a [Cell], margins: &[i128], witness: &[u64]) -> Result<Self> {
        if cells.len() != witness.len() {
            return Err("witness count does not match support");
        }
        let mut observed = vec![0i128; margins.len()];
        let mut activity = Vec::with_capacity(cells.len());
        for (cell, &value) in cells.iter().zip(witness) {
            if !(cell.lower..=cell.upper).contains(&value) {
                return Err("witness violates bounds");
            }
            observed[cell.row] = observed[cell.row]
                .checked_add(value.into())
                .ok_or("margin overflow")?;
            observed[cell.col] = observed[cell.col]
                .checked_sub(value.into())
                .ok_or("margin overflow")?;
            activity.push(u8::from(value < cell.upper) | (u8::from(value > cell.lower) << 1));
        }
        if observed != margins {
            return Err("witness violates current margins");
        }
        let directions = cells
            .iter()
            .zip(activity.iter().copied())
            .enumerate()
            .flat_map(|(index, (cell, active))| {
                [
                    (active & 1 != 0).then_some((
                        cell.row,
                        Arc {
                            to: cell.col,
                            id: 2 * index,
                        },
                    )),
                    (active & 2 != 0).then_some((
                        cell.col,
                        Arc {
                            to: cell.row,
                            id: 2 * index + 1,
                        },
                    )),
                ]
                .into_iter()
                .flatten()
            });
        let reverse = Csr::new(
            margins.len(),
            directions.clone().map(|(from, arc)| {
                (
                    arc.to,
                    Arc {
                        to: from,
                        id: arc.id,
                    },
                )
            }),
        );
        let forward = Csr::new(margins.len(), directions);
        Ok(Self {
            cells,
            activity,
            forward,
            reverse,
        })
    }

    fn components(&self) -> (Vec<usize>, Vec<usize>) {
        let n = self.forward.vertices();
        let mut seen = vec![false; n];
        let mut order = Vec::with_capacity(n);
        let mut dfs = Frames::default();
        for start in 0..n {
            if !seen[start] {
                seen[start] = true;
                dfs.push(start, 0);
                while let Some((v, next)) = dfs.peek(&self.forward) {
                    if let Some(arc) = next {
                        if !seen[arc.to] {
                            seen[arc.to] = true;
                            dfs.push(arc.to, 0);
                        }
                    } else {
                        order.push(v);
                        dfs.pop();
                    }
                }
            }
        }
        let mut labels = vec![NONE; n];
        let mut roots = Vec::new();
        let mut stack = Vec::new();
        for start in order.into_iter().rev() {
            if labels[start] == NONE {
                let label = roots.len();
                roots.push(start);
                labels[start] = label;
                stack.push(start);
                while let Some(v) = stack.pop() {
                    for arc in self.reverse.neighbors(v) {
                        if labels[arc.to] == NONE {
                            labels[arc.to] = label;
                            stack.push(arc.to);
                        }
                    }
                }
            }
        }
        (labels, roots)
    }

    /// Fixed cell mask using one SCC pass and one undirected bridge pass.
    pub fn batch_mask(&self) -> Vec<bool> {
        let (labels, _) = self.components();
        let undirected = Csr::new(
            self.forward.vertices(),
            self.cells
                .iter()
                .zip(self.activity.iter().copied())
                .enumerate()
                .filter(|(_, (cell, active))| *active != 0 && labels[cell.row] == labels[cell.col])
                .flat_map(|(id, (cell, _))| {
                    [
                        (cell.row, Arc { to: cell.col, id }),
                        (cell.col, Arc { to: cell.row, id }),
                    ]
                }),
        );
        let mut seen = vec![NONE; undirected.vertices()];
        let mut low = vec![0; undirected.vertices()];
        let mut clock = 0;
        let mut bridges = vec![false; self.cells.len()];
        let mut dfs = Frames::default();
        for start in 0..undirected.vertices() {
            if seen[start] != NONE || undirected.neighbors(start).is_empty() {
                continue;
            }
            seen[start] = clock;
            low[start] = clock;
            clock += 1;
            dfs.push(start, NONE);
            while let Some((v, next)) = dfs.peek(&undirected) {
                let parent_edge = dfs.0.last().expect("active frame").edge;
                if let Some(arc) = next {
                    if arc.id == parent_edge {
                        continue;
                    }
                    if seen[arc.to] == NONE {
                        seen[arc.to] = clock;
                        low[arc.to] = clock;
                        clock += 1;
                        dfs.push(arc.to, arc.id);
                    } else {
                        low[v] = low[v].min(seen[arc.to]);
                    }
                } else {
                    dfs.pop();
                    if let Some(parent) = dfs.0.last() {
                        low[parent.vertex] = low[parent.vertex].min(low[v]);
                        if low[v] > seen[parent.vertex] {
                            bridges[parent_edge] = true;
                        }
                    }
                }
            }
        }
        self.compose_mask(&labels, |id| bridges[id])
    }

    fn compose_mask(
        &self,
        labels: &[usize],
        mut is_bridge: impl FnMut(usize) -> bool,
    ) -> Vec<bool> {
        self.cells
            .iter()
            .zip(&self.activity)
            .enumerate()
            .map(|(id, (cell, &active))| {
                active == 0
                    || labels[cell.row] != labels[cell.col]
                    || (active == 3 && is_bridge(id))
            })
            .collect()
    }
}

#[derive(Default)]
struct Frames(Vec<Frame>);

struct Frame {
    vertex: usize,
    edge: usize,
    next: usize,
}

impl Frames {
    fn push(&mut self, vertex: usize, edge: usize) {
        self.0.push(Frame {
            vertex,
            edge,
            next: 0,
        });
    }

    fn pop(&mut self) {
        self.0.pop();
    }

    fn peek(&mut self, graph: &Csr) -> Option<(usize, Option<Arc>)> {
        let frame = self.0.last_mut()?;
        let arc = graph.neighbors(frame.vertex).get(frame.next).copied();
        frame.next += usize::from(arc.is_some());
        Some((frame.vertex, arc))
    }
}

#[derive(Clone, Copy, Debug)]
pub enum Method {
    Batch,
    Directed,
}

/// Run both receipt acquisition and exact classification with one support check.
pub fn solve_and_mask(cells: &[Cell], margins: &[i128], method: Method) -> Result<Vec<bool>> {
    let witness = feasible_anchor(cells, margins)?;
    let residual = Residual::from_transport(cells, margins, &witness)?;
    Ok(match method {
        Method::Batch => residual.batch_mask(),
        Method::Directed => residual.directed_mask(),
    })
}

#[cfg(test)]
mod tests;
