//! Numbers and times in cells, and the exact text they came from.
use crate::csv::Table;

/// A cell without a value at the scale of its column.
pub const NONE: i128 = i128::MIN;
/// Kind of a time column, in milliseconds. Smaller kinds are decimal places.
pub const TIME: u8 = 64;
const MAX_SCALE: u32 = 18;
const DAY: i128 = 86_400_000;

pub const DOLLAR: u8 = 1;
pub const COMMA: u8 = 2;
pub const PAREN: u8 = 4;
pub const PERCENT: u8 = 8;
/// The minus sign stands after the currency sign, as in `$-1.50`.
pub const INSIDE: u8 = 16;

/// How values are written. For times, `places` is the template.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub struct Style {
    pub places: u8,
    pub pad: u8,
    pub flags: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Quotes {
    Never,
    Always,
    /// Only around cells that contain the delimiter.
    Needed,
}

/// The text inside the quotes, and whether there were any.
pub fn content(raw: &[u8], quoting: bool) -> (&[u8], bool) {
    if quoting && raw.len() >= 2 && raw[0] == b'"' {
        (&raw[1..raw.len() - 1], true)
    } else {
        (raw, false)
    }
}

pub struct Number {
    negative: bool,
    digits: i128,
    written: u32,
    significant: u32,
    whole: u32,
    leading_zero: bool,
    flags: u8,
}

pub fn number(text: &[u8]) -> Option<Number> {
    let mut s = text;
    let mut flags = 0;
    let mut negative = false;
    if s.len() >= 2 && s[0] == b'(' && s[s.len() - 1] == b')' {
        s = &s[1..s.len() - 1];
        flags |= PAREN;
        negative = true;
    } else if s.first() == Some(&b'-') {
        s = &s[1..];
        negative = true;
    }
    if s.first() == Some(&b'$') {
        s = &s[1..];
        flags |= DOLLAR;
        if s.first() == Some(&b'-') && !negative {
            s = &s[1..];
            flags |= INSIDE;
            negative = true;
        }
    }
    if s.last() == Some(&b'%') {
        s = &s[..s.len() - 1];
        flags |= PERCENT;
    }
    if s.is_empty() || s.len() > 40 {
        return None;
    }
    let (whole, fraction) = match s.iter().position(|&b| b == b'.') {
        Some(dot) if dot + 1 == s.len() => return None,
        Some(dot) => (&s[..dot], &s[dot + 1..]),
        None => (s, &s[..0]),
    };
    if whole.contains(&b',') {
        flags |= COMMA;
        let mut groups = whole.split(|&b| b == b',');
        let lead = groups.next().unwrap().len();
        if lead == 0 || lead > 3 || groups.any(|g| g.len() != 3) {
            return None;
        }
    }
    let mut digits: i128 = 0;
    let mut length = 0;
    let mut wide = 0;
    for &b in whole.iter().filter(|&&b| b != b',') {
        if !b.is_ascii_digit() {
            return None;
        }
        digits = digits.checked_mul(10)? + i128::from(b - b'0');
        length += 1;
        wide += 1;
    }
    let mut significant = 0;
    for (k, &b) in fraction.iter().enumerate() {
        if !b.is_ascii_digit() {
            return None;
        }
        digits = digits.checked_mul(10)? + i128::from(b - b'0');
        length += 1;
        if b != b'0' {
            significant = k as u32 + 1;
        }
    }
    if length == 0 || length > 30 {
        return None;
    }
    Some(Number {
        negative,
        digits,
        written: fraction.len() as u32,
        significant,
        whole: wide,
        leading_zero: whole.len() > 1 && whole[0] == b'0',
        flags,
    })
}

impl Number {
    fn at(&self, scale: u32) -> i128 {
        let value = if self.written <= scale {
            self.digits.checked_mul(10i128.pow(scale - self.written))
        } else if self.significant <= scale {
            Some(self.digits / 10i128.pow(self.written - scale))
        } else {
            None
        };
        match value {
            Some(value) if self.negative => -value,
            Some(value) => value,
            None => NONE,
        }
    }
}

