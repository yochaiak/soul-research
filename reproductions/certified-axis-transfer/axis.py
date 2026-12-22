"""Reconstruct a quadratic coordinate from certified output slices."""
from functools import lru_cache
from math import isqrt


KNOTS = (0, 1, -1, 2, -2, 3, -3)


def divide(n, d):
    q, rem = divmod(n, d)
    return None if rem else q


@lru_cache(maxsize=128)
def cube(n):
    if n < 0:
        root = cube(-n)
        return None if root is None else -root
    lo, hi = 0, 1 << ((n.bit_length()+2)//3)
    while lo <= hi:
        point = (lo+hi)//2
        value = point*point*point
        if value==n:
            return point
        if value>n:
            hi=point-1
        else:
            lo=point+1
    return None


def axis_data(get, axis):
    if axis==0:
        values=tuple(get((x,0)) for x in KNOTS)
    else:
        values=tuple(get((0,y)) for y in KNOTS)
    return axis_values(values)


def axis_values(values):
    f,p1,m1,p2,m2,p3,m3=values
    e1,e2,e3=p1+m1-2*f,p2+m2-2*f,p3+m3-2*f
    o1,o2,o3=p1-m1,p2-m2,p3-m3
    r6=divide(e3-6*e2+15*e1,720)
    r5=divide(o3-4*o2+5*o1,240)
    r4=divide(e2-4*e1,24)
    r3=divide(o2-2*o1,12)
    if None in (r6,r5,r4,r3):
        return None
    return values,(r6,r5,r4-5*r6,r3-5*r5,divide(e1,2))


def known_cubic(coefs):
    return len(coefs)==4 and coefs[3]>0 and coefs[2]**2<3*coefs[3]*coefs[1]


def response(coefs, z):
    f,b,d,a=coefs
    return ((a*z+d)*z+b)*z+f


def axis_coordinate(data, template, verify_axis=True):
    if data is None:
        return None
    values,(r6,r5,r4,r3,e1)=data
    _,_,q,a=template
    if r6:
        ratio=divide(r6,a)
        k=None if ratio is None else cube(ratio)
        if not k:
            return None
        m=divide(r5,3*a*k*k)
        if m is None:
            return None
        c=divide(r4-3*a*k*m*m-q*k*k,3*a*k*k)
    elif r5 or r4:
        return None
    elif r3:
        ratio=divide(r3,a)
        m=None if ratio is None else cube(ratio)
        if not m or e1 is None:
            return None
        k=0
        c=divide(e1-q*m*m,3*a*m*m)
    else:
        # A constant axis does not recover the intercept. The other axis can.
        return (0,0,None) if all(v==values[0] for v in values) else None
    if c is None or verify_axis and any(response(template,c+x*(m+k*x))!=v
                                        for x,v in zip(KNOTS,values,strict=True)):
        return None
    return k,m,c


def axis_candidates(x_data, y_data, templates, verify_axis=True):
    """A refutation can filter one task, with no persistent label inference."""
    for template in templates:
        x_axis=axis_coordinate(x_data,template,verify_axis)
        if x_axis is None:
            yield None
            continue
        y_axis=axis_coordinate(y_data,template,verify_axis)
        if y_axis is None:
            yield None
            continue
        a,d,fx=x_axis
        c,e,fy=y_axis
        f=fy if fx is None else fx
        if f is None or (fy is not None and f!=fy) or not (a or c) or a*c<0:
            yield None
            continue
        b=isqrt(4*a*c)
        if b*b!=4*a*c or a and not (2*a*e-b*d or 2*a*e+b*d) or not a and not d:
            yield None
            continue
        if response(template,f)!=x_data[0][0] or response(template,f)!=y_data[0][0]:
            yield None
            continue
        yield f,d,e,a,b,c


def predictor(template, a6):
    f,d,e,a,b,c=a6
    t0,t1,t2,t3=template

    def predict(point):
        x,y=point
        q=f+x*(d+a*x+b*y)+y*(e+c*y)
        return ((t3*q+t2)*q+t1)*q+t0

    return predict


def complete(authority, template, candidate, certificate):
    f,d,e,a,b,c=candidate
    if b:
        value=authority((1,1))
        z=f+d+e+a+c
        if response(template,z+b)!=value:
            b=-b
            if response(template,z+b)!=value:
                return None
    if (2*a*e-b*d if a else d)==0:
        return None
    run=predictor(template,(f,d,e,a,b,c))
    if all(run(point)==authority(point) for point in certificate):
        return run


def complete_samples(values, cross, template, candidate, certificate, compiled=None):
    f,d,e,a,b,c=candidate
    if b:
        z=f+d+e+a+c
        if response(template,z+b)!=cross:
            b=-b
            if response(template,z+b)!=cross:
                return None
    if (2*a*e-b*d if a else d)==0:
        return None
    coefficients=(f,d,e,a,b,c)
    if compiled is not None:
        return predictor(template,coefficients) if compiled(*coefficients,values) else None
    run=predictor(template,coefficients)
    if all(run(point)==out for point,out in zip(certificate,values,strict=True)):
        return run


def compile_checks(templates, certificate):
    """Specialize fixed grid arithmetic without access to observed values."""
    result=[]
    for t0,t1,t2,t3 in templates:
        lines=['def check(f,d,e,a,b,c,values):']
        for i,(x,y) in enumerate(certificate):
            terms=['f']
            for scale,name in ((x,'d'),(y,'e'),(x*x,'a'),(x*y,'b'),(y*y,'c')):
                if scale:
                    terms.append(name if scale==1 else f'({scale}*{name})')
            lines.append(f'    z={"+".join(terms)}')
            lines.append(f'    if (({t3}*z+({t2}))*z+({t1}))*z+({t0})!=values[{i}]: return False')
        lines.append('    return True')
        scope={'__builtins__':{}}
        exec('\n'.join(lines),scope)
        result.append(scope['check'])
    return tuple(result)
