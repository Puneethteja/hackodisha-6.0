import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { evaluateRules, type Ruleset, type SessionState } from "./rules_evaluator.ts";

interface EmergencyCase {
  id: number;
  description: string;
  expected_label: string;
  input: SessionState;
  expected_rules: string[];
  expected_level: "red" | "amber" | "none";
}

const here = path.dirname(fileURLToPath(import.meta.url));
const dataDir = path.resolve(here, "..", "data");

const ruleset = JSON.parse(
  fs.readFileSync(path.join(dataDir, "rules_r1_r7.json"), "utf8"),
) as Ruleset;
const cases = JSON.parse(
  fs.readFileSync(path.join(dataDir, "emergency_cases_17.json"), "utf8"),
) as EmergencyCase[];

let passed = 0;
for (const c of cases) {
  const res = evaluateRules(c.input, ruleset);
  assert.deepEqual(
    [...res.fired].sort(),
    [...c.expected_rules].sort(),
    `Case ${c.id} (${c.description}) rule mismatch`,
  );
  assert.equal(res.level, c.expected_level, `Case ${c.id} (${c.description}) level mismatch`);
  passed += 1;
}

// Extra edge-case guards (missing slots, invalid types, BREATHLESS without severity)
assert.deepEqual(evaluateRules({ signs: ["BREATHLESS"] }, ruleset), { fired: ["R3"], level: "red" });
assert.deepEqual(evaluateRules({ signs: ["PAIN"], location: "stomach", severity: "4" }, ruleset), {
  fired: [],
  level: "none",
});
assert.deepEqual(evaluateRules({ signs: ["PAIN"], location: "stomach" }, ruleset), {
  fired: [],
  level: "none",
});

console.log(`TS Emergency rules: ${passed}/${cases.length} (+ 3 edge-case checks passed)`);