fn days(year: i64, month: i64, day: i64) -> i64 {
    let year = if month <= 2 { year - 1 } else { year };
    let era = year.div_euclid(400);
    let of_era = year.rem_euclid(400);
    let of_year = (153 * (month + if month > 2 { -3 } else { 9 }) + 2) / 5 + day - 1;
    era * 146_097 + of_era * 365 + of_era / 4 - of_era / 100 + of_year - 719_468
}

fn date(days: i64) -> (i64, i64, i64) {
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(month <= 2), month, day)
}

const TEMPLATES: [&[u8]; 6] = [
    b"yyyy-mm-dd",
    b"yyyy-mm-ddThh:nn:ss",
    b"yyyy-mm-ddThh:nn:ss.fff",
    b"yyyy-mm-dd hh:nn:ss",
    b"mm/dd/yyyy",
    b"mm/dd/yyyy hh:nn:ss pM",
];

/// Milliseconds since 1970 as written, and the template that restores the text.
pub fn time(text: &[u8]) -> Option<(i128, u8)> {
    for (index, template) in TEMPLATES.iter().enumerate() {
        if template.len() != text.len() {
            continue;
        }
        let mut field = [0i64; 128];
        let mut half = None;
        let fits = template.iter().zip(text).all(|(&t, &b)| match t {
            b'p' => {
                half = Some(b);
                b == b'A' || b == b'P'
            }
            b'y' | b'm' | b'd' | b'h' | b'n' | b's' | b'f' => {
                field[t as usize] = field[t as usize] * 10 + i64::from(b.wrapping_sub(b'0'));
                b.is_ascii_digit()
            }
            _ => t == b,
        });
        let of = |t: u8| field[t as usize];
        if !fits || of(b'y') == 0 || of(b'n') > 59 || of(b's') > 59 {
            continue;
        }
        let mut hour = of(b'h');
        match half {
            None if hour > 23 => continue,
            Some(_) if hour == 0 || hour > 12 => continue,
            Some(half) => hour = hour % 12 + if half == b'P' { 12 } else { 0 },
            None => {}
        }
        let day = days(of(b'y'), of(b'm'), of(b'd'));
        if date(day) != (of(b'y'), of(b'm'), of(b'd')) {
            continue;
        }
        let seconds = (day * 24 + hour) * 3600 + of(b'n') * 60 + of(b's');
        return Some((i128::from(seconds) * 1000 + i128::from(of(b'f')), index as u8));
    }
    None
}

/// The text of a value, or nothing when the style cannot express it.
pub fn format(value: i128, kind: u8, style: Style, out: &mut Vec<u8>) -> Option<()> {
    if kind == TIME {
        let day = i64::try_from(value.div_euclid(DAY)).ok()?;
        let rest = value.rem_euclid(DAY) as i64;
        if !(-719_162..=2_932_896).contains(&day) {
            return None;
        }
        let (year, month, dom) = date(day);
        let hour = rest / 3_600_000;
        let template = TEMPLATES[style.places as usize];
        let twelve = template.contains(&b'p');
        let mut left = [0i64; 128];
        for (t, v) in [
            (b'y', year),
            (b'm', month),
            (b'd', dom),
            (b'h', if twelve { (hour + 11) % 12 + 1 } else { hour }),
            (b'n', rest / 60_000 % 60),
            (b's', rest / 1000 % 60),
            (b'f', rest % 1000),
        ] {
            left[t as usize] = v;
        }
        let begin = out.len();
        out.extend_from_slice(template);
        for k in (0..template.len()).rev() {
            let t = template[k];
            out[begin + k] = match t {
                b'p' if hour < 12 => b'A',
                b'p' => b'P',
                b'y' | b'm' | b'd' | b'h' | b'n' | b's' | b'f' => {
                    let digit = left[t as usize] % 10;
                    left[t as usize] /= 10;
                    b'0' + digit as u8
                }
                _ => t,
            };
        }
        return Some(());
    }
    let unit = 10u128.pow(kind.into());
    let size = value.unsigned_abs();
    let (whole, fraction) = (size / unit, size % unit);
    let mut places = format!("{fraction:0width$}", width = kind as usize);
    if kind == 0 {
        places.clear();
    }
    while places.len() > style.places as usize && places.ends_with('0') {
        places.pop();
    }
    while places.len() < style.places as usize {
        places.push('0');
    }
    let mut digits = if whole == 0 && style.pad == 0 && !places.is_empty() {
        String::new()
    } else {
        whole.to_string()
    };
    while digits.len() < style.pad as usize {
        digits.insert(0, '0');
    }
    let paren = value < 0 && style.flags & PAREN != 0;
    let inside = value < 0 && style.flags & INSIDE != 0;
    if paren {
        out.push(b'(');
    } else if value < 0 && !inside {
        out.push(b'-');
    }
    if style.flags & DOLLAR != 0 {
        out.push(b'$');
    }
    if inside {
        out.push(b'-');
    }
    for (k, b) in digits.bytes().enumerate() {
        if style.flags & COMMA != 0 && k > 0 && (digits.len() - k).is_multiple_of(3) {
            out.push(b',');
        }
        out.push(b);
    }
    if !places.is_empty() {
        out.push(b'.');
        out.extend_from_slice(places.as_bytes());
    }
    if style.flags & PERCENT != 0 {
        out.push(b'%');
    }
    if paren {
        out.push(b')');
    }
    Some(())
}

