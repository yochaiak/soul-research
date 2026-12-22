"""Independent document-order and exactness controls for the packed projection."""

from collections import Counter
from itertools import accumulate, combinations, permutations
from random import Random

from packed import pack, pack_passages, populations, witnesses


def direct(n, postings):
    ordered = list(dict.fromkeys(ident for posting in postings for ident in posting))
    counts = Counter(ident for posting in postings for ident in posting)
    histogram = [sum(count==k for count in counts.values()) for k in range(1,len(postings)+1)]
    assert sum(histogram) <= n
    frequency = [tuple(sum(counts[ident]==k for ident in posting) for k in range(1,len(postings)+1))
                 for posting in postings]
    examples = [max((ident for ident in ordered if ident in posting), key=counts.get, default=-1)
                for posting in postings]
    return histogram, frequency, examples


def check(work, coordinates):
    n=len(coordinates)
    encoded=[pack(posting,coordinates,n) for posting in work]
    hist, bins, masks = populations(encoded)
    got = witnesses(encoded,bins,masks,-1)
    by_rank = {rank:ident for ident,rank in coordinates.items()}
    assert (hist,bins,[by_rank.get(rank,-1) for rank in got])==direct(n,work)


def check_passages(rng):
    ids = sorted(rng.sample(range(1, 2**24),rng.randrange(1, 80)))
    sizes = [rng.randrange(0,27) for _ in ids]
    coords = {ident:i for i,ident in enumerate(ids)}
    offsets = list(accumulate(sizes,initial=0))
    wider = [(ident << 32)+ordinal for ident,size in zip(ids,sizes,strict=True)
             for ordinal in range(1,size+1)]
    terms = [sorted(rng.sample(wider,rng.randrange(len(wider)+1))) for _ in range(8)]
    docs, rows = zip(*(pack_passages(term,coords,offsets) for term in terms),strict=True)
    from operator import or_
    from functools import reduce
    assert reduce(or_,rows).bit_count()==len(set().union(*terms))
    for term, doc_bits, row_bits in zip(terms,docs,rows,strict=True):
        assert pack(sorted({row >> 32 for row in term}),coords,len(ids))==doc_bits
        assert row_bits.bit_count()==len(term)
    try:
        pack_passages([(ids[-1] << 32)+sizes[-1]+1],coords,offsets)
    except ValueError:
        pass
    else:
        raise AssertionError('passage outside span admitted')


def main():
    n=0
    tiny = [5,83,9871]
    coordinates={ident:i for i,ident in enumerate(tiny)}
    terms = [term for k in range(len(tiny)+1) for term in combinations(tiny,k)]
    for number in range(1,5):
        for work in permutations(terms,number):
            check(work,coordinates)
            n+=1
    rng=Random(492184)
    for i in range(300):
        size = rng.randint(1,160)
        ids = sorted(rng.sample(range(1,2**24),size))
        postings = [sorted(rng.sample(ids,rng.randrange(size+1))) for _ in range(i%48+1)]
        check(postings,{ident:j for j,ident in enumerate(ids)})
        n+=1
    for malformed in [(83,5),(5,5)]:
        try:
            pack(malformed,coordinates,len(coordinates))
        except ValueError:
            pass
        else:
            raise AssertionError('ambiguous posting order admitted')
    for _ in range(256):
        check_passages(rng)
    print(f'{n} exact projection and citation-order cases and 256 passage union cases; '
          'reversed, duplicate and out-of-span postings rejected')


if __name__=='__main__':
    main()
