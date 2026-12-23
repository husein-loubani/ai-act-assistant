// The day before the month, as the law and the answers write it.
const DAY = new Intl.DateTimeFormat("en-GB", { dateStyle: "long", timeZone: "UTC" });

export const formatDay = (day: string) => DAY.format(new Date(`${day}T00:00:00Z`));

export const formatSeconds = (seconds: number) =>
  seconds < 0.1 ? "under 0.1 s" : `${seconds.toFixed(1)} s`;

/** Small amounts need more digits: an answer costs a fraction of a cent. */
export const formatUsd = (usd: number) => `$${usd.toFixed(usd < 0.1 ? 4 : 2)}`;

export const formatShare = (share: number) => `${Math.round(share * 100)}%`;
