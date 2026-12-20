/**
 * Language-aware number-to-words & score phrasing utility for CyberShield TTS.
 *
 * Covers every integer 0–100 with exact canonical forms in English, Kannada, and Hindi,
 * plus larger Indian-system numbers (thousands, lakhs, crores) for monetary amounts,
 * decimal percentages, natural score ratios (X/Y, X/100), and spoken digits for helplines.
 */

export type SpeechLang = 'en' | 'kn' | 'hi';

const EN_ONES = [
  'zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine',
  'ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen',
  'seventeen', 'eighteen', 'nineteen',
];

const EN_TENS = [
  '', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety',
];

/** Exact canonical Kannada cardinals for 0–100 (natural spoken forms). */
const KN_0_TO_100: string[] = [
  'ಸೊನ್ನೆ', 'ಒಂದು', 'ಎರಡು', 'ಮೂರು', 'ನಾಲ್ಕು', 'ಐದು', 'ಆರು', 'ಏಳು', 'ಎಂಟು', 'ಒಂಬತ್ತು',
  'ಹತ್ತು', 'ಹನ್ನೊಂದು', 'ಹನ್ನೆರಡು', 'ಹದಿಮೂರು', 'ಹದಿನಾಲ್ಕು', 'ಹದಿನೈದು', 'ಹದಿನಾರು', 'ಹದಿನೇಳು', 'ಹದಿನೆಂಟು', 'ಹತ್ತೊಂಬತ್ತು',
  'ಇಪ್ಪತ್ತು', 'ಇಪ್ಪತ್ತೊಂದು', 'ಇಪ್ಪತ್ತೆರಡು', 'ಇಪ್ಪತ್ತಮೂರು', 'ಇಪ್ಪತ್ತನಾಲ್ಕು', 'ಇಪ್ಪತ್ತೈದು', 'ಇಪ್ಪತ್ತಾರು', 'ಇಪ್ಪತ್ತೇಳು', 'ಇಪ್ಪತ್ತೆಂಟು', 'ಇಪ್ಪತ್ತೊಂಬತ್ತು',
  'ಮೂವತ್ತು', 'ಮೂವತ್ತೊಂದು', 'ಮೂವತ್ತೆರಡು', 'ಮೂವತ್ತಮೂರು', 'ಮೂವತ್ತನಾಲ್ಕು', 'ಮೂವತ್ತೈದು', 'ಮೂವತ್ತಾರು', 'ಮೂವತ್ತೇಳು', 'ಮೂವತ್ತೆಂಟು', 'ಮೂವತ್ತೊಂಬತ್ತು',
  'ನಲವತ್ತು', 'ನಲವತ್ತೊಂದು', 'ನಲವತ್ತೆರಡು', 'ನಲವತ್ತಮೂರು', 'ನಲವತ್ತನಾಲ್ಕು', 'ನಲವತ್ತೈದು', 'ನಲವತ್ತಾರು', 'ನಲವತ್ತೇಳು', 'ನಲವತ್ತೆಂಟು', 'ನಲವತ್ತೊಂಬತ್ತು',
  'ಐವತ್ತು', 'ಐವತ್ತೊಂದು', 'ಐವತ್ತೆರಡು', 'ಐವತ್ತಮೂರು', 'ಐವತ್ತನಾಲ್ಕು', 'ಐವತ್ತೈದು', 'ಐವತ್ತಾರು', 'ಐವತ್ತೇಳು', 'ಐವತ್ತೆಂಟು', 'ಐವತ್ತೊಂಬತ್ತು',
  'ಅರವತ್ತು', 'ಅರವತ್ತೊಂದು', 'ಅರವತ್ತೆರಡು', 'ಅರವತ್ತಮೂರು', 'ಅರವತ್ತನಾಲ್ಕು', 'ಅರವತ್ತೈದು', 'ಅರವತ್ತಾರು', 'ಅರವತ್ತೇಳು', 'ಅರವತ್ತೆಂಟು', 'ಅರವತ್ತೊಂಬತ್ತು',
  'ಎಪ್ಪತ್ತು', 'ಎಪ್ಪತ್ತೊಂದು', 'ಎಪ್ಪತ್ತೆರಡು', 'ಎಪ್ಪತ್ತಮೂರು', 'ಎಪ್ಪತ್ತನಾಲ್ಕು', 'ಎಪ್ಪತ್ತೈದು', 'ಎಪ್ಪತ್ತಾರು', 'ಎಪ್ಪತ್ತೇಳು', 'ಎಪ್ಪತ್ತೆಂಟು', 'ಎಪ್ಪತ್ತೊಂಬತ್ತು',
  'ಎಂಬತ್ತು', 'ಎಂಬತ್ತೊಂದು', 'ಎಂಬತ್ತೆರಡು', 'ಎಂಬತ್ತಮೂರು', 'ಎಂಬತ್ತನಾಲ್ಕು', 'ಎಂಬತ್ತೈದು', 'ಎಂಬತ್ತಾರು', 'ಎಂಬತ್ತೇಳು', 'ಎಂಬತ್ತೆಂಟು', 'ಎಂಬತ್ತೊಂಬತ್ತು',
  'ತೊಂಬತ್ತು', 'ತೊಂಬತ್ತೊಂದು', 'ತೊಂಬತ್ತೆರಡು', 'ತೊಂಬತ್ತಮೂರು', 'ತೊಂಬತ್ತನಾಲ್ಕು', 'ತೊಂಬತ್ತೈದು', 'ತೊಂಬತ್ತಾರು', 'ತೊಂಬತ್ತೇಳು', 'ತೊಂಬತ್ತೆಂಟು', 'ತೊಂಬತ್ತೊಂಬತ್ತು',
  'ನೂರು',
];

