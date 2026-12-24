//! Split a delimited table into raw cells without losing a byte.

pub struct Table {
    pub tab: bool,
    pub crlf: bool,
    pub final_newline: bool,
    pub width: usize,
    pub rows: usize,
    /// End of the header line, without its newline. It begins at zero.
    pub header: usize,
    /// Start and end of every cell below the header, row by row.
    pub cells: Vec<(u32, u32)>,
}

impl Table {
    pub fn raw<'a>(&self, data: &'a [u8], row: usize, column: usize) -> &'a [u8] {
        let (start, end) = self.cells[row * self.width + column];
        &data[start as usize..end as usize]
    }
}

/// A table is accepted only when every row has as many cells as the header and
/// every line ends in the same way. Anything else is stored as it is.
pub fn parse(data: &[u8]) -> Result<Table, String> {
    if data.is_empty() || data.len() > u32::MAX as usize {
        return Err("size".into());
    }
    let first = data
        .iter()
        .position(|&b| b == b'\n')
        .ok_or("no line break")?;
    let count = |byte| data[..first].iter().filter(|&&b| b == byte).count();
    let tab = count(b'\t') > count(b',');
    let delimiter = if tab { b'\t' } else { b',' };
    let mut crlf = None;
    let mut cells: Vec<(u32, u32)> = Vec::new();
    let mut width = 0;
    let mut header = 0;
    let mut line_begin = 0;
    let mut at = 0;
    let mut final_newline = false;
    while at < data.len() {
        let start = at;
        if !tab && data[at] == b'"' {
            at += 1;
            loop {
                match data[at..].iter().position(|&b| b == b'"') {
                    None => return Err("open quote".into()),
                    Some(offset) => at += offset + 1,
                }
                if data.get(at) == Some(&b'"') {
                    at += 1;
                } else {
                    break;
                }
            }
        } else {
            while at < data.len() && data[at] != delimiter && data[at] != b'\n' {
                at += 1;
            }
        }
        let mut end = at;
        let mut line_ends = at == data.len();
        if !line_ends {
            if data[at] == delimiter {
                at += 1;
                if at == data.len() {
                    return Err("ends after a delimiter".into());
                }
            } else {
                // A quoted cell stops before its carriage return, a bare one after it.
                if data[at] == b'\r' && data.get(at + 1) == Some(&b'\n') {
                    at += 1;
                } else if data[at] != b'\n' {
                    return Err("text after a quote".into());
                }
                let returned = at > 0 && data[at - 1] == b'\r';
                let expected = *crlf.get_or_insert(returned);
                if expected != returned && (expected || start != end && data[start] == b'"') {
                    return Err("mixed line endings".into());
                }
                if expected && end == at {
                    end -= 1;
                }
                line_ends = true;
                at += 1;
                final_newline = at == data.len();
            }
        }
        if end < start {
            return Err("mixed line endings".into());
        }
        cells.push((start as u32, end as u32));
        if line_ends {
            if width == 0 {
                width = cells.len();
                header = end;
                cells.clear();
            } else if (cells.len() - line_begin) != width {
                return Err(format!(
                    "row {} has {} cells instead of {width}",
                    cells.len() / width,
                    cells.len() - line_begin
                ));
            }
            line_begin = cells.len();
        }
    }
    if line_begin != cells.len() {
        return Err("unfinished row".into());
    }
    Ok(Table {
        tab,
        crlf: crlf.unwrap_or(false),
        final_newline,
        width,
        rows: cells.len() / width,
        header,
        cells,
    })
}
