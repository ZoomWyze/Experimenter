"""Display-only event mapping; no physics or hidden parameters."""
def product_reading_ids(state):
    """The shared product face shows exactly one of its stored event pages."""
    rows={r['reading_id']:r for r in state.get('displayed',[])}
    native=state.get('native_ids',[]);products=state.get('product_events',[])
    if native and (not products or rows[native[-1]]['sequence']>rows[products[-1]['ids'][-1]]['sequence']):
        return native
    return products[-1]['ids'] if products else []

def lines(state):
    rows={r['reading_id']:r for r in state.get('displayed',[])}
    events=state.get('assays',[]);index=state.get('last_assay');a=next((a for a in events if a['index']==index),None)
    assay=tuple(f"{label} {rows[i]['value']:.4f} AU" for label,i in zip(('protein','zero','endpoint'),a['ids'])) if a else ('NO SAMPLE',)
    latest={r['instrument']:r for r in rows.values()}
    product=(f"{latest['product_volume']['value']:.3f} mL",f"{latest['product_saturation']['value']:.4f} fraction salt") if 'product_volume' in latest and 'product_saturation' in latest else ('NO PRODUCT',)
    native=[rows[i] for i in product_reading_ids(state) if rows[i]['instrument'].startswith('native_')]
    if native:
        product=tuple(f"{r['value']:.{3 if r['instrument']=='native_rate' else 4 if r['instrument']=='native_E_abs' else 2}f} {r['unit']}" for r in native)
        if len(native)==2:product=(*product,'E BELOW QUANTIFICATION')
    return dict(assay=assay,product=product)