/** Exact canonical Hindi cardinals for 0–100 (natural standard Devanagari). */
const HI_0_TO_100: string[] = [
  'शून्य', 'एक', 'दो', 'तीन', 'चार', 'पांच', 'छह', 'सात', 'आठ', 'नौ',
  'दस', 'ग्यारह', 'बारह', 'तेरह', 'चौदह', 'पंद्रह', 'सोलह', 'सत्रह', 'अठारह', 'उन्नीस',
  'बीस', 'इक्कीस', 'बाईस', 'तेईस', 'चौबीस', 'पच्चीस', 'छब्बीस', 'सत्ताईस', 'अट्ठाईस', 'उनतीस',
  'तीस', 'इकतीस', 'बत्तीस', 'तैंतीस', 'चौंतीस', 'पैंतीस', 'छत्तीस', 'सैंतीस', 'अड़तीस', 'उनतालीस',
  'चालीस', 'इकतालीस', 'बयालीस', 'तैंतालीस', 'चवालीस', 'पैंतालीस', 'छियालीस', 'सैंतालीस', 'अड़तालीस', 'उनचास',
  'पचास', 'इक्यावन', 'बावन', 'तिरेपन', 'चौवन', 'पचपन', 'छप्पन', 'सत्तावन', 'अट्ठावन', 'उनसठ',
  'साठ', 'इकसठ', 'बासठ', 'तिरसठ', 'चौंसठ', 'पैंसठ', 'छियासठ', 'सड़सठ', 'अड़सठ', 'उनहत्तर',
  'सत्तर', 'इकहत्तर', 'बहत्तर', 'तिहत्तर', 'चौहत्तर', 'पचहत्तर', 'छिहत्तर', 'सतहत्तर', 'अठहत्तर', 'उनासी',
  'अस्सी', 'इक्यासी', 'बयासी', 'तिरासी', 'चौरासी', 'पचासी', 'छियासी', 'सतासी', 'अठासी', 'नवासी',
  'नब्बे', 'इक्यानवे', 'बानवे', 'तिरानवे', 'चौरानवे', 'पचानवे', 'छियानवे', 'सत्तानवे', 'अट्ठानवे', 'निन्यानवे',
  'सौ',
];

const KN_HUNDREDS = ['', 'ನೂರು', 'ಇನ್ನೂರು', 'ಮೂರುನೂರು', 'ನಾನೂರು', 'ಐನೂರು', 'ಆರುನೂರು', 'ಏಳುನೂರು', 'ಎಂಟುನೂರು', 'ಒಂಬೈನೂರು'];

