import { expect, test } from "vitest";
import { formatDate, moment } from "./lib/dates";
import { percent } from "./features/portfolio/format";

test("numbers and dates are written in one way", () => {
  expect(formatDate("2026-01-13")).toBe("13 Jan 2026");
  expect(moment("2026-01-13T14:05:00")).toBe("13 Jan 2026, 14:05");
  expect(percent(-0.00001)).not.toContain("−");
  expect(percent(-0.0146)).toContain("−1.5%");
});
