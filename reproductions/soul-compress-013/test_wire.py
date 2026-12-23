from itertools import repeat
import struct
import unittest

import wire


SHARED = wire.Graph(((wire.MUL64, 0, 1), (wire.ADD, 2, 4), (wire.SUB, 4, 3)), 5, 6)
UNSHARED = wire.Graph(((wire.MUL64, 0, 1), (wire.ADD, 2, 4),
                       (wire.MUL64, 0, 1), (wire.SUB, 6, 3)), 5, 7)
ROWS = (
    (wire.I32_MIN, wire.I32_MAX, 0, 1),
    (wire.I32_MAX, wire.I32_MIN, -33, 55),
    (-70, 33, wire.I32_MIN, wire.I32_MAX),
    (48, -18, wire.I32_MAX, wire.I32_MIN),
    (0, 0, 0, 0),
    (1, 2, 3, 4),
)


def change(data, position, mask):
    modified = bytearray(data)
    modified[position] ^= mask
    return bytes(modified)


def split_data(archive):
    _, _, _, _, model_size, *lengths, _ = wire.HEADER.unpack_from(archive)
    at = wire.HEADER.size + model_size
    segments = []
    for length in lengths:
        segments.append(archive[at:at + length])
        at += length
    return segments


def replace_segment(archive, index, payload):
    magic, count, prefix, tag, model_len, *lengths, crc = wire.HEADER.unpack_from(archive)
    segments = split_data(archive)
    segments[index] = payload
    lengths[index] = len(payload)
    return (wire.HEADER.pack(magic, count, prefix, tag, model_len, *lengths, crc)
            + archive[wire.HEADER.size:wire.HEADER.size + model_len] + b"".join(segments))