export function integerToWordsEn(n: number): string {
  const num = Math.trunc(Math.abs(n));
  if (num < 20) return EN_ONES[num];
  if (num < 100) {
    const tens = Math.floor(num / 10);
    const rem = num % 10;
    return rem === 0 ? EN_TENS[tens] : `${EN_TENS[tens]}-${EN_ONES[rem]}`;
  }
  if (num < 1000) {
    const h = Math.floor(num / 100);
    const rem = num % 100;
    return rem === 0 ? `${EN_ONES[h]} hundred` : `${EN_ONES[h]} hundred ${integerToWordsEn(rem)}`;
  }
  if (num < 100_000) {
    const th = Math.floor(num / 1000);
    const rem = num % 1000;
    return rem === 0
      ? `${integerToWordsEn(th)} thousand`
      : `${integerToWordsEn(th)} thousand ${integerToWordsEn(rem)}`;
  }
  if (num < 10_000_000) {
    const lakh = Math.floor(num / 100_000);
    const rem = num % 100_000;
    const unit = lakh === 1 ? 'lakh' : 'lakhs';
    return rem === 0
      ? `${integerToWordsEn(lakh)} ${unit}`
      : `${integerToWordsEn(lakh)} ${unit} ${integerToWordsEn(rem)}`;
  }
  if (num < 1_000_000_000) {
    const crore = Math.floor(num / 10_000_000);
    const rem = num % 10_000_000;
    const unit = crore === 1 ? 'crore' : 'crores';
    return rem === 0
      ? `${integerToWordsEn(crore)} ${unit}`
      : `${integerToWordsEn(crore)} ${unit} ${integerToWordsEn(rem)}`;
  }
  return String(num);
}

export function integerToWordsKn(n: number): string {
  const num = Math.trunc(Math.abs(n));
  if (num <= 100) return KN_0_TO_100[num];
  if (num < 1000) {
    const h = Math.floor(num / 100);
    const rem = num % 100;
    return rem === 0 ? KN_HUNDREDS[h] : `${KN_HUNDREDS[h]} ${KN_0_TO_100[rem]}`;
  }
  if (num < 100_000) {
    const th = Math.floor(num / 1000);
    const rem = num % 1000;
    const thWord = th === 1 ? 'ಒಂದು ಸಾವಿರ' : `${integerToWordsKn(th)} ಸಾವಿರ`;
    return rem === 0 ? thWord : `${thWord} ${integerToWordsKn(rem)}`;
  }
  if (num < 10_000_000) {
    const lakh = Math.floor(num / 100_000);
    const rem = num % 100_000;
    const lWord = `${integerToWordsKn(lakh)} ಲಕ್ಷ`;
    return rem === 0 ? lWord : `${lWord} ${integerToWordsKn(rem)}`;
  }
  if (num < 1_000_000_000) {
    const cr = Math.floor(num / 10_000_000);
    const rem = num % 10_000_000;
    const cWord = `${integerToWordsKn(cr)} ಕೋಟಿ`;
    return rem === 0 ? cWord : `${cWord} ${integerToWordsKn(rem)}`;
  }
  return String(num);
}

export function integerToWordsHi(n: number): string {
  const num = Math.trunc(Math.abs(n));
  if (num <= 100) return HI_0_TO_100[num];
  if (num < 1000) {
    const h = Math.floor(num / 100);
    const rem = num % 100;
    return rem === 0 ? `${HI_0_TO_100[h]} सौ` : `${HI_0_TO_100[h]} सौ ${HI_0_TO_100[rem]}`;
  }
  if (num < 100_000) {
    const th = Math.floor(num / 1000);
    const rem = num % 1000;
    return rem === 0
      ? `${integerToWordsHi(th)} हज़ार`
      : `${integerToWordsHi(th)} हज़ार ${integerToWordsHi(rem)}`;
  }
  if (num < 10_000_000) {
    const lakh = Math.floor(num / 100_000);
    const rem = num % 100_000;
    return rem === 0
      ? `${integerToWordsHi(lakh)} लाख`
      : `${integerToWordsHi(lakh)} लाख ${integerToWordsHi(rem)}`;
  }
  if (num < 1_000_000_000) {
    const cr = Math.floor(num / 10_000_000);
    const rem = num % 10_000_000;
    return rem === 0
      ? `${integerToWordsHi(cr)} करोड़`
      : `${integerToWordsHi(cr)} करोड़ ${integerToWordsHi(rem)}`;
  }
  return String(num);
}

