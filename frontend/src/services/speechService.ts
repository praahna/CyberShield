/**
 * Centralised, cross-platform Web Speech API service for CyberShield.
 *
 * Key guarantees:
 * - Singleton controller prevents overlapping speech and desynced button states.
 * - Strict native-language selection: English (en-IN preferred), Kannada (kn-IN),
 *   Hindi (hi-IN). NEVER substitutes an unrelated language voice for Kannada or Hindi.
 * - Prefers high-quality / enhanced / natural female voices where available while
 *   preserving great laptop voices (Google / Microsoft / Apple Enhanced).
 * - Awaits async `voiceschanged` loading (essential for iOS Safari).
 * - Splits long text at natural sentence boundaries and queues sequentially to
 *   prevent iOS Safari stuttering, truncation, and ~15s stalls.
 * - Formats cybersecurity acronyms (OTP, UPI, PIN, KYC, QR, APK, ATM, SMS, URL,
 *   Aadhaar) and helpline numbers (1930, 112, 100) for clear spoken delivery.
 * - Stops playback cleanly on route navigation or when the tab is backgrounded.
 */

import {
  currencyToWords,
  digitsToSpoken,
  numberToWords,
  percentageToWords,
  scoreRatioToWords,
  type SpeechLang,
} from '../utils/numberToWords';

export type { SpeechLang };

const LANG_BASE_RATE: Record<SpeechLang, number> = {
  en: 0.95,
  kn: 0.9,
  hi: 0.92,
};

export interface SpeechWarning {
  code: 'unsupported' | 'no_native_voice' | 'playback_error';
  lang: SpeechLang;
  targetTag: string;
  isIos: boolean;
}

export interface SpeechState {
  supported: boolean;
  voicesLoaded: boolean;
  voices: SpeechSynthesisVoice[];
  speaking: boolean;
  paused: boolean;
  activeId: string | null;
  activeLang: SpeechLang | null;
  activeVoiceName: string | null;
  activeVoiceLang: string | null;
  rate: number;
  warning: SpeechWarning | null;
}

const BCP47_MAP: Record<SpeechLang, string> = {
  en: 'en-IN',
  kn: 'kn-IN',
  hi: 'hi-IN',
};

const RATE_STORAGE_KEY = 'cybershield_speech_rate';
const ALLOWED_RATES = [0.75, 0.8, 0.9, 1, 1.15, 1.25] as const;

const HIGH_QUALITY_TOKENS = [
  'natural',
  'neural',
  'online',
  'enhanced',
  'premium',
  'siri',
  'google',
  'microsoft',
  'studio',
];

const LOW_QUALITY_TOKENS = [
  'compact',
  'espeak',
  'bells',
  'boing',
  'bubbles',
  'cellos',
  'good news',
  'bad news',
  'jester',
  'organ',
  'superstar',
  'trinoids',
  'whisper',
  'wobble',
  'zarvox',
  'albert',
  'fred',
  'ralph',
  'kathy',
  'junior',
  'bahh',
  'deranged',
  'hysterical',
];

const FEMALE_VOICE_HINTS: Record<SpeechLang, string[]> = {
  en: [
    'neerja',
    'heera',
    'veena',
    'isha',
    'sangeeta',
    'priya',
    'ananya',
    'kavya',
    'aditi',
    'raveena',
    'lekha',
    'samantha',
    'serena',
    'moira',
    'tessa',
    'karen',
    'kate',
    'female',
    'woman',
  ],
  kn: [
    'sapna',
    'ananya',
    'divya',
    'kavya',
    'google ಕನ್ನಡ',
    'kannada',
    'female',
  ],
  hi: [
    'swara',
    'lekha',
    'kalpana',
    'aditi',
    'neel',
    'google हिन्दी',
    'hindi',
    'female',
  ],
};

function isSpeechSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    'speechSynthesis' in window &&
    typeof window.SpeechSynthesisUtterance !== 'undefined'
  );
}

