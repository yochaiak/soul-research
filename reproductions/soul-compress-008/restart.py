"""Canonical paid DFR8 restart components and matched bounded model receipts."""

import json
import struct
import subprocess
import time


MAX_WORD = (1 << 32) - 1
MAX_WORDS = 63
BLOCK = 8
MAX_ATTEMPTS = 16
WORD = struct.Struct("<I")
MODES = {"global": 0x10, "block": 0x11, "law": 0x12}
TAGS = {tag: mode for mode, tag in MODES.items()}
GROUP_TAGS = ("raw", "centered", "affine", "quadratic")
BYTE_FIELDS = (
    "mode_tag_bytes", "group_tag_bytes", "raw_word_bytes", "base_bytes",
    "width_bytes", "packed_bytes", "coefficient_bytes", "exception_bytes",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _count(n):
    require(type(n) is int and 0 <= n <= MAX_WORDS, "restart count over limit")


def _words(values):
    if isinstance(values, (list, tuple)):
        _count(len(values))
        words = tuple(values)
    else:
        raise ValueError("restart input must be a finite list or tuple")
    require(all(type(word) is int and 0 <= word <= MAX_WORD for word in words), "invalid restart word")
    return words


def _raw(words):
    return b"".join(WORD.pack(word) for word in words)


def _raw_restore(take, count):
    return struct.unpack(f"<{count}I", take(4 * count))


def _centered(words):
    base = min(words, default=0)
    width = (max(words, default=0) - base).bit_length()
    bits = sum((word - base) << (index * width) for index, word in enumerate(words))
    packed = bits.to_bytes((width * len(words) + 7) // 8, "little")
    return WORD.pack(base) + bytes([width]) + packed


def _centered_restore(take, n):
    base, = WORD.unpack(take(4))
    width = take(1)[0]
    require(width <= 32, "invalid centered width")
    bits = int.from_bytes(take((width * n + 7) // 8), "little")
    require(bits >> (width * n) == 0, "nonzero centered padding")
    mask = (1 << width) - 1
    offsets = tuple((bits >> (i * width)) & mask for i in range(n))
    expected_base = min(offsets) == 0 if offsets else base == 0
    require(expected_base and max(offsets, default=0).bit_length() == width, "noncanonical centered base or width")
    require(base + max(offsets, default=0) <= MAX_WORD, "centered restart overflow")
    return tuple(base + x for x in offsets)


def _zigzag(value):
    return 2 * value if value >= 0 else -2 * value - 1


def _signed(value):
    return value // 2 if value % 2 == 0 else -(value // 2) - 1


def _uleb(value):
    data = bytearray()
    while value >= 128:
        data.append((value & 127) | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def _read_signed(take):
    unsigned = 0
    encoded = bytearray()
    for shift in range(0, 35, 7):
        byte = take(1)[0]
        encoded.append(byte)
        unsigned |= (byte & 127) << shift
        if byte < 128:
            require(_uleb(unsigned) == encoded, "noncanonical model coefficient")
            return _signed(unsigned)
    raise ValueError("model coefficient exceeds five ULEB128 bytes")


def _evaluate(coefficients, count):
    require(len(coefficients) in (2, 3) and count >= len(coefficients) + 1,
            "insufficient law support for restart group")
    origin, first, *curvature = coefficients
    second = curvature[0] if curvature else 0
    require(0 <= origin <= MAX_WORD and abs(first) <= MAX_WORD and abs(second) <= 2 * MAX_WORD,
            "model coefficient outside bounded restart range")
    words = tuple(origin + i * first + (i * (i - 1) // 2) * second for i in range(count))
    require(all(0 <= word <= MAX_WORD for word in words), "law reconstruction overflows u32")
    return words


def _law_attempts(n):
    full_groups, tail = divmod(n, BLOCK)
    attempted = 2 * full_groups + int(tail >= 3) + int(tail >= 4)
    require(attempted <= MAX_ATTEMPTS, "law attempt budget exceeded")
    return attempted


def direct(words):
    """Matched direct witness, including the held-in-group support check."""
    words = _words(words)
    proposals = []
    for start in range(0, len(words), BLOCK):
        group = words[start:start + BLOCK]
        for degree in (1, 2):
            if len(group) < degree + 2:
                continue
            origin, second_word = group[:2]
            difference = second_word - origin
            coefficients = [origin, difference]
            if degree == 2:
                coefficients.append(group[2] - second_word - difference)
            try:
                exact = _evaluate(coefficients, len(group)) == group
            except ValueError:
                exact = False
            if exact:
                proposals.append({"scope": "group", "start": start, "count": len(group),
                                  "degree": degree, "coefficients": coefficients})
    attempted = _law_attempts(len(words))
    return {"attempted": attempted, "refused": attempted - len(proposals), "proposals": proposals}


def _valid_proposals(words, proposals):
    require(isinstance(proposals, (list, tuple)) and len(proposals) <= MAX_ATTEMPTS,
            "too many retained models")
    models = {}
    for p in proposals:
        require(p["scope"] == "group", "unsupported retained model scope")
        start, count, degree = p["start"], p["count"], p["degree"]
        coefs = tuple(p["coefficients"])
        require(type(start) is int and 0 <= start < len(words) and start % BLOCK == 0,
                "incorrect retained model boundary")
        require(type(degree) is int and degree in (1, 2) and len(coefs) == degree + 1
                and all(type(x) is int for x in coefs),
                "incorrect retained model degree")
        group = words[start:start + BLOCK]
        require(type(count) is int and count == len(group) and _evaluate(coefs, count) == group,
                "retained model does not restore every restart word")
        by_degree = models.setdefault(start, {})
        require(degree not in by_degree, "duplicate retained model degree")
        by_degree[degree] = coefs
    return models


def probe(binary, words):
    """Verify the pinned Rust receipt against the exact direct Python witness."""
    words = _words(words)
    sample_bytes = _raw(words)
    started = time.perf_counter_ns()
    result = subprocess.run([binary], input=sample_bytes, capture_output=True, check=True, timeout=30)
    subprocess_wall_ns = time.perf_counter_ns() - started
    receipt = json.loads(result.stdout)
    direct_receipt = direct(words)
    require(receipt["words"] == len(words) and receipt["conventional"] == direct_receipt,
            "native direct witness differs from Python reference")
    engine = receipt["engine"]
    require(engine["attempted"] == direct_receipt["attempted"]
            and engine["refused"] == engine["attempted"] - len(engine["proposals"]),
            "Engine attempt accounting differs from frozen schedule")
    _valid_proposals(words, engine["proposals"])
    receipt["matched"] = engine == receipt["conventional"]
    receipt["status"] = "matched" if receipt["matched"] else "proposal_mismatch"
    receipt["subprocess_wall_ns"] = subprocess_wall_ns
    return receipt


def _group(words, models, allow_law):
    candidates = {0: _raw(words), 1: _centered(words)}
    if allow_law:
        candidates.update({degree + 1: b"".join(_uleb(_zigzag(x)) for x in coefficients)
                           for degree, coefficients in models.items()})
    winner = min(candidates, key=lambda tag: (len(candidates[tag]), tag))
    body = candidates[winner]
    report = {"selected": GROUP_TAGS[winner], "selected_tag": winner, "bytes": 1 + len(body),
              "candidate_bytes": {GROUP_TAGS[k]: 1 + len(v) for k, v in candidates.items()},
              "exact_laws": {str(k): list(v) for k, v in models.items()}}
    return winner, body, report


def _centered_cost(body, n, ledger):
    ledger["base_bytes"] += 4
    ledger["width_bytes"] += 1
    ledger["packed_bytes"] += len(body) - 5
    return (len(body) - 5) * 8 - body[4] * n


def encode_details(mode, words, proposals=None):
    words = _words(words)
    ledger = dict.fromkeys(BYTE_FIELDS, 0)
    record = {"mode": mode, "words": len(words), "groups": [], "packed_padding_bits": 0,
              "law_attempts": 0, "law_refusals": 0, "laws_selected": 0}
    if mode == "raw":
        encoded = _raw(words)
        ledger["raw_word_bytes"] = len(encoded)
    else:
        require(mode in MODES, "unknown restart encoder mode")
        ledger["mode_tag_bytes"] = 1
        encoded = bytearray([MODES[mode]])
        if mode == "global":
            body = _centered(words)
            record["packed_padding_bits"] = _centered_cost(body, len(words), ledger)
            encoded.extend(body)
        else:
            if mode == "law":
                available = direct(words)["proposals"] if proposals is None else proposals
                models = _valid_proposals(words, available)
                record["law_attempts"] = _law_attempts(len(words))
                record["law_refusals"] = record["law_attempts"] - len(available)
            else:
                models = {}
            for start in range(0, len(words), BLOCK):
                group = words[start:start + BLOCK]
                winner, body, details = _group(group, models.get(start, {}), mode == "law")
                record["groups"].append({**details, "start": start, "words": len(group)})
                encoded.append(winner)
                encoded.extend(body)
                ledger["group_tag_bytes"] += 1
                if winner == 0:
                    ledger["raw_word_bytes"] += len(body)
                elif winner == 1:
                    record["packed_padding_bits"] += _centered_cost(body, len(group), ledger)
                else:
                    ledger["coefficient_bytes"] += len(body)
                    record["laws_selected"] += 1
        encoded = bytes(encoded)
    require(sum(ledger.values()) == len(encoded), "restart encoding byte ledger differs")
    return encoded, {**record, "bytes": len(encoded), "accounting": ledger, "exception_bytes": 0}


def encode(mode, words, proposals=None):
    return encode_details(mode, words, proposals)[0]


def decode(take, n, *, tagged=True):
    """Read exactly one restart section from an external exact-length reader."""
    _count(n)

    def read(size):
        data = take(size)
        require(len(data) == size, "truncated restart bytes")
        return data

    if not tagged:
        return _raw_restore(read, n)
    mode = TAGS.get(read(1)[0])
    require(mode is not None, "invalid restart section tag")
    if mode == "global":
        return _centered_restore(read, n)
    restored = []
    for start in range(0, n, BLOCK):
        count = min(BLOCK, n - start)
        tag = read(1)[0]
        if tag == 0:
            group = _raw_restore(read, count)
        elif tag == 1:
            group = _centered_restore(read, count)
        elif mode == "law" and tag in (2, 3):
            require(count >= tag + 1, "insufficient law support for restart group")
            group = _evaluate(tuple(_read_signed(read) for _ in range(tag)), count)
        else:
            raise ValueError("invalid restart group tag")
        restored.extend(group)
    return tuple(restored)


def restore(data, n, *, tagged=True):
    offset = 0

    def read(size):
        nonlocal offset
        pending = data[offset:offset + size]
        offset += size
        return pending

    words = decode(read, n, tagged=tagged)
    require(offset == len(data), "trailing restart section bytes")
    return words