/** Convert an integer or decimal number into natural words in EN, KN, or HI. */
export function numberToWords(value: number | string, lang: SpeechLang): string {
  const clean = String(value).replace(/,/g, '').trim();
  const parsed = Number(clean);
  if (!Number.isFinite(parsed)) return clean;

  const isNeg = parsed < 0;
  const parts = clean.replace(/^-/, '').split('.');
  const intPart = Number(parts[0] || 0);
  const intWords =
    lang === 'kn'
      ? integerToWordsKn(intPart)
      : lang === 'hi'
        ? integerToWordsHi(intPart)
        : integerToWordsEn(intPart);

  let prefix = '';
  if (isNeg) {
    prefix = lang === 'kn' ? 'ಋಣ ' : lang === 'hi' ? 'माइनस ' : 'minus ';
  }

  if (parts.length > 1 && /[1-9]/.test(parts[1])) {
    const pointWord = lang === 'kn' ? 'ದಶಾಂಶ' : lang === 'hi' ? 'दशमलव' : 'point';
    const digits = parts[1]
      .replace(/0+$/, '')
      .split('')
      .map((d) => {
        const idx = Number(d);
        if (lang === 'kn') return KN_0_TO_100[idx];
        if (lang === 'hi') return HI_0_TO_100[idx];
        return EN_ONES[idx];
      })
      .join(' ');
    return `${prefix}${intWords} ${pointWord} ${digits}`;
  }

  return `${prefix}${intWords}`;
}

/** Speak a phone / helpline number cleanly digit by digit in the target language. */
export function digitsToSpoken(digits: string, lang: SpeechLang): string {
  const onlyDigits = (digits || '').replace(/\D/g, '');
  if (!onlyDigits) return '';
  return onlyDigits
    .split('')
    .map((d) => {
      const idx = Number(d);
      if (lang === 'kn') return KN_0_TO_100[idx];
      if (lang === 'hi') return HI_0_TO_100[idx];
      return EN_ONES[idx];
    })
    .join(' ');
}

/** Natural Kannada locative suffix for denominators (`ನೂರಕ್ಕೆ`, `ಹದಿನೈದಕ್ಕೆ`, `ಹತ್ತಕ್ಕೆ`). */
function kannadaOutOfPrefix(total: number): string {
  if (total === 100) return 'ನೂರಕ್ಕೆ';
  if (total === 10) return 'ಹತ್ತಕ್ಕೆ';
  if (total === 15) return 'ಹದಿನೈದಕ್ಕೆ';
  if (total === 20) return 'ಇಪ್ಪತ್ತಕ್ಕೆ';
  if (total === 30) return 'ಮೂವತ್ತಕ್ಕೆ';
  return `${integerToWordsKn(total)}ರಲ್ಲಿ`;
}

/**
 * Format a score ratio (e.g. 100/100, 75/100, 12/15) into natural conversational phrasing.
 * Examples:
 * - EN (100, 100): "one hundred out of one hundred"
 * - KN (100, 100): "ನೂರಕ್ಕೆ ನೂರು"
 * - HI (100, 100): "सौ में से सौ"
 */
export function scoreRatioToWords(score: number, total: number, lang: SpeechLang): string {
  if (lang === 'kn') {
    return `${kannadaOutOfPrefix(total)} ${numberToWords(score, 'kn')}`;
  }
  if (lang === 'hi') {
    return `${numberToWords(total, 'hi')} में से ${numberToWords(score, 'hi')}`;
  }
  return `${numberToWords(score, 'en')} out of ${numberToWords(total, 'en')}`;
}

/**
 * Format a percentage (e.g. 50, 86.7, 100) into natural spoken phrasing.
 * Examples:
 * - EN (50): "fifty percent"
 * - KN (50): "ಶೇಕಡಾ ಐವತ್ತು"
 * - HI (50): "पचास प्रतिशत"
 */
export function percentageToWords(value: number | string, lang: SpeechLang): string {
  const words = numberToWords(value, lang);
  if (lang === 'kn') return `ಶೇಕಡಾ ${words}`;
  if (lang === 'hi') return `${words} प्रतिशत`;
  return `${words} percent`;
}

/** Format an Indian Rupee monetary amount cleanly. */
export function currencyToWords(value: number | string, lang: SpeechLang): string {
  const words = numberToWords(value, lang);
  if (lang === 'kn') return `${words} ರೂಪಾಯಿ`;
  if (lang === 'hi') return `${words} रुपये`;
  const clean = Number(String(value).replace(/,/g, ''));
  return `${words} ${clean === 1 ? 'rupee' : 'rupees'}`;
}
