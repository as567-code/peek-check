import test from "node:test";
import assert from "node:assert/strict";
import { check, compile, randomBars, yearly } from "../docs/check.mjs";
import { EXAMPLES } from "../docs/examples.mjs";

for (const e of EXAMPLES)
  test(`${e.name}: ${e.ahead === null ? "clean" : `peeks ${e.ahead}`}`, () => {
    for (const seed of [1, 2, 3, 4, 5]) {
      const r = check(compile(e.code), randomBars(260, seed), { seed });
      if (e.ahead === null) assert.equal(r.found, 0, `seed ${seed}`);
      else {
        const far = Math.max(...r.peeks.map((p) => p.ahead));
        assert.ok(e.ahead === Infinity ? far > 20 : far === e.ahead, `seed ${seed}: measured ${far}`);
        assert.ok(r.peeks.some((p) => p.columns.includes("close")));
      }
    }
  });

test("code that returns the wrong thing is an error, and randomness is not called clean", () => {
  assert.throws(() => compile("return 5")(randomBars(50)));
  assert.equal(check(compile("return close.map(() => Math.random())"), randomBars(100)).unstable, true);
});

test("yearly return is right for buy and hold", () => {
  const close = [100, 101, 102, 103, 104];
  assert.ok(Math.abs(yearly([1, 1, 1, 1, 1], close) - (1.04 ** 63 - 1)) < 1e-9);
});
