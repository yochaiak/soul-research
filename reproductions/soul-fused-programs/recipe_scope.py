"""Compress learned planar interval and integer-grid requirements exactly."""

from dataclasses import dataclass
from fractions import Fraction as Q
from math import gcd, lcm


def bezout(a,b):
    """Return multipliers of two integers whose combination is their positive gcd."""
    u,v,x,y = 1,0,0,1
    while b:
        quotient,a,b = a//b,b,a%b
        u,v,x,y = x,y,u-quotient*x,v-quotient*y
    return (u,v) if a>0 else (-u,-v)


@dataclass(frozen=True)
class Congruence:
    a0: int
    b0: int
    step: int
    a_bits: int
    b_bits: int

    def allows(self,a,b):
        x = a-self.a0
        if x & ((1<<self.a_bits)-1):
            return False
        return not ((b-self.b0-self.step*(x>>self.a_bits)) & ((1<<self.b_bits)-1))


def reduced_basis(origin,first,second):
    a,c = first
    b,d = second
    g = gcd(a,b)
    u,v = bezout(a,b)
    area = abs(a*d-b*c)
    lower = area//g
    step = (u*c+v*d)%lower
    k,reduced_a = divmod(origin[0],g)
    return (reduced_a,(origin[1]-k*step)%lower),(g,step),(0,lower)


def residue_system(conditions, resident):
    origin,first,second = (0,0),(1,0),(0,1)
    for (constant,a,b),modulus in conditions:
        if modulus<1 or modulus&(modulus-1):
            raise ValueError('admission requires binary moduli')
        a0,b0 = origin
        fa,fb = first
        sa,sb = second
        x,y,c = a*fa+b*fb,a*sa+b*sb,constant+a*a0+b*b0
        common = gcd(x,y,modulus)
        if c%common:
            raise ValueError('incompatible signed quarter lattices')
        interval = modulus//common
        if interval==1:
            continue
        x,y,c = x//common,y//common,c//common
        if x%2:
            inverse = pow(x,-1,interval)
            base, cross = (-c*inverse)%interval, (y*inverse)%interval
            origin = a0+base*fa,b0+base*fb
            first,second = (interval*fa,interval*fb),(sa-cross*fa,sb-cross*fb)
        else:
            inverse = pow(y,-1,interval)
            base,cross = (-c*inverse)%interval,(x*inverse)%interval
            origin = a0+base*sa,b0+base*sb
            first,second = (fa-cross*sa,fb-cross*sb),(interval*sa,interval*sb)
        origin,first,second = reduced_basis(origin,first,second)
    a,b = first[0], second[1]
    assert a>0 and b>0 and not a&(a-1) and not b&(b-1)
    if ((resident+origin[0]) >> (a.bit_length()-1))*first[1] + resident+origin[1] >= 1<<127:
        raise ValueError('unrepresentable coupled residue')
    if max(a,b)>=1<<63:
        raise ValueError('unrepresentable coupled residue period')
    return Congruence(*origin,first[1],a.bit_length()-1,b.bit_length()-1)


def half_plane(form, limit):
    constant,a,b = form
    r = limit-constant
    den = lcm(a.denominator,b.denominator,r.denominator)
    a,b,r = int(a*den),int(b*den),int(r*den)
    g = gcd(a,b)
    if g:
        a,b,r = a//g,b//g,r//g
    return a,b,r


def clip(poly,cut):
    a,b,c = cut
    output = []
    for start,end in zip(poly,poly[1:]+poly[:1],strict=True):
        u = a*start[0]+b*start[1]-c
        v = a*end[0]+b*end[1]-c
        if u<=0:
            output.append(start)
        if (u<=0)!=(v<=0):
            fraction = u/(u-v)
            output.append(tuple(x + fraction*(y-x) for x,y in zip(start,end,strict=True)))
    return output


def irreplaceable_cuts(cuts, radius):
    output = list(dict.fromkeys(cuts))
    square = [(Q(-radius),Q(-radius)),(Q(-radius),Q(radius)),
              (Q(radius),Q(radius)),(Q(radius),Q(-radius))]
    index = 0
    while index<len(output):
        corners = square
        for cut in output[:index]+output[index+1:]:
            corners = clip(corners,cut)
        a,b,c = output[index]
        if corners and all(a*x+b*y<=c for x,y in corners):
            output.pop(index)
        else:
            index += 1
    if any(abs(x)>=(1<<63) for cut in output for x in cut):
        raise ValueError('unrepresentable half-plane')
    return tuple(output)
