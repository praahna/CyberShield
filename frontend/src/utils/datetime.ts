/**
 * Centralized Indian Standard Time (Asia/Kolkata, UTC+05:30) formatters.
 *
 * Keeps all output strictly standardised across English, Kannada, and Hindi:
 * - Date:     DD/MM/YYYY             (e.g., 19/12/2026)
 * - DateTime: DD/MM/YYYY, h:mm AM/PM IST (e.g., 19/12/2026, 10:32 PM IST)
 */

const IST_TIMEZONE = 'Asia/Kolkata';

function toDate(input: Date | string | number): Date {
  if (input instanceof Date) return input;
  if (typeof input === 'string') {
    // Treat naive ISO strings from SQLite as UTC before converting to IST
    const normalized =
      /[zZ]|[+-]\d{2}:?\d{2}$/.test(input) || !input.includes('T')
        ? input
        : `${input}Z`;
    return new Date(normalized);
  }
  return new Date(input);
}

/** Format date strictly as DD/MM/YYYY in IST (Asia/Kolkata). */
export function formatIstDate(input: Date | string | number = new Date()): string {
  const dt = toDate(input);
  if (Number.isNaN(dt.getTime())) return '';
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: IST_TIMEZONE,
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).formatToParts(dt);
  const get = (t: string) => parts.find((p) => p.type === t)?.value || '';
  return `${get('day')}/${get('month')}/${get('year')}`;
}

/** Format date & 12-hour time strictly as DD/MM/YYYY, h:mm AM/PM IST. */
export function formatIstDateTime(input: Date | string | number = new Date()): string {
  const dt = toDate(input);
  if (Number.isNaN(dt.getTime())) return '';
  const datePart = formatIstDate(dt);
  const timeParts = new Intl.DateTimeFormat('en-US', {
    timeZone: IST_TIMEZONE,
    hour: 'numeric',
    minute: '2-digit',
    hour12: true,
  }).formatToParts(dt);
  const get = (t: string) => timeParts.find((p) => p.type === t)?.value || '';
  const period = get('dayPeriod').toUpperCase();
  return `${datePart}, ${get('hour')}:${get('minute')} ${period} IST`;
}