export function isIosDevice(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  if (/iPad|iPhone|iPod/i.test(ua)) return true;
  // iPadOS reports MacIntel with touch points
  return navigator.platform === 'MacIntel' && (navigator.maxTouchPoints || 0) > 1;
}

function loadSavedRate(): number {
  try {
    const raw = window.localStorage.getItem(RATE_STORAGE_KEY);
    const num = raw ? Number(raw) : 1;
    if (Number.isFinite(num) && num >= 0.5 && num <= 2.0) return num;
  } catch {
    /* ignore storage errors */
  }
  return 1;
}

function scoreVoice(voice: SpeechSynthesisVoice, lang: SpeechLang): number {
  const vLang = (voice.lang || '').toLowerCase().replace('_', '-');
  const vName = (voice.name || '').toLowerCase();
  const target = BCP47_MAP[lang].toLowerCase();

  // Strict language gating: NEVER score unrelated languages for any target
  if (lang === 'en') {
    if (!vLang.startsWith('en')) return -1000;
  } else {
    if (!vLang.startsWith(lang)) return -1000;
  }

  let score = 0;

  // 1. Exact Indian locale match (highest priority)
  if (vLang === target) {
    score += 120;
  } else if (lang === 'en' && (vLang === 'en-gb' || vLang === 'en-au')) {
    // Secondary neutral English fallback ONLY for English (closer to Indian cadence)
    score += 55;
  } else if (lang === 'en' && vLang === 'en-us') {
    score += 45;
  } else if (vLang.startsWith(`${lang}-`)) {
    score += 90;
  } else if (vLang === lang) {
    score += 80;
  }

  // 2. Quality indicators (Apple Enhanced/Premium, Edge Natural, Google Neural)
  if (HIGH_QUALITY_TOKENS.some((tok) => vName.includes(tok))) {
    score += 40;
  }
  if (vName.includes('enhanced') || vName.includes('premium') || vName.includes('natural')) {
    score += 30;
  }

  // 3. Natural female voice preference (gentle tie-breaker / boost)
  if (FEMALE_VOICE_HINTS[lang].some((hint) => vName.includes(hint))) {
    score += 22;
  }

  // 4. Penalize novelty / compact voices (common poor iOS defaults)
  if (LOW_QUALITY_TOKENS.some((tok) => vName.includes(tok))) {
    score -= 65;
  }

  // 5. Mild preference for non-default local-service voices only as subtle tie-breaker
  if (voice.default && vLang === target) {
    score += 5;
  }

  return score;
}

/**
 * Select the best native voice for `lang`.
 * Returns `null` if no genuine matching language voice is available.
 * NEVER silently substitutes an unrelated language voice (e.g. English for Kannada/Hindi).
 */
export function selectBestVoice(
  voices: SpeechSynthesisVoice[],
  lang: SpeechLang,
): SpeechSynthesisVoice | null {
  if (!voices || voices.length === 0) return null;

  let best: SpeechSynthesisVoice | null = null;
  let bestScore = -999;

  for (const voice of voices) {
    const s = scoreVoice(voice, lang);
    if (s > bestScore) {
      bestScore = s;
      best = voice;
    }
  }

  return bestScore > -500 ? best : null;
}

/**
 * Normalize cybersecurity acronyms, Aadhaar, URLs, Markdown, monetary amounts,
 * percentages, score ratios (e.g. 100/100), and helpline numbers into calm,
 * natural, language-appropriate spoken phrasing.
 */