class PIR1Tests(unittest.TestCase):
    def test_all_modes_exact_extremes_and_complete_ledgers(self):
        for mode, tag in wire.MODES.items():
            model = SHARED if mode == "model_split" else UNSHARED if mode == "unshared_split" else None
            archive = wire.encode(ROWS, mode, prefix_count=3 if mode in wire.SPLIT else 0, model=model)
            evidence = wire.audit(archive)
            with self.subTest(mode=mode):
                self.assertEqual(wire.decode(archive), ROWS)
                self.assertEqual(evidence["mode_id"], tag)
                self.assertEqual(evidence["archive_bytes"], len(archive))
                self.assertEqual(evidence["header_bytes"], 35)
                self.assertEqual(evidence["archive_bytes"], evidence["header_bytes"] + evidence["model_bytes"]
                                 + sum(evidence["segment_bytes"].values()))
                self.assertEqual(evidence["model_bytes"], evidence["model_header_bytes"] + evidence["node_bytes"])
                self.assertEqual(wire.HEADER.size, struct.calcsize("<4sHHBH5II"))
                self.assertEqual(evidence["graph"], model._asdict() if model is not None else None)

    def test_shared_and_duplicate_node_wires_have_same_residuals(self):
        a = wire.encode(ROWS, "model_split", prefix_count=2, model=SHARED)
        b = wire.encode(ROWS, "unshared_split", prefix_count=2, model=UNSHARED)
        self.assertEqual(split_data(a), split_data(b))
        self.assertEqual(len(b) - len(a), 3)
        self.assertEqual(wire.model_cost(SHARED), 12)
        self.assertEqual(wire.model_cost(UNSHARED, shared=False), 15)
        self.assertEqual(wire.training_cost(ROWS[:3], UNSHARED, shared=False) - wire.training_cost(ROWS[:3], SHARED), 3)
        implicit = wire.Graph((), 0, 3)
        self.assertEqual(wire.model_cost(implicit), 3)
        self.assertEqual(wire.decode(wire.encode(ROWS, "model_split", prefix_count=1, model=implicit)), ROWS)

    def test_floor_negative_product_clips_each_intermediate_and_uses_lags(self):
        self.assertEqual(wire.predict_pair(SHARED, 1, -1, 12, 5), (11, -6))
        graph = wire.Graph(((wire.ADD, 0, 1), (wire.SUB, 4, 0)), 4, 5)
        self.assertEqual(wire.predict_pair(graph, wire.I32_MAX, wire.I32_MAX, 0, 0),
                         (wire.I32_MAX, 0))
        self.assertEqual(wire.predict_pair(graph, wire.I32_MIN, wire.I32_MIN, 0, 0),
                         (wire.I32_MIN, 0))
        # The first modeled suffix row must use the last transmitted prefix A and B.
        rows = ((10, 20, 17, 50), (11, 21, 10, 20), (12, 22, 11, 21))
        lags = wire.Graph((), 2, 3)
        archive = wire.encode(rows, "model_split", prefix_count=1, model=lags)
        self.assertEqual(wire._inflate(split_data(archive)[3], 2, 10), b"\0\0")
        self.assertEqual(wire._inflate(split_data(archive)[4], 2, 10), b"\0\0")
        self.assertEqual(wire.decode(archive), rows)

    def test_delta_segment_order_and_temporal_resumption(self):
        rows = ((11, 21, 31, 41), (12, 22, 32, 42), (13, 23, 33, 43))
        frame_a, frame_b, cd, tail_c, tail_d = split_data(wire.encode(rows, "fixed_split", prefix_count=2))
        self.assertEqual(wire._inflate(frame_a, 3, 15), b"\x16\x02\x02")
        self.assertEqual(wire._inflate(frame_b, 3, 15), b"\x2a\x02\x02")
        self.assertEqual(wire._inflate(cd, 4, 20), b"\x3e\x02\x52\x02")
        self.assertEqual(wire._inflate(tail_c, 1, 5), b"\x02")
        self.assertEqual(wire._inflate(tail_d, 1, 5), b"\x02")
        whole = split_data(wire.encode(rows, "lane_delta_zstd"))[0]
        self.assertEqual(wire._inflate(whole, 12, 60), bytes.fromhex("1602022a02023e0202520202"))
        raw_lanes = split_data(wire.encode(rows, "lane_raw_zstd"))[0]
        self.assertEqual(wire._inflate(raw_lanes, 48, 48),
                         struct.pack("<12i", 11, 12, 13, 21, 22, 23, 31, 32, 33, 41, 42, 43))

    def test_rejects_graph_structure_violations(self):
        invalid = (
            wire.Graph(((3, 0, 1),), 4, 0),
            wire.Graph(((wire.ADD, 0, 4),), 4, 0),
            wire.Graph(((wire.ADD, 1, 0),), 4, 0),
            wire.Graph(((wire.ADD, 0, 1),), 1, 0),
            wire.Graph(((wire.ADD, 0, 1), (wire.SUB, 4, 0), (wire.SUB, 5, 0)), 6, 0),
            wire.Graph(((wire.ADD, 0, 1), (wire.MUL64, 2, 3), (wire.SUB, 4, 5)), 6, 0),
            wire.Graph(((wire.ADD, 0, 1), (wire.SUB, 0, 1)), 5, 4),
            wire.Graph(((wire.ADD, 0, 1),) * 5, 8, 0),
            wire.Graph((), 4, 0),
        )
        for graph in invalid:
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                wire.model_cost(graph)
        self.assertRaises(ValueError, wire.model_cost, UNSHARED)
        self.assertRaises(ValueError, wire.model_cost, SHARED, shared=False)

    def test_rejects_malformed_header_model_frame_and_crc(self):
        valid = wire.encode(ROWS, "model_split", prefix_count=3, model=SHARED)
        for invalid in (
            change(valid, 0, 1), change(valid, 8, 0xff), change(valid, 31, 1),
            change(valid, 35, 1), change(valid, 36, 0xff),
            change(valid, 38, 0xff), change(valid, 39, 4),
            valid[:-1], valid + b"\x00",
            replace_segment(valid, 3, split_data(valid)[3] * 2),
            replace_segment(valid, 3, wire.compress_frame(b"\x00" * 4)),
            replace_segment(valid, 3, wire.compress_frame(b"\x81\x00\x00\x00")),
            replace_segment(valid, 3, wire.compress_frame(wire.encode_integer(4294967295) + b"\x00\x00")),
        ):
            with self.assertRaises(ValueError):
                wire.decode(invalid)
        literal = wire.encode(ROWS, "raw_literal")
        with self.assertRaisesRegex(ValueError, "CRC"):
            wire.decode(change(literal, -1, 1))

    def test_wire_bounds(self):
        for invalid in ((), ((0,) * 3,), ((0,) * 5,), ((0, 1, 2, False),), ((0, 0, 0, 1 << 31),)):
            self.assertRaises(ValueError, wire.encode, invalid, "raw_literal")
        self.assertRaises(ValueError, wire.encode, repeat((0, 0, 0, 0)), "raw_literal")
        self.assertRaises(ValueError, wire.encode, ROWS, "fixed_split", prefix_count=len(ROWS))
        self.assertRaises(ValueError, wire.encode, ROWS, "model_split", prefix_count=2)
        self.assertRaises(ValueError, wire.encode, ROWS, "raw_literal", model=SHARED)
        self.assertRaises(ValueError, wire.compress_frame, bytes(wire.MAX_FRAME_BYTES + 1))


if __name__ == "__main__":
    unittest.main()
