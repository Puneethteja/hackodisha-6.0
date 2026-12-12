/**
 * Kiosk-side TypeScript evaluator for SignalCare draft emergency rules R1-R7.
 * Semantics match scripts/signalcare_reference.py exactly:
 *   - all = logical AND
 *   - any = logical OR
 *   - missing/null slot => condition false
 *   - level = "red" if any red rule fires, else "amber" if any amber rule fires, else "none"
 */

export type AlertLevel = "red" | "amber" | "none";

export type RuleCondition =
  | { all: RuleCondition[] }
  | { any: RuleCondition[] }
  | { sign: string }
  | { slot: string; eq?: string | number | boolean; gte?: number }
  | { failed_attempts_gte: number }
  | { interpreter_button: boolean };

export interface RuleDefinition {
  id: string;
  when: RuleCondition;
  level: Exclude<AlertLevel, "none">;
}

export interface Ruleset {
  version: string;
  clinicianReviewed: boolean;
  rules: RuleDefinition[];
}

export interface SessionState {
  signs?: string[];
  confirmed?: boolean;
  failed_attempts?: number;
  interpreter_button?: boolean;
  [slot: string]: unknown;
}

export interface EvaluationResult {
  fired: string[];
  level: AlertLevel;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function matchCondition(condition: RuleCondition, state: SessionState): boolean {
  if ("all" in condition) {
    return condition.all.every((sub) => matchCondition(sub, state));
  }
  if ("any" in condition) {
    return condition.any.some((sub) => matchCondition(sub, state));
  }
  if ("sign" in condition) {
    const signs = Array.isArray(state.signs) ? state.signs : [];
    return signs.includes(condition.sign);
  }
  if ("slot" in condition) {
    const val = state[condition.slot];
    if (val === null || val === undefined) {
      return false;
    }
    if (condition.eq !== undefined) {
      return val === condition.eq;
    }
    if (condition.gte !== undefined) {
      return isFiniteNumber(val) && val >= condition.gte;
    }
    return false;
  }
  if ("failed_attempts_gte" in condition) {
    const attempts = state.failed_attempts ?? 0;
    return isFiniteNumber(attempts) && attempts >= condition.failed_attempts_gte;
  }
  if ("interpreter_button" in condition) {
    return Boolean(state.interpreter_button ?? false) === Boolean(condition.interpreter_button);
  }
  return false;
}

export function evaluateRules(state: SessionState, ruleset: Ruleset): EvaluationResult {
  const fired: string[] = [];
  let hasRed = false;
  let hasAmber = false;

  for (const rule of ruleset.rules) {
    if (matchCondition(rule.when, state)) {
      fired.push(rule.id);
      if (rule.level === "red") {
        hasRed = true;
      } else if (rule.level === "amber") {
        hasAmber = true;
      }
    }
  }

  const level: AlertLevel = hasRed ? "red" : hasAmber ? "amber" : "none";
  return { fired, level };
}