export function formatTextForSpeech(raw: string, lang: SpeechLang): string {
  if (!raw) return '';

  const protectedTokens: string[] = [];
  const stash = (spoken: string): string => {
    const idx = protectedTokens.push(spoken) - 1;
    return `__CS_TOK_${idx}__`;
  };

  let text = raw
    // Strip Markdown styling so TTS never reads "asterisk asterisk" or "backtick"
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/\*([^*]+)\*/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^[•▪▸►\-*]\s+/gm, '')
    .replace(/\s*[→←↔⇒]\s*/g, ', ')
    .replace(/\bhttps?:\/\//gi, '')
    .replace(/\bwww\./gi, '')
    .replace(/cybercrime\.gov\.in/gi, () =>
      stash(
        lang === 'en'
          ? 'cyber crime dot gov dot in'
          : lang === 'kn'
            ? 'ಸೈಬರ್ ಕ್ರೈಮ್ ಡಾಟ್ ಗವ್ ಡಾಟ್ ಇನ್'
            : 'साइबर क्राइम डॉट गव डॉट इन',
      ),
    );

  // 1. Protect Certificate IDs (e.g. CS-2026-ABCDEF...) so letters/digits are never mangled
  text = text.replace(/\bCS-\d{4}-[A-Z0-9]{10,}\b/g, (m) =>
    stash(m.split('').join(' ')),
  );

  // 2. Protect Indian phone / mobile numbers (+91 XXXXX XXXXX or 10-digit numbers)
  text = text.replace(/(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b/g, (m) =>
    stash(digitsToSpoken(m, lang)),
  );

  // 3. Protect emergency & cybercrime helpline numbers (digit-by-digit!)
  text = text.replace(/\b1930\b/g, () => stash(digitsToSpoken('1930', lang)));
  text = text.replace(/\b112\b/g, () => stash(digitsToSpoken('112', lang)));
  text = text.replace(/\b1098\b/g, () => stash(digitsToSpoken('1098', lang)));
  text = text.replace(/\b108\b/g, () => stash(digitsToSpoken('108', lang)));
  // Only treat 100 as digit-by-digit helpline when surrounded by call/dial/police context
  text = text.replace(
    /(\b(?:call|dial|helpline|police|emergency|number)\s+)100\b/gi,
    (_m, pre: string) => `${pre}${stash(digitsToSpoken('100', lang))}`,
  );
  text = text.replace(/\b100(\s*(?:ಗೆ|ನಂಬರ್|पर|नंबर))/gi, (_m, post: string) =>
    `${stash(digitsToSpoken('100', lang))}${post}`,
  );

  // 4. Convert score ratios BEFORE standalone numbers (e.g. 100/100, 75 / 100, 12/15)
  text = text.replace(/\b(\d{1,3})\s*\/\s*(\d{1,3})\b/g, (_m, a: string, b: string) =>
    stash(scoreRatioToWords(Number(a), Number(b), lang)),
  );

  // 5. Convert percentages (e.g. 50%, 86.7%, 100%)
  text = text.replace(/(-?\d+(?:\.\d+)?)\s*%/g, (_m, val: string) =>
    stash(percentageToWords(val, lang)),
  );

  // 6. Convert Indian Rupee monetary amounts (₹999, Rs. 35,000, INR 2,000)
  text = text.replace(/(?:₹|Rs\.?|INR)\s*(\d[\d,]*(?:\.\d+)?)/gi, (_m, val: string) =>
    stash(currencyToWords(val, lang)),
  );

  // 7. Convert remaining standalone ordinary integers & decimals to natural words
  text = text.replace(/\b\d[\d,]*(?:\.\d+)?\b/g, (val: string) => {
    const clean = val.replace(/,/g, '');
    if (clean.length > 9) {
      // Very long unknown numeric strings (e.g. account/ref IDs) read digit-by-digit
      return stash(digitsToSpoken(clean, lang));
    }
    return numberToWords(clean, lang);
  });

  // 8. Language-appropriate pronunciation for cybersecurity acronyms & terms
  const replacements: Record<SpeechLang, Array<[RegExp, string]>> = {
    en: [
      [/\bOTPs\b/g, 'O T Ps'],
      [/\bOTP\b/g, 'O T P'],
      [/\bUPI\b/g, 'U P I'],
      [/\bPINs\b/g, 'pins'],
      [/\bPIN\b/g, 'pin'],
      [/\bKYC\b/g, 'K Y C'],
      [/\bQR\b/g, 'Q R'],
      [/\bAPKs\b/g, 'A P Ks'],
      [/\bAPK\b/g, 'A P K'],
      [/\bATMs\b/g, 'A T Ms'],
      [/\bATM\b/g, 'A T M'],
      [/\bSMS\b/g, 'S M S'],
      [/\bURLs\b/g, 'U R Ls'],
      [/\bURL\b/g, 'U R L'],
      [/\bCVV\b/g, 'C V V'],
      [/\bPAN\b/g, 'P A N'],
      [/\bSIM\b/g, 'sim'],
      [/\bIDs\b/g, 'I Ds'],
      [/\bID\b/g, 'I D'],
      [/\bAI\b/g, 'A I'],
      [/\bAadhar\b/gi, 'Aadhaar'],
    ],
    kn: [
      [/\bOTP\b/gi, 'ಒ ಟಿ ಪಿ'],
      [/\bUPI\b/gi, 'ಯು ಪಿ ಐ'],
      [/\bPIN\b/gi, 'ಪಿನ್'],
      [/\bKYC\b/gi, 'ಕೆ ವೈ ಸಿ'],
      [/\bQR\b/gi, 'ಕ್ಯೂ ಆರ್'],
      [/\bAPK\b/gi, 'ಎ ಪಿ ಕೆ'],
      [/\bATM\b/gi, 'ಎ ಟಿ ಎಂ'],
      [/\bSMS\b/gi, 'ಎಸ್ ಎಂ ಎಸ್'],
      [/\bURL\b/gi, 'ಯು ಆರ್ ಎಲ್'],
      [/\bCVV\b/gi, 'ಸಿ ವಿ ವಿ'],
      [/\bAadha?ar\b/gi, 'ಆಧಾರ್'],
    ],
    hi: [
      [/\bOTP\b/gi, 'ओ टी पी'],
      [/\bUPI\b/gi, 'यू पी आई'],
      [/\bPIN\b/gi, 'पिन'],
      [/\bKYC\b/gi, 'के वाई सी'],
      [/\bQR\b/gi, 'क्यू आर'],
      [/\bAPK\b/gi, 'ए पी के'],
      [/\bATM\b/gi, 'ए टी एम'],
      [/\bSMS\b/gi, 'एस एम एस'],
      [/\bURL\b/gi, 'यू आर एल'],
      [/\bCVV\b/gi, 'सी वी वी'],
      [/\bAadha?ar\b/gi, 'आधार'],
    ],
  };

  for (const [pattern, replacement] of replacements[lang]) {
    text = text.replace(pattern, replacement);
  }

  // 9. Restore protected spoken tokens cleanly
  text = text.replace(/__CS_TOK_(\d+)__/g, (_m, idxStr: string) => protectedTokens[Number(idxStr)] || '');

  // Ensure smooth punctuation spacing (avoid double periods / choppy breaks)
  return text
    .replace(/\.{2,}/g, '.')
    .replace(/\s+\./g, '.')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{2,}/g, '\n')
    .trim();
}

