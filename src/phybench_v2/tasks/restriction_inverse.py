"""Independent combinatorial inverse using only measured complete digest sizes.

Distances are on an experimentally calibrated grid; reflection/rotation equivalent.
This developer solver is not an advertised experiment tool.
"""
from collections import Counter
from .restriction_model_v2 import canonical

def reconstruct(length,a_sizes,b_sizes,ab_sizes,limit=10000):
    """Enumerate all maps consistent with three multisets, with closure pruning."""
    length=int(length);a_count=Counter(map(int,a_sizes));b_count=Counter(map(int,b_sizes));gaps=Counter(map(int,ab_sizes))
    na,nb=len(a_sizes),len(b_sizes);answers=set()
    def visit(position,aa,bb,last_a,last_b,first_b,remaining,ac,bc):
        if len(answers)>limit:raise ValueError('candidate space exceeds declared prototype limit')
        if sum(remaining.values())==1:
            gap=next(iter(remaining))
            if position+gap!=length or len(aa)!=na or len(bb)!=nb:return
            if ac!=Counter([length-last_a]) or bc!=Counter([length-last_b+first_b]):return
            answers.add(canonical(length,aa,bb));return
        for gap in tuple(remaining):
            end=position+gap
            if end>=length:continue
            nxt=remaining.copy();nxt[gap]-=1
            if not nxt[gap]:del nxt[gap]
            if len(aa)<na and ac[end-last_a]:
                a2=ac.copy();a2[end-last_a]-=1
                if not a2[end-last_a]:del a2[end-last_a]
                visit(end,aa+(end,),bb,end,last_b,first_b,nxt,a2,bc)
            if len(bb)<nb:
                if not bb:visit(end,aa,bb+(end,),last_a,end,end,nxt,ac,bc)
                elif bc[end-last_b]:
                    b2=bc.copy();b2[end-last_b]-=1
                    if not b2[end-last_b]:del b2[end-last_b]
                    visit(end,aa,bb+(end,),last_a,end,first_b,nxt,ac,b2)
    visit(0,(0,),(),0,0,0,gaps,a_count,b_count)
    return sorted(answers)
