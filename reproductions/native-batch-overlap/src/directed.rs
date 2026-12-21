//! Directed strong bridges, using forward and reverse dominator trees.

use super::{Csr, Frames, Residual, NONE};

impl Residual<'_> {
    /// Conventional strong-bridge control. It shares the residual and SCC
    /// preprocessing with the undirected bridge method.
    pub fn directed_mask(&self) -> Vec<bool> {
        let (labels, roots) = self.components();
        let mut needed = vec![false; roots.len()];
        for (cell, &active) in self.cells.iter().zip(&self.activity) {
            if active == 3 {
                needed[labels[cell.row]] = true;
            }
        }

        let mut marked = vec![false; self.cells.len() * 2];
        let mut preorder = vec![0; labels.len()];
        for (edges, incoming) in [
            (&self.forward, &self.reverse),
            (&self.reverse, &self.forward),
        ] {
            preorder.fill(0);
            for (component, &root) in roots.iter().enumerate() {
                if needed[component] {
                    flow_bridges(edges, incoming, &labels, root, &mut preorder, &mut marked);
                }
            }
        }
        self.compose_mask(&labels, |id| marked[2 * id] && marked[2 * id + 1])
    }
}

fn evaluate(
    vertex: usize,
    semi: &[usize],
    ancestor: &mut [usize],
    label: &mut [usize],
    path: &mut Vec<usize>,
) -> usize {
    let mut cursor = vertex;
    while ancestor[ancestor[cursor]] != 0 {
        path.push(cursor);
        cursor = ancestor[cursor];
    }
    while let Some(child) = path.pop() {
        let parent = ancestor[child];
        if semi[label[parent]] < semi[label[child]] {
            label[child] = label[parent];
        }
        ancestor[child] = ancestor[parent];
    }
    label[vertex]
}

fn flow_bridges(
    outgoing: &Csr,
    incoming: &Csr,
    component: &[usize],
    root: usize,
    rank: &mut [usize],
    marked: &mut [bool],
) {
    let active = component[root];
    let mut vertices = vec![root, root];
    let mut parent = vec![0, 0];
    rank[root] = 1;
    let mut dfs = Frames::default();
    dfs.push(root, 0);
    while let Some((vertex, next)) = dfs.peek(outgoing) {
        if let Some(arc) = next {
            if component[arc.to] == active && rank[arc.to] == 0 {
                rank[arc.to] = vertices.len();
                vertices.push(arc.to);
                parent.push(rank[vertex]);
                dfs.push(arc.to, 0);
            }
        } else {
            dfs.pop();
        }
    }

    // Simple-link Lengauer–Tarjan with iterative path compression. Bucket
    // membership is intrusive, avoiding one heap allocation per vertex.
    let length = vertices.len();
    let mut semi: Vec<_> = (0..length).collect();
    let mut labels = semi.clone();
    let mut ancestor = vec![0; length];
    let mut immediate = vec![0; length];
    let mut heads = vec![0; length];
    let mut links = vec![0; length];
    let mut path = Vec::new();
    for w in (2..length).rev() {
        for edge in incoming.neighbors(vertices[w]) {
            if component[edge.to] == active {
                let u = evaluate(rank[edge.to], &semi, &mut ancestor, &mut labels, &mut path);
                semi[w] = semi[w].min(semi[u]);
            }
        }
        links[w] = heads[semi[w]];
        heads[semi[w]] = w;
        ancestor[w] = parent[w];

        let mut bucket = std::mem::take(&mut heads[parent[w]]);
        while bucket != 0 {
            let u = evaluate(bucket, &semi, &mut ancestor, &mut labels, &mut path);
            immediate[bucket] = if semi[u] < semi[bucket] { u } else { parent[w] };
            bucket = links[bucket];
        }
    }
    for w in 2..length {
        if immediate[w] != semi[w] {
            immediate[w] = immediate[immediate[w]];
        }
    }

    // Reuse the bucket arrays as the dominator tree child and sibling lists.
    heads.fill(0);
    for w in 2..length {
        links[w] = heads[immediate[w]];
        heads[immediate[w]] = w;
    }
    let mut entry = vec![0; length];
    let mut exit = vec![0; length];
    let mut stack = vec![(1, heads[1])];
    let mut clock = 0;
    while let Some((vertex, cursor)) = stack.last_mut() {
        if *cursor == 0 {
            exit[*vertex] = clock;
            stack.pop();
        } else {
            let child = *cursor;
            *cursor = links[child];
            clock += 1;
            entry[child] = clock;
            stack.push((child, heads[child]));
        }
    }

    // An arc is a flow bridge exactly when it is the only arc entering a
    // vertex from outside that vertex's dominator subtree.
    for w in 2..length {
        let mut unique = NONE;
        let mut multiple = false;
        for edge in incoming.neighbors(vertices[w]) {
            if component[edge.to] != active {
                continue;
            }
            let time = entry[rank[edge.to]];
            if !(entry[w]..=exit[w]).contains(&time) {
                if unique != NONE {
                    multiple = true;
                    break;
                }
                unique = edge.id;
            }
        }
        if !multiple && unique != NONE {
            marked[unique] = true;
        }
    }
}