/**
 * Split text into natural sentence-bounded chunks so iOS Safari never stutters
 * or silently stops partway through long articles or instructions.
 */
export function splitIntoSpeechChunks(text: string, maxLen = 170): string[] {
  const normalized = (text || '').trim();
  if (!normalized) return [];
  if (normalized.length <= maxLen) return [normalized];

  // Split by line breaks and sentence punctuation (including Devanagari danda `।` and `॥`)
  const rawSegments = normalized
    .split(/(?<=[.!?।॥])\s+|\n+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const chunks: string[] = [];

  const pushOversized = (segment: string) => {
    // Sub-split on clause punctuation first
    const clauses = segment
      .split(/(?<=[;:,—])\s+/)
      .map((s) => s.trim())
      .filter(Boolean);
    let current = '';
    for (const clause of clauses) {
      if (clause.length > maxLen) {
        if (current) {
          chunks.push(current);
          current = '';
        }
        // Final fallback: word boundaries
        const words = clause.split(/\s+/);
        let wordBuf = '';
        for (const w of words) {
          if (!wordBuf) {
            wordBuf = w;
          } else if (wordBuf.length + 1 + w.length <= maxLen) {
            wordBuf += ` ${w}`;
          } else {
            chunks.push(wordBuf);
            wordBuf = w;
          }
        }
        if (wordBuf) chunks.push(wordBuf);
      } else if (!current) {
        current = clause;
      } else if (current.length + 1 + clause.length <= maxLen) {
        current += ` ${clause}`;
      } else {
        chunks.push(current);
        current = clause;
      }
    }
    if (current) chunks.push(current);
  };

  let buffer = '';
  for (const seg of rawSegments) {
    if (seg.length > maxLen) {
      if (buffer) {
        chunks.push(buffer);
        buffer = '';
      }
      pushOversized(seg);
    } else if (!buffer) {
      buffer = seg;
    } else if (buffer.length + 1 + seg.length <= maxLen) {
      buffer += ` ${seg}`;
    } else {
      chunks.push(buffer);
      buffer = seg;
    }
  }
  if (buffer) chunks.push(buffer);

  return chunks;
}

class CyberShieldSpeechService {
  private listeners = new Set<(state: SpeechState) => void>();
  private initialized = false;
  private sessionId = 0;
  private queue: string[] = [];
  private currentVoice: SpeechSynthesisVoice | null = null;
  private startTimer: number | null = null;
  private lastTriggerKey = '';
  private lastTriggerAt = 0;
  private state: SpeechState = {
    supported: isSpeechSupported(),
    voicesLoaded: false,
    voices: [],
    speaking: false,
    paused: false,
    activeId: null,
    activeLang: null,
    activeVoiceName: null,
    activeVoiceLang: null,
    rate: 1,
    warning: null,
  };

  private ensureInit(): void {
    if (this.initialized || typeof window === 'undefined') return;
    this.initialized = true;
    this.state.rate = loadSavedRate();

    if (!this.state.supported) return;

    const refresh = () => {
      const list = window.speechSynthesis.getVoices() || [];
      this.state = {
        ...this.state,
        voices: list,
        voicesLoaded: list.length > 0 || this.state.voicesLoaded,
      };
      this.emit();
    };

    refresh();
    window.speechSynthesis.addEventListener?.('voiceschanged', refresh);

    // Stop speech cleanly if the user backgrounds the tab/app (important on iOS)
    const onHide = () => {
      if (document.visibilityState === 'hidden' && this.state.speaking) {
        this.stop();
      }
    };
    window.addEventListener('pagehide', () => this.stop());
    document.addEventListener('visibilitychange', onHide);
  }

  private emit(): void {
    const snapshot = this.getState();
    this.listeners.forEach((cb) => cb(snapshot));
  }

  private clearPendingTimer(): void {
    if (this.startTimer !== null) {
      window.clearTimeout(this.startTimer);
      this.startTimer = null;
    }
  }

  getState(): SpeechState {
    this.ensureInit();
    return { ...this.state };
  }

  subscribe(listener: (state: SpeechState) => void): () => void {
    this.ensureInit();
    this.listeners.add(listener);
    listener(this.getState());
    return () => {
      this.listeners.delete(listener);
    };
  }

  async waitForVoices(timeoutMs = 1500): Promise<SpeechSynthesisVoice[]> {
    this.ensureInit();
    if (!this.state.supported) return [];

    const immediate = window.speechSynthesis.getVoices();
    if (immediate.length > 0) {
      if (this.state.voices.length !== immediate.length || !this.state.voicesLoaded) {
        this.state = { ...this.state, voices: immediate, voicesLoaded: true };
        this.emit();
      }
      return immediate;
    }

    return new Promise((resolve) => {
      let settled = false;
      let pollId: number | null = null;
      let timerId: number | null = null;

      const finish = () => {
        if (settled) return;
        settled = true;
        window.speechSynthesis.removeEventListener?.('voiceschanged', onChanged);
        if (pollId !== null) window.clearInterval(pollId);
        if (timerId !== null) window.clearTimeout(timerId);
        const finalVoices = window.speechSynthesis.getVoices() || [];
        this.state = { ...this.state, voices: finalVoices, voicesLoaded: true };
        this.emit();
        resolve(finalVoices);
      };

      const onChanged = () => {
        if (window.speechSynthesis.getVoices().length > 0) finish();
      };

      window.speechSynthesis.addEventListener?.('voiceschanged', onChanged);
      pollId = window.setInterval(() => {
        if (window.speechSynthesis.getVoices().length > 0) finish();
      }, 100);
      timerId = window.setTimeout(finish, timeoutMs);
    });
  }

  hasVoiceFor(lang: SpeechLang): boolean {
    this.ensureInit();
    if (!this.state.supported) return false;
    return selectBestVoice(this.state.voices, lang) !== null;
  }

  setRate(nextRate: number): void {
    this.ensureInit();
    const valid = ALLOWED_RATES.includes(nextRate as (typeof ALLOWED_RATES)[number])
      ? nextRate
      : Math.min(2.0, Math.max(0.5, Number(nextRate) || 1));
    this.state = { ...this.state, rate: valid };
    try {
      window.localStorage.setItem(RATE_STORAGE_KEY, String(valid));
    } catch {
      /* ignore storage errors */
    }
    this.emit();
  }

  stop(): void {
    this.ensureInit();
    this.sessionId += 1;
    this.queue = [];
    this.currentVoice = null;
    this.clearPendingTimer();

    if (this.state.supported) {
      try {
        if (window.speechSynthesis.speaking || window.speechSynthesis.pending) {
          window.speechSynthesis.cancel();
        }
      } catch {
        /* ignore browser cancel edge cases */
      }
    }

    if (this.state.speaking || this.state.paused || this.state.activeId !== null) {
      this.state = {
        ...this.state,
        speaking: false,
        paused: false,
        activeId: null,
        activeLang: null,
      };
      this.emit();
    }
  }

  pause(): void {
    this.ensureInit();
    if (!this.state.supported || !this.state.speaking) return;
    try {
      window.speechSynthesis.pause();
      this.state = { ...this.state, paused: true };
      this.emit();
    } catch {
      /* ignore pause errors */
    }
  }

  resume(): void {
    this.ensureInit();
    if (!this.state.supported || !this.state.speaking) return;
    try {
      window.speechSynthesis.resume();
      this.state = { ...this.state, paused: false };
      this.emit();
    } catch {
      /* ignore resume errors */
    }
  }

  async speak(rawText: string, lang: SpeechLang = 'en', ownerId?: string): Promise<void> {
    this.ensureInit();
    const cleaned = (rawText || '').trim();
    if (!cleaned) return;

    const id = ownerId || 'global';
    const triggerKey = `${id}::${lang}::${cleaned.slice(0, 64)}`;
    const now = Date.now();

    // Prevent rapid duplicate playback triggers (e.g. double-tapping on touchscreens)
    if (this.state.speaking && triggerKey === this.lastTriggerKey && now - this.lastTriggerAt < 350) {
      return;
    }
    this.lastTriggerKey = triggerKey;
    this.lastTriggerAt = now;

    if (!this.state.supported) {
      this.state = {
        ...this.state,
        warning: {
          code: 'unsupported',
          lang,
          targetTag: BCP47_MAP[lang],
          isIos: isIosDevice(),
        },
        activeId: id,
      };
      this.emit();
      return;
    }

    // Cancel any active speech safely BEFORE awaiting voices (only if actually speaking/pending)
    const wasActive = window.speechSynthesis.speaking || window.speechSynthesis.pending || this.state.speaking;
    this.sessionId += 1;
    const mySession = this.sessionId;
    this.queue = [];
    this.clearPendingTimer();

    if (wasActive) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        /* ignore cancel errors */
      }
    }

    const available = await this.waitForVoices(1500);
    if (mySession !== this.sessionId) return; // superseded by newer click or stop()

    const matched = selectBestVoice(available, lang);

    // STRICT: Never silently substitute an unrelated language voice for Kannada or Hindi!
    if (!matched) {
      this.currentVoice = null;
      this.state = {
        ...this.state,
        speaking: false,
        paused: false,
        activeId: id,
        activeLang: lang,
        activeVoiceName: null,
        activeVoiceLang: null,
        warning: {
          code: 'no_native_voice',
          lang,
          targetTag: BCP47_MAP[lang],
          isIos: isIosDevice(),
        },
      };
      this.emit();
      return;
    }

    const formatted = formatTextForSpeech(cleaned, lang);
    const chunks = splitIntoSpeechChunks(formatted, isIosDevice() ? 160 : 230);
    if (chunks.length === 0) return;

    this.currentVoice = matched;
    this.queue = chunks;
    this.state = {
      ...this.state,
      speaking: true,
      paused: false,
      activeId: id,
      activeLang: lang,
      activeVoiceName: matched.name,
      activeVoiceLang: matched.lang,
      warning: null,
    };
    this.emit();

    const startPlayback = () => {
      if (mySession !== this.sessionId) return;
      this.speakNextChunk(mySession, lang, id);
    };

    // Short delay after cancel prevents WebKit/iOS Safari clipped starts & stuttering
    if (wasActive) {
      this.startTimer = window.setTimeout(startPlayback, 80);
    } else {
      startPlayback();
    }
  }

  private speakNextChunk(mySession: number, lang: SpeechLang, id: string): void {
    if (mySession !== this.sessionId) return;
    const nextText = this.queue.shift();
    if (!nextText) {
      this.state = {
        ...this.state,
        speaking: false,
        paused: false,
        activeId: null,
        activeLang: null,
      };
      this.emit();
      return;
    }

    const utterance = new SpeechSynthesisUtterance(nextText);
    utterance.lang = this.currentVoice?.lang || BCP47_MAP[lang];
    if (this.currentVoice) {
      utterance.voice = this.currentVoice;
    }
    // Language-calibrated conversational base rate multiplied by user's speed selection
    const effectiveRate = Math.min(1.5, Math.max(0.65, this.state.rate * LANG_BASE_RATE[lang]));
    utterance.rate = effectiveRate;
    utterance.pitch = 1.0;

    utterance.onend = () => {
      if (mySession !== this.sessionId) return;
      if (this.queue.length > 0) {
        // Short seamless breath gap keeps rhythm conversational without awkward stalls
        this.startTimer = window.setTimeout(() => this.speakNextChunk(mySession, lang, id), isIosDevice() ? 45 : 20);
      } else {
        this.state = {
          ...this.state,
          speaking: false,
          paused: false,
          activeId: null,
          activeLang: null,
        };
        this.emit();
      }
    };

    utterance.onerror = (evt: SpeechSynthesisErrorEvent) => {
      if (mySession !== this.sessionId) return;
      // Ignore benign 'canceled' / 'interrupted' events triggered by stop or navigation
      if (evt?.error === 'canceled' || evt?.error === 'interrupted') {
        return;
      }
      this.queue = [];
      this.state = {
        ...this.state,
        speaking: false,
        paused: false,
        activeId: id,
        activeLang: lang,
        warning: {
          code: 'playback_error',
          lang,
          targetTag: BCP47_MAP[lang],
          isIos: isIosDevice(),
        },
      };
      this.emit();
    };

    try {
      window.speechSynthesis.speak(utterance);
    } catch {
      if (mySession !== this.sessionId) return;
      this.queue = [];
      this.state = {
        ...this.state,
        speaking: false,
        paused: false,
        warning: {
          code: 'playback_error',
          lang,
          targetTag: BCP47_MAP[lang],
          isIos: isIosDevice(),
        },
      };
      this.emit();
    }
  }
}

export const speechService = new CyberShieldSpeechService();
