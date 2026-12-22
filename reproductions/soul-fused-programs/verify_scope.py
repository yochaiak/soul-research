"""Exhaustively check the exact compressed scope on small integer envelopes."""

from random import Random

from recipe_scope import irreplaceable_cuts,residue_system


def main():
    seed = Random(153937)
    checks = 0
    radius = 12
    domain = range(-radius,radius+1)
    for _ in range(256):
        x,y = (seed.choice(domain) for _ in range(2))
        grid,cuts = [],[]
        for _ in range(seed.randrange(1,10)):
            a,b = seed.randint(-6,6),seed.randint(-6,6)
            grid.append(((-a*x-b*y,a,b),1<<seed.randrange(1,6)))
            cuts.append((a,b,a*x+b*y+seed.randrange(0,30)))
        reduced = residue_system(grid,radius)
        planar = irreplaceable_cuts(cuts+cuts[:2],radius)
        for a in domain:
            for b in domain:
                assert reduced.allows(a,b) == all((c+u*a+v*b)%m==0 for (c,u,v),m in grid)
                assert all(u*a+v*b<=c for u,v,c in planar)==all(u*a+v*b<=c for u,v,c in cuts)
                checks += 2
    try:
        residue_system([((1,2,2),2)],radius)
    except ValueError:
        pass
    else:
        raise AssertionError('an inconsistent residue was accepted')
    print(f'{checks:,} exact scope checks and one inconsistent-grid refusal')


if __name__=='__main__':
    main()
