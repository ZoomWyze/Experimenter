"""Pure display formatting used identically by RTX and mapping tests."""
def lines(state):
    latest={r['instrument']:r for r in state.get('displayed',[])}
    def v(k,n):return f"{latest[k]['value']:.{n}f}" if k in latest else '--'
    return dict(pressure_flow=(v('pressure',2)+' bar',v('feed_flow',1)+' mL/min',v('feed_conductivity',3)+' mS/cm feed'),chemistry_balance=(v('permeate_conductivity',3)+' mS/cm permeate',v('collection_mass',3)+' g',v('collection_time',2)+' min'))
