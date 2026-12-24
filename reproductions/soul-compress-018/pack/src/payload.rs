//! The reversible container that an ordinary compressor then receives.
//!
//! ```text
//! "SRT1", flags, rows, columns, header length, header line
//! one entry per column: 0 raw, 1 without quotes, or 2 or 3 and a rule, whose
//!                exceptions are raw or without quotes
//! row layout:    the table with predicted cells left empty
//! column layout: every column in turn, one cell per line
//! ```
use crate::rule::{varint, Rule, View};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Layout {
    Rows,
    Columns,
}

pub fn write(view: &View, layout: Layout, rules: &[&Rule]) -> Vec<u8> {
    let table = view.table;
    let mut out = Vec::with_capacity(view.data.len() + 1024);
    out.extend_from_slice(b"SRT1");
    out.push(
        u8::from(table.tab)
            | u8::from(table.crlf) << 1
            | u8::from(table.final_newline) << 2
            | u8::from(layout == Layout::Columns) << 3,
    );
    varint(table.rows as u128, &mut out);
    varint(table.width as u128, &mut out);
    varint(table.header as u128, &mut out);
    out.extend_from_slice(&view.data[..table.header]);
    let mut derived: Vec<Option<Vec<Vec<u8>>>> = Vec::with_capacity(table.width);
    let bare = |j: usize| layout == Layout::Columns && view.columns[j].strip;
    for j in 0..table.width {
        let rule = rules.iter().find(|rule| rule.target == j);
        match rule {
            Some(rule) => {
                out.push(2 + u8::from(bare(j)));
                rule.write(view, &mut out);
            }
            None => out.push(u8::from(bare(j))),
        }
        derived.push(rule.map(|rule| rule.residual(view, bare(j)).expect("checked before")));
    }
    let cell = |i: usize, j: usize, out: &mut Vec<u8>| match &derived[j] {
        Some(cells) => out.extend_from_slice(&cells[i]),
        None if bare(j) => out.extend_from_slice(view.text(i, j)),
        None => out.extend_from_slice(view.raw(i, j)),
    };
    match layout {
        Layout::Columns => {
            for j in 0..table.width {
                for i in 0..table.rows {
                    cell(i, j, &mut out);
                    out.push(b'\n');
                }
            }
        }
        Layout::Rows => {
            for i in 0..table.rows {
                for j in 0..table.width {
                    if j > 0 {
                        out.push(view.delimiter());
                    }
                    cell(i, j, &mut out);
                }
                out.push(b'\n');
            }
        }
    }
    out
}
