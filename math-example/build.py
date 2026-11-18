"""Builds math-example.html from results.json (every number comes from model.py)."""
import json
from model import D, tau, webster_terms, dP, evaluate

R = json.load(open('results.json'))
S = R['sample']; rows = S['rows']
f2 = lambda v: f"{v:.2f}"
def row(i, a, rs): return next(r for r in rs if r['i'] == i and r['a'] == a)

# worked Webster example: light 1, northbound (side street) under the sample plan
nb = row(1, 'NB', rows)
# worked platoon example: light 2 eastbound, sample plan (w2=0) and green wave
eb = row(2, 'EB', rows)
wave = R['wave']; ebw = row(2, 'EB', wave['rows'])
bf, bz = R['best']; bC, bg1, bg2, bw2 = bz
brows = R['best_rows']

def table(rs, total):
    out = ['<table class="t"><tr><th>light</th><th>approach</th><th>$q$ (veh/h)</th><th>green $g$ (s)</th>'
           '<th>$\\lambda=g/C$</th><th>$x$ (how full)</th><th>model</th><th>delay $d$ (s/car)</th><th>$q\\,d$ (veh-h/h)</th></tr>']
    for r in rs:
        nm = {'EB': 'eastbound (main)', 'WB': 'westbound (main)', 'NB': 'northbound (side)', 'SB': 'southbound (side)'}[r['a']]
        out.append(f"<tr><td>{r['i']}</td><td>{nm}</td><td>{r['q']}</td><td>{f2(r['g'])}</td><td>{r['lam']:.3f}</td>"
                   f"<td>{r['x']:.3f}</td><td>{r['kind']}</td><td>{f2(r['d'])}</td><td>{f2(r['vh'])}</td></tr>")
    out.append(f'<tr class="tot"><td colspan="8">Total delay $f$ (vehicle-hours of waiting per hour)</td><td>{f2(total)}</td></tr></table>')
    return '\n'.join(out)

q = D['q']
html = open('template.html').read()
vals = dict(
    tau=f2(tau),
    C=f"{S['C']:.0f}", g1=f"{S['g1']:.0f}", g2=f"{S['g2']:.0f}", side1=f"{S['C']-D['L']-S['g1']:.0f}",
    nb_q=f"{nb['q']}", nb_qs=f"{nb['q']/3600:.4f}", nb_lam=f"{nb['lam']:.3f}", nb_x=f"{nb['x']:.3f}",
    nb_t1=f2(nb['t1']), nb_t2=f2(nb['t2']), nb_d=f2(nb['d']),
    eb_phi=f2(eb['phi']), eb_dp=f2(eb['dp']), eb_t1=f2(eb['t1']), eb_t2=f2(eb['t2']), eb_d=f2(eb['d']),
    eb_green_end=f"{S['g2']:.0f}", eb_int=f2(eb['dp'] * S['g1']),eb_arr_end=f2(eb['phi'] + S['g1']),
    w2w=f"{wave['w2']:.3f}", th2w=f2(wave['w2'] * S['C']), ebw_phi=f2(ebw['phi']), ebw_dp=f2(ebw['dp']), ebw_d=f2(ebw['d']),
    wave_total=f2(wave['total']), sample_total=f2(S['total']),
    sweep_min=f2(min(R['sweep'])), sweep_max=f2(max(R['sweep'])),
    table_sample=table(rows, S['total']), table_best=table(brows, bf),
    bC=f2(bC), bg1=f2(bg1), bg2=f2(bg2), bw2=f"{bw2:.3f}", bth2=f2(bw2 * bC), bf=f2(bf),
    bs1=f2(bC - D['L'] - bg1), bs2=f2(bC - D['L'] - bg2),
    nsucc=str(R['nsucc']), distinct=' and '.join(f"{f2(v)} ({R['counts'][str(round(v,2))]} of the runs)" for v in R['distinct']),
    pct=f"{100*(1-bf/S['total']):.0f}",
)
for k, v in vals.items():
    html = html.replace('{{' + k + '}}', v)
assert '{{' not in html, html[html.index('{{'):html.index('{{') + 40]
open('math-example.html', 'w').write(html)
print('ok')
