const SHOP_TIMEZONE = 'Asia/Bangkok';

/** "4 พ.ค." from an ISO date string. */
export const formatShortDate = (isoDate) =>
  new Date(isoDate).toLocaleDateString('th-TH', { month: 'short', day: 'numeric' });

/**
 * The API stores transaction timestamps in UTC without a zone suffix
 * ("2026-01-31 08:15:00"); append "Z" so they parse as UTC.
 */
const parseUtcTimestamp = (timestamp) => new Date(`${timestamp}Z`);

/** Full Thai date and time in the shop's timezone. */
export const formatDateTime = (utcTimestamp) =>
  parseUtcTimestamp(utcTimestamp).toLocaleString('th-TH', { timeZone: SHOP_TIMEZONE });

/** "31 ม.ค. 15:15" in the shop's timezone. */
export const formatShortDateTime = (utcTimestamp) =>
  parseUtcTimestamp(utcTimestamp).toLocaleDateString('th-TH', {
    day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: SHOP_TIMEZONE,
  });

/** "฿1,234" for whole amounts, "฿4.50" when there are satang. */
export const formatBaht = (amount) => {
  const digits = Number.isInteger(amount) ? 0 : 2;
  return `฿${amount.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
};
