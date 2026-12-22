"""Project exact ordered frequency receipts using bounded Python integer bitsets."""


def pack(ids, coordinates, population):
    """Map a strictly increasing subset of the scope's ordered coordinates."""
    data = bytearray((population+7)//8)
    previous = -1
    for ident in ids:
        coordinate = coordinates[ident]
        if coordinate <= previous:
            raise ValueError('postings are not strictly ordered')
        data[coordinate >> 3] |= 1 << (coordinate & 7)
        previous = coordinate
    return int.from_bytes(data,'little')


def pack_passages(rows, coordinates, offsets):
    """Project one ordered FTS stream into document and packed passage sets."""
    stride = 1 << 32
    doc_bytes = bytearray((len(coordinates)+7)//8)
    passage_bytes = bytearray((offsets[-1]+7)//8)
    last = 0
    before = 0
    for row in rows:
        if row <= last:
            raise ValueError('passage rows are not strictly ordered')
        last = row
        doc, ordinal = row >> 32, (row & (stride-1))-1
        if doc != before:
            rank = coordinates[doc]
            doc_bytes[rank >> 3] |= 1 << (rank & 7)
            start, end = offsets[rank:rank+2]
            before = doc
        if not 0 <= ordinal < end-start:
            raise ValueError('passage is outside its document span')
        index = start+ordinal
        passage_bytes[index >> 3] |= 1 << (index & 7)
    return int.from_bytes(doc_bytes,'little'), int.from_bytes(passage_bytes,'little')


def populations(postings):
    """Binary addition on parallel lanes, then isolate each hit cardinality."""
    union = 0
    planes = []
    for posting in postings:
        union |= posting
        carry = posting
        for i, plane in enumerate(planes):
            if not carry:
                break
            planes[i] = plane ^ carry
            carry &= plane
        if carry:
            planes.append(carry)

    masks = []
    for total in range(1,len(postings)+1):
        selected = union
        for i, plane in enumerate(planes):
            selected &= plane if total & (1 << i) else ~plane
        masks.append(selected if total < 1 << len(planes) else 0)
    histogram = [selected.bit_count() for selected in masks]
    bins = [tuple((posting & hits).bit_count() for hits in masks) for posting in postings]
    assert sum(histogram)==union.bit_count()
    assert list(map(sum,bins))==[posting.bit_count() for posting in postings]
    assert all(sum(col)==i*k for i,(k,col) in enumerate(zip(histogram,zip(*bins),strict=True),1))
    return histogram, bins, masks


def witnesses(postings, bins, masks, absent):
    """Keep stock ties: the first group with an eligible doc, then its first ID."""
    examples = []
    for posting, counts in zip(postings,bins,strict=True):
        if not posting:
            examples.append(absent)
            continue
        index = next(i for i in range(len(counts)-1,-1,-1) if counts[i])
        candidates = posting & masks[index]
        for ordered in postings:
            in_group = candidates & ordered
            if in_group:
                examples.append((in_group & -in_group).bit_length()-1)
                break
        else:
            raise AssertionError('missing witness')
    return examples
