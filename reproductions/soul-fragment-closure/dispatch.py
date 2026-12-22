"""Project learned guard inequalities onto a pair of upcoming commands exactly."""

from itertools import product

from parametric import RESIDENT

ALPHABET = (*range(-16,0),*range(1,17))
SIZE = len(ALPHABET)


def prefix_constraints(recipe):
    # Each row is a*x+b*y <= c+p*k+q*l, with p and q the first commands.
    yield 0,1,RESIDENT,0,0
    yield 0,-1,RESIDENT,0,0
    for coefficients,lo,hi in recipe.guards:
        if not any(coefficients[4:]):
            a,b,p,q = coefficients[:4]
            yield a,b,hi,-p,-q
            yield -a,-b,-lo,p,q


def project_y(constraints):
    """Eliminate the second resident over its declared real interval."""
    lower,upper,result = [],[],[]
    for a,b,c,p,q in constraints:
        if b>0:
            upper.append((a,b,c,p,q))
        elif b<0:
            lower.append((a,b,c,p,q))
        else:
            result.append((a,c,p,q))
    for a,b,c,p,q in upper:
        for x,y,z,u,v in lower:
            result.append((b*x-y*a,b*z-y*c,b*u-y*p,b*v-y*q))
    return tuple(dict.fromkeys(result))


def possible(inequalities,p,q):
    # Bounds are kept as numerator/positive-denominator pairs. Exact
    # cross-products determine whether a common real first resident exists.
    low,low_den,high,high_den = -RESIDENT,1,RESIDENT,1
    for a,c,k,l in inequalities:
        z = c+k*p+l*q
        if a>0:
            if z*high_den < high*a:
                high,high_den = z,a
        elif a<0:
            if (-z)*low_den > low*(-a):
                low,low_den = -z,-a
        elif z<0:
            return False
        if low*high_den > high*low_den:
            return False
    return True


def emit_dispatch(path, programs):
    recipes = sorted(programs,key=lambda program:(program.shape[0],-program.length))
    assert 0<len(recipes)<=64
    tests = tuple(project_y(prefix_constraints(r)) for r in recipes)
    masks = []
    for p,q in product(ALPHABET,repeat=2):
        masks.append(sum((1<<i) for i,guards in enumerate(tests) if possible(guards,p,q)))
    classes = [0]*49
    for i,r in enumerate(recipes):
        a,b = r.shape[0]
        classes[7*a+b] |= 1<<i
    with (path/'dispatch_index.rs').open('w') as out:
        print(f'const FIRST_PAIR_MASKS: [u64;{SIZE*SIZE}] = {masks};',file=out)
        print(f'const PREFIX_CLASS_MASKS: [u64;49] = {classes};',file=out)
    return dict(firstCommandPairs=len(masks),populatedCommandPairs=sum(m!=0 for m in masks),
                projectedInequalities=sum(map(len,tests)),eligiblePairAndProgramSlots=sum(m.bit_count() for m in masks),
                prefixMaskBytes=8*(len(masks)+len(classes)))
