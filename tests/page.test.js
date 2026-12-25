import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { order, outcome, until } from "../web/app.js";

const lap = (n, ms, tyre, age, clean = 1) => [n, ms, tyre, age, clean, 0];
const d = { laps: [lap(5, 90000, "M", 5), lap(6, 90100, "M", 6), lap(7, 90300, "M", 7), lap(8, 99000, "M", 8, 0), lap(9, 88000, "H", 0)], f: { 5: [90000, [90100, 90200, 90300, 90400], [89000, 89000, 89000, 89000], [91000, 91000, 91000, 91000]] } };

test("a forecast is judged on clean laps up to the tyre change", () => {
  assert.equal(until(d, 5), 8);
  assert.deepEqual(outcome(d, 5), { n: 2, model: 50, simple: 200, inside: 2 });
  assert.equal(outcome(d, 6), null);
});
test("every race file is complete", () => {
  const index = JSON.parse(readFileSync("web/data/index.json")), files = readdirSync("web/data").filter((f) => f !== "index.json");
  assert.equal(index.races.length, files.length);
  for (const f of files) {
    const r = JSON.parse(readFileSync(`web/data/${f}`)), rows = order(r, 20);
    assert.ok(rows.length >= 15 && new Set(rows).size === rows.length, f);
    for (const x of r.drivers) for (const q of Object.values(x.f)) for (let k = 0; k < q[1].length; k++) assert.ok(q[2][k] <= q[1][k] && q[1][k] <= q[3][k], `${f} ${x.code}`);
  }
});
