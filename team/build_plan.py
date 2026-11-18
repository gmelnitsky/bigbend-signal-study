# builds plan.html (concise plan + swimlane flowchart)
W,H=1240,700
cols=[150,410,670,930]; CW=240; BW=220
lanes=[('Ross','presents',80,250),('Michael + Noah','present',260,430),('Gavi + Diego','no talk · bigger job',440,690)]
cy=[165,345,525]
phase=[('Nov 12–17','Set up','Nov 17: data gate'),('Nov 18–23','First results + slides','Nov 22 deck · Nov 23 rehearsal'),
       ('Nov 24 – Dec 3','Present','slot TBD (Canvas, Nov 3)'),('Dec 4–13','Report','Dec 7 freeze · Dec 10 drafts')]
box={
(0,0):['Literature review','Webster, Allsop, TRANSYT,','MAXBAND, survey, SUMO:','pros & cons of each'],
(0,1):['Intro + related-work','slides','(opening, ~5 min)'],
(0,2):['PRESENT: opening','the problem, why it’s hard,','prior approaches'],
(0,3):['Write: Abstract, Intro,','Related work, References','+ README rerun test'],
(1,0):['Model on real data','offset-wrap fix','send data template +','plan-file format'],
(1,1):['Optimize the corridor','solver comparison (Study 2)','model + results slides','own the slide deck'],
(1,2):['PRESENT: model + results','sensitivity tests,','constraint multipliers'],
(1,3):['Write: Technical details,','Results, Discussion','freeze numbers Dec 7'],
(2,0):['Collect corridor data','counts, distances, lanes','ask City for current timing','build SUMO network'],
(2,1):['Plan → SUMO pipeline','run every plan, several seeds','SUMO baselines','rehearsal question list'],
(2,2):['Study 1:','simulator-in-the-loop','vs. formula model'],
(2,3):['Write: Data + Setup','assemble + edit report','code package + README'],
}
bh=104
def B(l,c):
    x=cols[c]+10; y=cy[l]-bh/2; return x,y
