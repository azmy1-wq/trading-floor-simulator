/** The only two ways to write a date on the platform: 13 Jan 2026, and 13 Jan 2026, 14:05. */
const DAY = { day: "numeric", month: "short", year: "numeric" } as const;

export const moment = (value: string) =>
  new Date(value).toLocaleString("en-GB", { ...DAY, hour: "2-digit", minute: "2-digit" });

/** Calendar dates have no time zone: they must not shift by one day. */
export const formatDate = (value: string) => new Date(`${value.slice(0, 10)}T12:00:00`).toLocaleDateString("en-GB", DAY);
