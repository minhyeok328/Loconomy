import { expect, test } from "vitest";
import { isReady } from "../../src/lib/status";

test("only the expected readiness response is ready", () => {
  expect(isReady({status: "ready"})).toBe(true);
  expect(isReady({status: "ok"})).toBe(false);
  expect(isReady({status: "unavailable"})).toBe(false);
  expect(isReady(null)).toBe(false);
});
