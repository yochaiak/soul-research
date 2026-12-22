"""Check the ordered citation arithmetic against an independent literal scan."""

from itertools import accumulate
from random import Random


def first_ordinal(bits, start, end):
    window = int.from_bytes(bits[start//8:(end+7)//8], 'little') >> (start % 8)
    ordinal = (window & -window).bit_length()
    return ordinal if 0 < ordinal <= end-start else None


def windows():
    checks = 0
    for vector in range(1 << 12):
        bits = vector.to_bytes(2, 'little')
        for start in range(12):
            for end in range(start+1, 13):
                expected = next((i-start+1 for i in range(start, end) if vector & (1 << i)), None)
                assert first_ordinal(bits, start, end) == expected
                checks += 1
    return checks


def sparse_documents():
    source = Random(18401)
    checks = 0
    for _ in range(256):
        docs = sorted(source.sample(range(1, 400), source.randrange(4, 34)))
        lengths = [source.randrange(40) for _ in docs]
        offsets = list(accumulate(lengths, initial=0))
        for _ in range(8):
            posting = sorted((d << 32) + ordinal for d, n in zip(docs, lengths, strict=True)
                             for ordinal in range(1, n+1) if source.random() < 0.17)
            ranks = {doc:i for i,doc in enumerate(docs)}
            vector = 0
            for row in posting:
                ordinal = row & 0xffffffff
                vector |= 1 << (offsets[ranks[row >> 32]] + ordinal-1)
            bits = vector.to_bytes((offsets[-1]+7)//8, 'little')
            for i,doc in enumerate(docs):
                number = first_ordinal(bits, offsets[i], offsets[i+1])
                result = (doc << 32) + number if number is not None else None
                expected = next((row for row in posting if row >> 32 == doc), None)
                assert result == expected
                checks += 1
    return checks


if __name__ == '__main__':
    print(f'{windows():,} bit windows and {sparse_documents():,} ordered sparse document witnesses verified.')
