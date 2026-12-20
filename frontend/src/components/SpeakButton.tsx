import React, { useId } from 'react';
import { useTranslation } from 'react-i18next';
import { AlertCircle, Pause, Play, Square, Volume2 } from 'lucide-react';
import { useSpeech, type SpeechLang } from '../hooks/useSpeech';
import { useApp } from '../contexts/AppContext';

interface SpeakButtonProps {
  text: string;
  label?: string;
  /** Explicit language for dynamic content (e.g., detected/translated transcript). Defaults to site language. */
  lang?: SpeechLang;
  compact?: boolean;
  className?: string;
}

const LANG_NAME_KEYS: Record<SpeechLang, string> = {
  en: 'tts.langEn',
  kn: 'tts.langKn',
  hi: 'tts.langHi',
};

export const SpeakButton: React.FC<SpeakButtonProps> = ({
  text,
  label,
  lang,
  compact = false,
  className = '',
}) => {
  const { t } = useTranslation();
  const { language: siteLanguage } = useApp();
  const targetLang: SpeechLang = lang || siteLanguage;
  const ownerId = useId();
  const { supported, speaking, paused, rate, setRate, voiceWarning, speak, pause, resume, stop } =
    useSpeech(ownerId);

  const listenLabel = label || t('tts.listen');

  if (!supported) {
    return (
      <span
        className="inline-flex items-center gap-1.5 text-xs text-cs-muted"
        title={t('tts.unavailable')}
      >
        <AlertCircle className="h-3.5 w-3.5 shrink-0" /> {t('tts.unavailable')}
      </span>
    );
  }

  const warningMessage = voiceWarning
    ? voiceWarning.code === 'unsupported'
      ? t('tts.unavailable')
      : voiceWarning.code === 'playback_error'
        ? t('tts.playbackError')
        : voiceWarning.isIos
          ? t('tts.noNativeVoiceIos', { language: t(LANG_NAME_KEYS[voiceWarning.lang]) })
          : t('tts.noNativeVoice', { language: t(LANG_NAME_KEYS[voiceWarning.lang]) })
    : null;

  return (
    <div className={`inline-flex flex-col gap-1 ${className}`}>
      <div className="inline-flex flex-wrap items-center gap-1.5">
        {!speaking ? (
          <button
            type="button"
            onClick={() => speak(text, targetLang)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cs-border bg-cs-bg-secondary px-3 py-1.5 text-xs font-semibold text-cs-text transition hover:border-cs-cyan hover:text-cs-cyan focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
            aria-label={listenLabel}
          >
            <Volume2 className="h-3.5 w-3.5 shrink-0" />
            {!compact && <span>{listenLabel}</span>}
          </button>
        ) : (
          <>
            {paused ? (
              <button
                type="button"
                onClick={resume}
                className="inline-flex items-center gap-1 rounded-lg bg-cs-cyan px-2.5 py-1.5 text-xs font-semibold text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
                aria-label={t('tts.resume')}
              >
                <Play className="h-3.5 w-3.5 shrink-0" /> {t('tts.resume')}
              </button>
            ) : (
              <button
                type="button"
                onClick={pause}
                className="inline-flex items-center gap-1 rounded-lg bg-cs-warning px-2.5 py-1.5 text-xs font-semibold text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
                aria-label={t('tts.pause')}
              >
                <Pause className="h-3.5 w-3.5 shrink-0" /> {t('tts.pause')}
              </button>
            )}
            <button
              type="button"
              onClick={stop}
              className="inline-flex items-center gap-1 rounded-lg border border-cs-danger/40 bg-cs-danger/10 px-2.5 py-1.5 text-xs font-semibold text-cs-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
              aria-label={t('tts.stop')}
            >
              <Square className="h-3 w-3 shrink-0" /> {t('tts.stop')}
            </button>
          </>
        )}
        {!compact && (
          <select
            aria-label={t('tts.speed')}
            value={rate}
            onChange={(e) => setRate(Number(e.target.value))}
            className="rounded-lg border border-cs-border bg-cs-bg-secondary px-2 py-1 text-xs text-cs-muted focus:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
          >
            <option value={0.8}>0.8x</option>
            <option value={1}>1.0x</option>
            <option value={1.25}>1.25x</option>
          </select>
        )}
      </div>
      {warningMessage && (
        <span
          role="status"
          aria-live="polite"
          className="inline-flex max-w-sm items-start gap-1.5 rounded-lg border border-cs-warning/35 bg-cs-warning/10 px-2.5 py-1.5 text-[11px] leading-snug text-cs-warning"
        >
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>{warningMessage}</span>
        </span>
      )}
    </div>
  );
};
