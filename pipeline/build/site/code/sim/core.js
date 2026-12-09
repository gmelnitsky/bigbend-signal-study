/* Big Bend mini-simulator: a small, browser-sized traffic simulation of our corridor.
   Written for this project (not SUMO code). Same ingredients as our SUMO model, simplified:
   - corridor from data.json: 4 signals at real spacing, measured volumes + turn shares, approach lanes, left-turn bays
   - cars follow the Krauss car-following rule (SUMO's default model, Krauss 1998), one update per simulated second
   - saved signals use the exported phase states; custom plans use the County ring sequence
   - delay combines lost driving time and waiting to enter this simplified network
   Works in the browser (window.MiniSim) and in Node (module.exports) for validation against SUMO. */
(function (root) {
  "use strict";
  const DIRS = ["NB", "SB", "EB", "WB"];
  const OPP = { NB: "SB", SB: "NB", EB: "WB", WB: "EB" };
  const HEAD = { NB: { T: "NB", L: "WB", R: "EB" }, SB: { T: "SB", L: "EB", R: "WB" }, EB: { T: "EB", L: "NB", R: "SB" }, WB: { T: "WB", L: "SB", R: "NB" } };
  const VLEN = 5.0, MINGAP = 2.5, ACC = 2.6, DEC = 4.5, SIGMA = 0.5, TAU = 1.0;

  function rng(seed) { let a = seed >>> 0; return function () { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function poisson(lam, r) { let L = Math.exp(-lam), k = 0, p = 1; do { k++; p *= r(); } while (p > L); return k - 1; }

  /* ---------- signal programs: port of src/nema.py ---------- */
  function moves(desc) {
    const prot = {}, perm = new Set(); const re = /(NB|SB|EB|WB)\s*(& LT|LT|RT)?/g; let m;
    while ((m = re.exec(desc))) {
      const a = m[1], k = (m[2] || "").trim(); prot[a] = prot[a] || new Set();
      if (k === "LT") prot[a].add("L"); else if (k === "RT") prot[a].add("R");
      else if (k === "& LT") { prot[a].add("L"); prot[a].add("T"); prot[a].add("R"); }
      else { prot[a].add("T"); prot[a].add("R"); perm.add(a); }
    }
    return { prot, perm };
  }
  const RANK = { r: 0, y: 1, g: 2, G: 3 };
  const better = (a, b) => (RANK[a || "r"] >= RANK[b] ? a : b);
  function leftOnly(desc) { const m = /(NB|SB|EB|WB)\s*LT/.exec(desc); return m && desc.indexOf("& LT") < 0 ? m[1] : null; }

  function allocateGreens(group, available, weights, phases) {
    if (available + 1e-7 < group.reduce((sum, n) => sum + phases[n].min_green, 0))
      throw new Error("the selected split is too short for the documented minimum greens");
    const greens = {};
    let remaining = group.slice();
    while (remaining.length) {
      const scale = available / remaining.reduce((sum, n) => sum + weights[n], 0);
      const binding = remaining.filter((n) => scale * weights[n] < phases[n].min_green - 1e-7);
      if (!binding.length) {
        for (const n of remaining) greens[n] = scale * weights[n];
        break;
      }
      for (const n of binding) {
        greens[n] = phases[n].min_green;
        available -= greens[n];
      }
      remaining = remaining.filter((n) => !binding.includes(n));
    }
    return greens;
  }

  function buildProgram(T, C, mainBlock, leftDemand, model) {
    const ph = T.phases, sp = {}; for (const k in T.splits) sp[+k] = T.splits[k];
    const mainSet = new Set(T.main_phases.map(Number));
    const clr = (n) => ph[n].yellow + (ph[n].all_red || 0);
    const rings = {};
    for (const [r, ids] of [[1, [1, 2, 3, 4]], [2, [5, 6, 7, 8]]]) {
      const seq = ids.filter((n) => sp[n] !== undefined); let t = 0; const tl = [];
      for (const [group, block] of [[seq.filter((n) => mainSet.has(n)), mainBlock], [seq.filter((n) => !mainSet.has(n)), C - mainBlock]]) {
        if (!group.length) { tl.push([t, t + block, null]); t += block; continue; }
        const avail = block - group.reduce((s, n) => s + clr(n), 0);
        if (avail <= 0) throw new Error("block shorter than its clearances");
        const share = {}; group.forEach((n) => (share[n] = Math.max(sp[n] - clr(n), 0.1)));
        let green = allocateGreens(group, avail, share, ph);
        if (leftDemand && group.length > 1) {
          const fixed = {};
          group.forEach((n) => { const a = leftOnly(ph[n].movement); if (a) { const need = ((leftDemand[a] || 0) * C) / (model.sat_flow_per_lane_vph * model.x_max);
            fixed[n] = Math.max(ph[n].min_green, Math.min(need, green[n])); } });
          const rest = group.filter((n) => fixed[n] === undefined);
          if (Object.keys(fixed).length && rest.length) {
            const left = avail - Object.values(fixed).reduce((s, x) => s + x, 0);
            green = Object.assign({}, fixed, allocateGreens(rest, left, share, ph));
          }
        }
        group.forEach((n) => { const d = clr(n) + green[n]; tl.push([t, t + d, n]); t += d; });
      }
      rings[r] = tl;
    }
    const stateAt = (r, t) => { for (const [s, e, n] of rings[r]) if (s <= t && t < e) { if (n === null) return null;
      const y = ph[n].yellow, ar = ph[n].all_red || 0; return [n, t < e - y - ar ? "G" : t < e - ar ? "y" : "r"]; } return null; };
    const pts = new Set([0, C]);
    for (const r in rings) for (const [s, e, n] of rings[r]) { pts.add(s); pts.add(e); if (n !== null) { pts.add(e - ph[n].yellow - (ph[n].all_red || 0)); pts.add(e - (ph[n].all_red || 0)); } }
    const P = [...pts].filter((p) => p >= 0 && p <= C).sort((a, b) => a - b); const out = [];
    for (let i = 0; i + 1 < P.length; i++) {
      const a = P[i], b = P[i + 1], duration = (Math.round(b * 1000) - Math.round(a * 1000)) / 1000;
      if (!duration) continue;
      const mid = (a + b) / 2, col = {};
      for (const r of [1, 2]) {
        const st = stateAt(r, mid) || stateAt(3 - r, mid); if (!st || st[1] === "r") continue;
        const { prot, perm } = moves(ph[st[0]].movement);
        for (const ap in prot) for (const mv of prot[ap]) col[ap + "_" + mv] = better(col[ap + "_" + mv], st[1]);
        for (const ap of perm) col[ap + "_L"] = better(col[ap + "_L"], st[1] === "G" ? "g" : "y");
      }
      out.push({ dur: duration, col });
    }
    return out;
  }

  /* ---------- the simulation ---------- */
  function Sim(data, plan, seed) {
    this.d = data; this.r = rng(seed || 1); this.t = 0; this.links = {}; this.pending = {}; this.programs = {};
    this.stats = { loss: 0, waitEnter: 0, trips: 0, stops: 0, inserted: 0 }; this.lastCross = {};
    const G = data.geometry, L = data.lights;
    L.forEach((l, i) => {
      for (const d of DIRS) {
        const A = l.approaches[d]; let len, v;
        if (d === "SB") { len = i === 0 ? G.end_len : l.s - L[i - 1].s; v = G.link_speed[Math.max(i - 1, 0)]; }
        else if (d === "NB") { len = i === L.length - 1 ? G.end_len : L[i + 1].s - l.s; v = G.link_speed[Math.min(i, G.link_speed.length - 1)]; }
        else { len = G.side_len; v = G.side_speed[l.id]; }
        const entry = d === "EB" || d === "WB" || (d === "SB" && i === 0) || (d === "NB" && i === L.length - 1);
        this.links[l.id + "_" + d] = { lid: l.id, i, dir: d, len, vmax: v, nt: A.nt, bayStart: len - Math.min(G.bay, len - 20),
          lanes: Array.from({ length: A.nt + 1 }, () => []), A, entry, balance: 0 };
        if (entry) this.pending[l.id + "_" + d] = [];
      }
    });
    for (const b of data.balancing) {             // mid-block flows: into the downstream light's approach
      const [n, s] = b.link.split("-"); const key = (b.dir === "SB" ? s : n) + "_" + b.dir;
      if (this.links[key]) {
        this.links[key].balance = b.vph;
        if (b.vph > 0) this.pending[key] = [];
      }
    }
    this.setPlan(plan);
  }

  Sim.prototype.setPlan = function (plan) {
    this.plan = plan;
    if (plan.programs) {
      this.programs = plan.programs;
      return;
    }
    this.programs = {};
    for (const l of this.d.lights) {
      const T = this.d.timing[l.id], p = plan.lights[l.id], C = p.C || plan.C;
      const ld = {}; for (const d of DIRS) ld[d] = l.approaches[d].q * l.approaches[d].L;
      this.programs[l.id] = { C, off: p.offset, prog: buildProgram(T, C, p.g_main + T.clearance_main, ld, this.d.model) };
    }
  };

  Sim.prototype.signal = function (lid, key, t) {
    const P = this.programs[lid]; let x = (((t - P.off) % P.C) + P.C) % P.C;
    for (const ph of P.prog) { if (x < ph.dur) return ph.col[key] || "r"; x -= ph.dur; } return "r";
  };

  Sim.prototype.chooseMove = function (A) { const u = this.r(); return u < A.L ? "L" : u < A.L + A.T ? "T" : "R"; };

  Sim.prototype.place = function (link, v, pos) {      // put a vehicle on a link at pos (0 = upstream end); false if no room
    const mv = v.move; let lane;
    if (mv === "L") lane = link.nt - 1;
    else { let best = 0, bestGap = -Infinity; for (let k = 0; k < link.nt; k++) { const ln = link.lanes[k]; const last = ln[ln.length - 1];
      const gap = last ? last.pos - pos : 1e9; if (gap > bestGap) { bestGap = gap; best = k; } } lane = best; }
    const ln = link.lanes[lane]; const last = ln.length ? ln[ln.length - 1] : null;
    if (pos === 0 && last && last.pos - VLEN - MINGAP < 0) return false;
    if (pos > 0) { for (const o of ln) if (Math.abs(o.pos - pos) < VLEN + MINGAP + 5) return false; }
    v.pos = pos; v.lane = lane; v.vmax = link.vmax * v.sf; v.v = Math.min(v.v, v.vmax); v.stopT = 0;
    if (pos === 0 || !last) ln.push(v); else { ln.push(v); ln.sort((a, b) => b.pos - a.pos); }
    return true;
  };

  Sim.prototype.newVehicle = function (A) { const sf = Math.min(1.2, Math.max(0.8, 1 + 0.1 * (this.r() + this.r() + this.r() - 1.5) * 2));
    return { move: this.chooseMove(A), v: 0, sf, moving: true, stopT: 0, id: (this.nid = (this.nid || 0) + 1) }; };

  Sim.prototype.canGo = function (link, v) {
    const key = link.dir + "_" + v.move, st = this.signal(link.lid, key, this.t), dist = link.len - v.pos;
    if (st === "G") return true;
    if (st === "y") return (v.v * v.v) / (2 * DEC) > dist - 0.5;
    if (st === "g") {                                   // permissive left: wait for a gap in oncoming traffic
      const opp = this.links[link.lid + "_" + OPP[link.dir]]; if (!opp) return true;
      const ost = this.signal(link.lid, OPP[link.dir] + "_T", this.t);
      if (ost !== "G" && ost !== "y") return true;
      if (this.t - (this.lastCross[link.lid + "_" + OPP[link.dir] + "_T"] || -99) < 2) return false;
      for (let k = 0; k < opp.nt; k++) { const f = opp.lanes[k][0]; if (f && (opp.len - f.pos) < Math.max(f.v * 4, 10)) return false; }
      return dist < 3;
    }
    if (v.move === "R" && this.d.meta.right_on_red && v.stopT >= 2) {   // right turn on red: stop, then go if clear
      const head = HEAD[link.dir].R, conf = this.links[link.lid + "_" + head];
      if (conf) { const cst = this.signal(link.lid, head + "_T", this.t);
        if (cst === "G" || cst === "y") for (let k = 0; k < conf.nt; k++) { const f = conf.lanes[k][0]; if (f && (conf.len - f.pos) < Math.max(f.v * 4, 12)) return false; } }
      return this.t - (this.lastCross[link.lid + "_R"] ?? -99) >= 3;
    }
    return false;
  };

  Sim.prototype.target = function (link, mv) {        // where a vehicle goes after crossing: next approach link or out
    const h = HEAD[link.dir][mv], L = this.d.lights, i = link.i;
    if (h === "SB" && i + 1 < L.length) return this.links[L[i + 1].id + "_SB"];
    if (h === "NB" && i - 1 >= 0) return this.links[L[i - 1].id + "_NB"];
    return null;
  };

  Sim.prototype.step = function (measure) {
    const dt = 1, t = this.t, r = this.r;
    // Queue arrivals until an insertion succeeds, including at mid-block entrances.
    for (const [key, queue] of Object.entries(this.pending)) {
      const link = this.links[key], rate = link.entry ? link.A.q : link.balance;
      const count = poisson(rate * dt / 3600, r);
      for (let k = 0; k < count; k++) queue.push(this.newVehicle(link.A));
      const position = link.entry ? 0 : link.len * 0.4;
      while (queue.length && this.place(link, queue[0], position)) {
        queue.shift();
        this.stats.inserted++;
      }
    }
    // 2. move every vehicle (front to back in each lane), cross the stop line when the signal allows
    for (const key in this.links) {
      const link = this.links[key], bay = link.nt;
      for (let k = 0; k <= link.nt; k++) {
        const lane = link.lanes[k];
        for (let j = 0; j < lane.length; j++) {
          const v = lane[j], lead = j > 0 ? lane[j - 1] : null;
          if (v.movedAt === t) continue;
          let gap = 1e9, vl = 0;
          if (lead) { gap = lead.pos - VLEN - MINGAP - v.pos; vl = lead.v; }
          if (k !== bay && v.move === "L" && v.pos >= link.bayStart - 1) {     // move into the left-turn bay if it has room
            const bl = link.lanes[bay], blast = bl[bl.length - 1];
            if (!blast || blast.pos - VLEN - MINGAP > link.bayStart) { lane.splice(j, 1); v.lane = bay; v.pos = Math.max(v.pos, link.bayStart);
              bl.push(v); j--; continue; }
            gap = Math.min(gap, link.bayStart - 0.5 - v.pos); vl = 0;
          }
          let go = false;
          if (!lead && (k === bay || v.move !== "L")) {
            const dist = link.len - v.pos;
            if (dist < 60) { go = this.canGo(link, v); if (!go) { gap = Math.min(gap, dist - 0.5); vl = 0; } }
          }
          const vs = vl + (gap - vl * TAU) / ((v.v + vl) / (2 * DEC) + TAU);
          let vn = Math.min(v.v + ACC * dt, v.vmax, Math.max(vs, 0));
          vn = Math.max(0, vn - SIGMA * ACC * dt * r() * (vn > 0.5 ? 1 : 0));
          const previousPosition = v.pos;
          v.movedAt = t;
          if (measure && v.v > 0.5 && vn <= 0.1) this.stats.stops++;
          v.stopT = vn <= 0.1 ? v.stopT + dt : 0; v.v = vn; v.pos += vn * dt;
          if (v.pos >= link.len) {
            if (!go && !lead && (k === bay || v.move !== "L")) go = this.canGo(link, v);
            const tgt = go ? this.target(link, v.move) : null;
            let ok = go;
            if (go && tgt) {
              // Preserve the sampled route if the downstream lane is full.
              if (v.next === undefined) {
                const leaves = tgt.balance < 0 && r() < -tgt.balance / (tgt.A.q - tgt.balance);
                v.next = leaves ? null : { move: this.chooseMove(tgt.A), sf: v.sf, id: v.id };
              }
              if (v.next) {
                v.next.v = v.v;
                v.next.movedAt = t;
                ok = this.place(tgt, v.next, 0);
              }
            }
            if (ok) {
              lane.splice(j, 1); j--;
              this.lastCross[link.lid + "_" + link.dir + "_" + v.move] = t;
              if (v.move === "R") this.lastCross[link.lid + "_R"] = t;
              if (measure && (!tgt || v.next === null)) this.stats.trips++;
            }
            else { v.pos = link.len - 0.01; v.v = 0; }
          }
          if (measure) this.stats.loss += dt - Math.max(0, Math.min(v.pos, link.len) - previousPosition) / v.vmax;
        }
      }
    }
    if (measure) for (const key in this.pending) this.stats.waitEnter += this.pending[key].length * dt;
    this.t += dt;
  };

  Sim.prototype.vehicles = function () { let n = 0; for (const k in this.links) for (const ln of this.links[k].lanes) n += ln.length; return n; };

  /* run warm-up + measured hour without drawing; returns delay in vehicle-hours per hour */
  function runHeadless(data, plan, seed, opts) {
    const s = new Sim(data, plan, seed), W = opts?.warmup ?? data.meta.warmup_s, M = opts?.measure ?? data.meta.measure_s;
    for (let k = 0; k < W; k++) s.step(false);
    for (let k = 0; k < M; k++) s.step(true);
    const h = M / 3600;
    return { delay: (s.stats.loss + s.stats.waitEnter) / 3600 / h, stops: s.stats.stops, trips: s.stats.trips / h, inserted: s.stats.inserted };
  }

  const api = { Sim, buildProgram, runHeadless };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.MiniSim = api;
})(typeof self !== "undefined" ? self : this);