pub fn quoted(content: &[u8], quotes: Quotes, delimiter: u8, out: &mut Vec<u8>) {
    let wrap = match quotes {
        Quotes::Never => false,
        Quotes::Always => !content.is_empty(),
        Quotes::Needed => content.contains(&delimiter),
    };
    if wrap {
        out.push(b'"');
    }
    out.extend_from_slice(content);
    if wrap {
        out.push(b'"');
    }
}

pub struct Column {
    /// Every nonempty cell is quoted and contains no line break, so the quotes
    /// can be left out and put back.
    pub strip: bool,
    pub quotes: Quotes,
    /// Decimal places or `TIME`. Nothing for text.
    pub kind: Option<u8>,
    pub style: Style,
    /// Values in units of the last decimal place. Empty for text.
    pub values: Vec<i128>,
    /// Whether the raw cell is exactly its value written in the style.
    pub styled: Vec<bool>,
    pub constant: bool,
}

const MISSING: [&[u8]; 9] = [
    b"", b"NA", b"N/A", b"null", b"NULL", b"-", b".", b"nan", b"NaN",
];

impl Column {
    pub fn read(data: &[u8], table: &Table, j: usize) -> Column {
        let quoting = !table.tab;
        let delimiter = if table.tab { b'\t' } else { b',' };
        let cells = || (0..table.rows).map(|i| table.raw(data, i, j));
        let (mut strip, mut never, mut needed) = (true, true, true);
        for raw in cells() {
            let (text, quoted) = content(raw, quoting);
            strip &= raw.is_empty() || quoted && !text.is_empty() && !text.contains(&b'\n');
            never &= !quoted;
            needed &= quoted == text.contains(&delimiter);
        }
        let quotes = if never {
            Quotes::Never
        } else if strip {
            Quotes::Always
        } else if needed {
            Quotes::Needed
        } else {
            Quotes::Always
        };
        let mut column = Column {
            strip: strip && quoting && !never,
            quotes,
            kind: None,
            style: Style::default(),
            values: Vec::new(),
            styled: Vec::new(),
            constant: cells().all(|raw| raw == table.raw(data, 0, j)),
        };
        // Text columns are recognised from their first cells.
        let present = || {
            cells()
                .map(|raw| content(raw, quoting).0)
                .filter(|text| !MISSING.contains(text))
        };
        let head: Vec<&[u8]> = present().take(200).collect();
        let most = |good: usize, all: usize| all > 0 && good * 10 >= all * 9;
        let numeric = head.iter().filter(|t| number(t).is_some()).count() * 2 > head.len();
        let timed = head.iter().filter(|t| time(t).is_some()).count() * 2 > head.len();
        if numeric {
            let parsed: Vec<Number> = present().filter_map(number).collect();
            if !most(parsed.len(), present().count()) {
                return column;
            }
            let scale = parsed.iter().map(|n| n.significant).max().unwrap();
            let scale = scale.min(MAX_SCALE);
            column.kind = Some(scale as u8);
            column.style = style(&parsed, scale);
            column.values = cells()
                .map(|raw| number(content(raw, quoting).0).map_or(NONE, |n| n.at(scale)))
                .collect();
        } else if timed {
            let mut templates = [0usize; TEMPLATES.len()];
            let mut good = 0;
            for (_, template) in present().filter_map(time) {
                templates[template as usize] += 1;
                good += 1;
            }
            if !most(good, present().count()) {
                return column;
            }
            let best = (0..TEMPLATES.len()).max_by_key(|&t| templates[t]).unwrap();
            column.kind = Some(TIME);
            column.style.places = best as u8;
            column.values = cells()
                .map(|raw| time(content(raw, quoting).0).map_or(NONE, |t| t.0))
                .collect();
        } else {
            return column;
        }
        let kind = column.kind.unwrap();
        let (mut text, mut raw_text) = (Vec::new(), Vec::new());
        column.styled = cells()
            .zip(&column.values)
            .map(|(raw, &value)| {
                if value == NONE {
                    return false;
                }
                text.clear();
                raw_text.clear();
                if format(value, kind, column.style, &mut text).is_none() {
                    return false;
                }
                quoted(&text, quotes, delimiter, &mut raw_text);
                raw_text == raw
            })
            .collect();
        column
    }
}

