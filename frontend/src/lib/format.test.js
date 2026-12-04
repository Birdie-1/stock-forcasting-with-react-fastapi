import { describe, expect, it } from 'vitest';
import { formatBaht, formatDateTime, formatShortDate, formatShortDateTime } from './format';

describe('format', () => {
  it('formats short Thai dates', () => {
    expect(formatShortDate('2024-01-05')).toBe('5 ม.ค.');
  });

  it('treats API timestamps as UTC and shows them in Bangkok time', () => {
    // 20:30 UTC on Jan 31 is 03:30 on Feb 1 in Bangkok.
    expect(formatShortDateTime('2026-01-31 20:30:00')).toContain('1 ก.พ.');
    expect(formatShortDateTime('2026-01-31 20:30:00')).toContain('03:30');
    expect(formatDateTime('2026-01-31 20:30:00')).toContain('3:30:00');
  });

  it('formats baht with thousands separators', () => {
    expect(formatBaht(1234567)).toBe('฿1,234,567');
  });

  it('shows satang with two decimals, and none for whole amounts', () => {
    expect(formatBaht(4.5)).toBe('฿4.50');
    expect(formatBaht(78082.9)).toBe('฿78,082.90');
    expect(formatBaht(52)).toBe('฿52');
  });
});
