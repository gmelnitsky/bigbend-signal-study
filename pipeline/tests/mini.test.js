const assert = require("node:assert/strict");
const test = require("node:test");
const { Sim, buildProgram } = require("../sim/core.js");

function corridor(rate, balancing = []) {
  const directions = ["NB", "SB", "EB", "WB"];
  const lights = ["north", "south"].map((id, i) => ({
    id, s: 120 + 200 * i,
    approaches: Object.fromEntries(directions.map(d => [d, { q: rate, L: .15, T: .6, R: .25, nt: 1 }])),
  }));
  const green = Object.fromEntries(directions.flatMap(d => ["L", "T", "R"].map(m => [d + "_" + m, "G"])));
  const programs = Object.fromEntries(lights.map(l => [l.id, { C: 60, off: 0, prog: [{ dur: 60, col: green }] }]));
  const data = { lights, balancing, meta: { right_on_red: false },
    geometry: { end_len: 120, side_len: 90, bay: 30, link_speed: [11], side_speed: { north: 10, south: 10 } } };
  return new Sim(data, { programs }, 42);
}

test("a vehicle crossing into a later link moves only once during a step", () => {
  const sim = corridor(0);
  const source = sim.links.north_SB;
  const car = { id: 1, sf: 1, v: 5, move: "T" };
  assert.ok(sim.place(source, car, source.len - .1));
  sim.step(true);
  const [transferred] = sim.links.south_SB.lanes.flat();
  assert.equal(transferred.id, 1);
  assert.equal(transferred.pos, 0);
});

test("mid-block arrivals, queues and exits conserve vehicle counts", () => {
  const sim = corridor(1000, [
    { link: "north-south", dir: "SB", vph: 400 },
    { link: "north-south", dir: "NB", vph: -300 },
  ]);
  for (let i = 0; i < 900; i++) {
    sim.step(true);
    const waiting = Object.values(sim.pending).reduce((sum, queue) => sum + queue.length, 0);
    assert.equal(sim.nid, waiting + sim.stats.inserted);
    assert.equal(sim.stats.inserted, sim.vehicles() + sim.stats.trips);
  }
  assert.ok(sim.stats.trips > 0 && sim.stats.waitEnter > 0);
});

test("custom programs allocate required vehicle minima and reject an infeasible block", () => {
  const make = (movement, min_green) => ({ movement, min_green, yellow: 4, all_red: 1 });
  const timing = { phases: { 1: make("SB LT", 6), 2: make("NB", 10), 5: make("NB LT", 8), 6: make("SB", 10) },
    splits: { 1: 7, 2: 23, 5: 7, 6: 23 }, main_phases: [1, 2, 5, 6] };
  const model = { sat_flow_per_lane_vph: 1800, x_max: .9 };
  const program = buildProgram(timing, 50, 30, { SB: 1, NB: 1 }, model);
  const green = (key) => program.filter(p => p.col[key] === "G").reduce((sum, p) => sum + p.dur, 0);
  assert.equal(green("NB_T"), 14);
  assert.equal(green("SB_T"), 12);
  assert.throws(() => buildProgram(timing, 50, 27, { SB: 1, NB: 1 }, model), /minimum greens/);
});
