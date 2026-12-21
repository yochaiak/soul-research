use super::*;

fn test_case(cells: &[Cell], margins: &[i128], expected: &[bool]) {
    let witness = feasible_anchor(cells, margins).unwrap();
    let residual = Residual::checked(cells, margins, &witness).unwrap();
    assert_eq!(residual.batch_mask(), expected);
    assert_eq!(residual.directed_mask(), expected);
    assert_eq!(
        solve_and_mask(cells, margins, Method::Batch).unwrap(),
        expected
    );
    assert_eq!(
        solve_and_mask(cells, margins, Method::Directed).unwrap(),
        expected
    );
}

fn square() -> [Cell; 4] {
    [(0, 2), (0, 3), (1, 2), (1, 3)].map(|(row, col)| Cell {
        row,
        col,
        lower: 0,
        upper: 3,
    })
}

#[test]
fn empty_and_pinned_receipts() {
    test_case(&[], &[], &[]);
    test_case(&[], &[0, 0], &[]);
    test_case(
        &[Cell {
            row: 0,
            col: 1,
            lower: 2,
            upper: 2,
        }],
        &[2, -2, 0],
        &[true],
    );
    test_case(
        &[Cell {
            row: 0,
            col: 1,
            lower: 0,
            upper: 7,
        }],
        &[3, -3, 0],
        &[true],
    );
}

#[test]
fn reciprocal_cycle_and_single_pinned_edge() {
    let mut cells = square();
    test_case(&cells, &[3, 3, -3, -3], &[false; 4]);
    cells[0].lower = 1;
    cells[0].upper = 1;
    test_case(&cells, &[3, 3, -3, -3], &[true; 4]);
}

#[test]
fn refuse_infeasibility_and_stale_or_malformed_witnesses() {
    let cells = [
        Cell {
            row: 0,
            col: 2,
            lower: 0,
            upper: 3,
        },
        Cell {
            row: 1,
            col: 3,
            lower: 0,
            upper: 3,
        },
    ];
    assert!(feasible_anchor(&cells, &[3, 1, -1, -3]).is_err());
    assert!(feasible_anchor(&cells, &[1, 1, -1, 0]).is_err());
    assert!(feasible_anchor(&[], &[1, -1]).is_err());
    assert!(feasible_anchor(&[cells[0]; 2], &[1, 1, -1, -1]).is_err());
    assert!(feasible_anchor(
        &[
            cells[0],
            Cell {
                row: 2,
                col: 1,
                lower: 0,
                upper: 3
            }
        ],
        &[1, 1, -1, -1]
    )
    .is_err());
    assert!(Residual::checked(&cells, &[1, 1, -1, -1], &[1]).is_err());
    assert!(Residual::checked(&cells, &[1, 1, -1, -1], &[0, 1]).is_err());
    assert!(Residual::checked(&cells, &[4, 1, -4, -1], &[4, 1]).is_err());
}

#[test]
fn balances_can_exceed_a_cell_integer() {
    let max = u64::MAX;
    let cells = [
        Cell {
            row: 0,
            col: 1,
            lower: max - 3,
            upper: max,
        },
        Cell {
            row: 0,
            col: 2,
            lower: max,
            upper: max,
        },
    ];
    test_case(
        &cells,
        &[i128::from(max) * 2, -i128::from(max), -i128::from(max)],
        &[true; 2],
    );
}

#[test]
fn iterative_traversal_supports_deep_components() {
    let rows = 8192;
    let mut cells = Vec::new();
    let mut margins = vec![0; 2 * rows];
    for i in 0..rows {
        cells.push(Cell {
            row: i,
            col: rows + i,
            lower: 0,
            upper: 2,
        });
        margins[i] += 1;
        margins[rows + i] -= 1;
        if i + 1 < rows {
            cells.push(Cell {
                row: i,
                col: rows + i + 1,
                lower: 0,
                upper: 2,
            });
            margins[i] += 1;
            margins[rows + i + 1] -= 1;
        }
    }
    test_case(&cells, &margins, &vec![true; cells.len()]);
}