S=[]
a=S.append
a(f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica,Arial,sans-serif">')
a('<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#222"/></marker>'
  '<marker id="arR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#b3261e"/></marker></defs>')
# phase headers
for c,(d,n,m) in enumerate(phase):
    x=cols[c]
    a(f'<rect x="{x}" y="4" width="{CW}" height="66" rx="6" fill="#1f3b73"/>')
    a(f'<text x="{x+CW/2}" y="26" fill="#fff" font-size="15" font-weight="bold" text-anchor="middle">{n}</text>')
    a(f'<text x="{x+CW/2}" y="44" fill="#dfe6f5" font-size="12.5" text-anchor="middle">{d}</text>')
    a(f'<text x="{x+CW/2}" y="61" fill="#ffd27a" font-size="11.5" text-anchor="middle">{m}</text>')
    if c<3: a(f'<path d="M{x+CW+2},37 L{x+CW+16},37" stroke="#1f3b73" stroke-width="3" marker-end="url(#ar)"/>')
# lanes
fills=['#f4f6fb','#eef3ec','#fbf3e6']; strokes=['#9fb0d6','#9cc19a','#d9b27a']
for i,(nm,tag,y0,y1) in enumerate(lanes):
    a(f'<rect x="2" y="{y0}" width="{W-4}" height="{y1-y0}" rx="8" fill="{fills[i]}" stroke="{strokes[i]}" stroke-width="{3 if i==2 else 1.2}"/>')
    a(f'<text x="72" y="{cy[i]-6}" font-size="17" font-weight="bold" text-anchor="middle" fill="#111">{nm}</text>')
    col='#b3261e' if i==2 else '#2a6f3a'
    a(f'<text x="72" y="{cy[i]+15}" font-size="11.5" font-weight="bold" text-anchor="middle" fill="{col}">{tag.upper()}</text>')
# boxes
for (l,c),lines in box.items():
    x,y=B(l,c); pres=lines[0].startswith('PRESENT')
    a(f'<rect x="{x}" y="{y}" width="{BW}" height="{bh}" rx="7" fill="{"#fff8d6" if pres else "#fff"}" stroke="#333" stroke-width="1.3"/>')
    n=len(lines); y0=cy[l]-(n-1)*9.5
    for k,t in enumerate(lines):
        a(f'<text x="{x+BW/2}" y="{y0+k*19+5}" font-size="{14.5 if k==0 else 12.8}" font-weight="{"bold" if k==0 else "normal"}" text-anchor="middle" fill="#111">{t}</text>')
top=lambda l:cy[l]-bh/2; bot=lambda l:cy[l]+bh/2
def arrow(d,lab,lx,ly,red=False,anchor='start',rot=None):
    col='#b3261e' if red else '#222'
    a(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{2.6 if red else 1.7}" marker-end="url(#{"arR" if red else "ar"})"/>')
    tr=f' transform="rotate({rot},{lx},{ly})"' if rot is not None else ''
    for k,t in enumerate(lab):
        a(f'<text x="{lx}" y="{ly+k*14}" font-size="11.8" fill="{col}" font-weight="{"bold" if red or k==0 else "normal"}" text-anchor="{anchor}"{tr}>{t}</text>')
c=lambda i:cols[i]+CW/2
# week 1
arrow(f'M{c(0)-70},{bot(0)} L{c(0)-70},{top(1)}',['Nov 15','baseline models'],c(0)-62,bot(0)+30)
arrow(f'M{c(0)-70},{bot(1)} L{c(0)-70},{top(2)}',['Nov 14','data template +','plan format'],c(0)-62,bot(1)+24)
arrow(f'M{cols[0]+10+BW},{cy[2]} L{cols[1]},{cy[2]} L{cols[1]},{cy[1]} L{cols[1]+10},{cy[1]}',[],0,0,red=True)
a(f'<text x="{cols[1]-4}" y="{bot(1)+22}" font-size="11.8" fill="#b3261e" font-weight="bold" text-anchor="end">Nov 17</text>')
a(f'<text x="{cols[1]-4}" y="{bot(1)+36}" font-size="11.8" fill="#b3261e" font-weight="bold" text-anchor="end">data + network</text>')
a(f'<text x="{cols[1]-4}" y="{bot(1)+50}" font-size="11" fill="#b3261e" text-anchor="end">MAIN GATE</text>')
# week 2
arrow(f'M{c(1)},{bot(0)} L{c(1)},{top(1)}',['Nov 21','slides → deck'],c(1)+8,bot(0)+30)
arrow(f'M{c(1)+45},{bot(1)} L{c(1)+45},{top(2)}',['Nov 18','optimized','plans'],c(1)+53,bot(1)+22)
arrow(f'M{c(1)-45},{top(2)} L{c(1)-45},{bot(1)}',['Nov 20','SUMO','results'],c(1)-37,bot(1)+22)
# week 3
arrow(f'M{c(2)},{top(2)} L{c(2)},{bot(1)}',['Nov 30','Study 1 results'],c(2)+8,bot(1)+30)
# report: bus on right
bx=1196
a(f'<path d="M{cols[3]+10+BW},{cy[0]} L{bx},{cy[0]} L{bx},{cy[2]-20}" fill="none" stroke="#222" stroke-width="1.7"/>')
a(f'<path d="M{cols[3]+10+BW},{cy[1]} L{bx},{cy[1]}" fill="none" stroke="#222" stroke-width="1.7"/>')
a(f'<path d="M{bx},{cy[2]-20} L{cols[3]+10+BW},{cy[2]-20}" fill="none" stroke="#222" stroke-width="1.7" marker-end="url(#ar)"/>')
a(f'<text x="{bx+16}" y="{cy[1]+80}" font-size="11.8" font-weight="bold" fill="#222" text-anchor="middle" transform="rotate(-90,{bx+16},{cy[1]+80})">Dec 10: all sections → Gavi + Diego</text>')
# final submit pill
x=cols[3]+10; y=bot(2)+22
a(f'<path d="M{c(3)},{bot(2)} L{c(3)},{y}" stroke="#b3261e" stroke-width="2.6" marker-end="url(#arR)"/>')
a(f'<rect x="{x-6}" y="{y}" width="{BW+12}" height="58" rx="8" fill="#b3261e"/>')
for k,t in enumerate(['Dec 13, 11:59pm · SUBMIT','report PDF → Canvas','code package → TA, cc all']):
    a(f'<text x="{x+BW/2}" y="{y+18+k*16}" font-size="{13 if k==0 else 12}" font-weight="{"bold" if k==0 else "normal"}" fill="#fff" text-anchor="middle">{t}</text>')
# legend
a(f'<rect x="{cols[0]+10}" y="{bot(2)+30}" width="22" height="14" rx="3" fill="#fff8d6" stroke="#333"/><text x="{cols[0]+38}" y="{bot(2)+42}" font-size="12">= presentation</text>')
a(f'<path d="M{cols[0]+150},{bot(2)+37} L{cols[0]+190},{bot(2)+37}" stroke="#222" stroke-width="1.7" marker-end="url(#ar)"/><text x="{cols[0]+198}" y="{bot(2)+42}" font-size="12">= hand-off (date · what)</text>')
a(f'<path d="M{cols[0]+380},{bot(2)+37} L{cols[0]+420},{bot(2)+37}" stroke="#b3261e" stroke-width="2.6" marker-end="url(#arR)"/><text x="{cols[0]+428}" y="{bot(2)+42}" font-size="12" fill="#b3261e">= critical deadline</text>')
a('</svg>')
svg='\n'.join(S)

handoffs=[
('Nov 13','Gavi + Diego → City','Ask for current cycle, splits, offsets (cc group)'),
('Nov 14','Michael + Noah → Gavi + Diego','Data template + plan-file format'),
('Nov 15','Ross → Michael + Noah','Summary of existing models; Webster cycle recipe (baseline)'),
('<b>Nov 17</b>','<b>Gavi + Diego → Michael + Noah</b>','<b>Corridor data + SUMO network (main gate)</b>'),
('Nov 18','Michael + Noah → Gavi + Diego','Optimized plans to simulate'),
('Nov 19','Gavi + Diego → Michael + Noah','Current-timing plan (City or stopwatch)'),
('Nov 20','Gavi + Diego → Michael + Noah','SUMO results for every plan'),
('Nov 21','Ross → Michael + Noah','Intro + related-work slides'),
('Nov 22','Michael + Noah → all','Full deck (rehearse Nov 23; Gavi + Diego send likely questions)'),
('Nov 30','Gavi + Diego → Michael + Noah','Study 1 results (simulator vs. formula)'),
('Dec 7','Michael + Noah → all','Final tables + figures, frozen'),
('Dec 10','Ross, Michael + Noah → Gavi + Diego','Report sections + each person’s Contributions line'),
('Dec 11–12','Gavi + Diego ⇄ all','Draft out Dec 11 → fixes back by Dec 12 noon; Ross does README rerun test'),
('<b>Dec 13</b>','<b>Gavi + Diego → Canvas, TA</b>','<b>Report PDF on Canvas; code to cai.d@wustl.edu, cc all. 11:59pm, no extensions</b>'),
]
rows='\n'.join(f'<tr><td>{d}</td><td>{f}</td><td>{w}</td></tr>' for d,f,w in handoffs)

html=f'''<!doctype html><html><head><meta charset="utf-8"><title>Traffic Light Timing — Project Plan</title>
<style>
@page{{size:Letter landscape;margin:0.45in 0.5in}}
body{{font:10.4pt/1.4 Helvetica,Arial,sans-serif;color:#111;margin:0;background:#fff}}
h1{{font-size:16pt;margin:0}} .sub{{font-size:9.6pt;color:#444;margin:2px 0 8px}}
svg{{width:100%;height:auto;display:block}}
h2{{font-size:12pt;margin:0 0 5px}}
.grid{{display:flex;gap:18px;page-break-before:always}} .grid>div{{flex:1}}
table{{border-collapse:collapse;width:100%;font-size:9.3pt}}
th,td{{border:1px solid #bbb;padding:3px 6px;text-align:left;vertical-align:top}} th{{background:#1f3b73;color:#fff}}
.r td:first-child{{font-weight:bold;white-space:nowrap}}
.tag{{font-size:8pt;font-weight:bold;padding:0 4px;border-radius:3px}} .p{{background:#e3f0e1;color:#2a6f3a}} .n{{background:#f7e1df;color:#b3261e}}
ul{{margin:3px 0;padding-left:17px}} li{{margin:1px 0}}
.box{{border:1px solid #bbb;border-radius:6px;padding:6px 10px;margin-bottom:10px}}
</style></head><body>
<h1>Traffic Light Timing — Project Plan</h1>
<div class="sub">CSE 5403 · Goal: time a row of traffic lights to minimize total waiting, solve it as a nonlinear program, check it in SUMO. Presentation Nov 24 / Dec 1 / Dec 3 (15–20 min) · Report 8–12 pp + code due <b>Dec 13, 11:59pm</b>.</div>
{svg}
<div class="grid"><div>
<h2>Who does what</h2>
<table class="r">
<tr><th>Who</th><th>Job</th><th>Talk</th></tr>
<tr><td>Ross</td><td>Literature review (Webster, TRANSYT, MAXBAND, survey, SUMO) · Abstract, Intro, Related work, References · README rerun test</td><td><span class="tag p">PRESENTS</span><br>opening ~5 min</td></tr>
<tr><td>Michael + Noah</td><td>Theoretical analysis: the model, why it’s nonconvex, optimizer on real data, solver comparison (Study 2), sensitivity + multipliers · Technical details, Results, Discussion · own the slide deck</td><td><span class="tag p">PRESENT</span><br>model + results ~12 min</td></tr>
<tr><td>Gavi + Diego</td><td>Data (counts, distances, lanes, current timing from City) · SUMO network + pipeline · Study 1 (simulator vs. formula) · Data/Setup sections · <b>assemble report, code package + README, submit</b></td><td><span class="tag n">NO TALK</span><br>bigger build + final package</td></tr>
</table>
<div class="box" style="margin-top:10px"><b>Rules</b><ul>
<li>One shared repo/folder; post “sent: &lt;file&gt;” in the chat for every hand-off.</li>
<li>Running late? Say so the day before the hand-off date.</li>
<li>Everyone writes their own Contributions line (Project.pdf: missing it “may lower the scores of all team members”).</li>
</ul></div>
<div class="box"><b>Still to decide</b><ul>
<li>Corridor: Hampton Ave (data exists) or count one near campus?</li>
<li>AM peak, PM peak, or both? · Left-turn arrows now or future work?</li>
<li>Objective: delay only, or delay + stops?</li>
</ul></div>
</div><div>
<h2>Hand-offs</h2>
<table class="r"><tr><th>By</th><th>From → To</th><th>What</th></tr>
{rows}
</table>
</div></div>
</body></html>'''
open('plan.html','w').write(html)
print('ok')