fn style(parsed: &[Number], scale: u32) -> Style {
    let count = |test: &dyn Fn(&Number) -> bool| parsed.iter().filter(|n| test(n)).count();
    let half = parsed.len() / 2;
    let places = (0..=20)
        .max_by_key(|&m| (count(&|n| n.written == n.significant.max(m)), 20 - m))
        .unwrap();
    let mut flags = 0;
    for flag in [DOLLAR, PERCENT] {
        if count(&|n| n.flags & flag != 0) > half {
            flags |= flag;
        }
    }
    let unit = 10i128.pow(scale);
    let long = count(&|n| n.flags & COMMA == 0 && n.at(scale) != NONE && n.at(scale).abs() / unit >= 1000);
    if count(&|n| n.flags & COMMA != 0) > long {
        flags |= COMMA;
    }
    let signs = [PAREN, INSIDE].map(|flag| count(&|n| n.flags & flag != 0));
    let plain = count(&|n| n.negative && n.flags & (PAREN | INSIDE) == 0);
    if signs[0] > plain.max(signs[1]) {
        flags |= PAREN;
    } else if signs[1] > plain && flags & DOLLAR != 0 {
        flags |= INSIDE;
    }
    let mut pad = 1;
    if parsed.iter().any(|n| n.leading_zero) {
        let mut widths = [0usize; 41];
        for n in parsed.iter() {
            widths[n.whole as usize] += 1;
        }
        pad = (1..41).max_by_key(|&w| widths[w]).unwrap() as u8;
    } else if count(&|n| n.whole == 0) > count(&|n| n.whole == 1 && n.digits < unit) {
        pad = 0;
    }
    Style {
        places: places as u8,
        pad,
        flags,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn times_and_numbers_return_to_their_text() {
        for text in [
            "1970-01-01",
            "2024-02-29T23:59:58.007",
            "1999-12-31T00:00:00",
            "0001-01-01",
            "12/31/1999 12:00:00 AM",
            "01/02/2003 01:02:03 PM",
        ] {
            let (value, template) = time(text.as_bytes()).unwrap();
            let style = Style {
                places: template,
                ..Style::default()
            };
            let mut out = Vec::new();
            format(value, TIME, style, &mut out).unwrap();
            assert_eq!(out, text.as_bytes());
        }
        assert!(time(b"2023-02-29").is_none());
        for (text, scale, places, pad, flags) in [
            ("-12.50", 1, 2, 1, 0),
            ("12.5", 1, 0, 1, 0),
            ("(1,234.00)", 0, 2, 1, COMMA | PAREN),
            ("$1,234,567", 0, 0, 1, COMMA | DOLLAR),
            ("$-1,234.50", 1, 2, 1, COMMA | DOLLAR | INSIDE),
            (".5", 1, 0, 0, 0),
            ("007", 0, 0, 3, 0),
            ("0", 2, 0, 1, 0),
            ("0.25%", 2, 0, 1, PERCENT),
        ] {
            let value = number(text.as_bytes()).unwrap().at(scale);
            let mut out = Vec::new();
            let style = Style { places, pad, flags };
            format(value, scale as u8, style, &mut out).unwrap();
            assert_eq!(String::from_utf8(out).unwrap(), text);
        }
    }
}
