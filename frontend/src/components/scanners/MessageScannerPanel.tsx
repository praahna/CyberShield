import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Clipboard, Info, Loader2, MessageSquareWarning, Shield, Trash2 } from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import { useApp } from '../../contexts/AppContext';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

const EXAMPLES = [
  {
    key: 'phishingOtp',
    text: 'URGENT: Dear customer, your ExampleBank account will be blocked within 2 hours. Share your OTP immediately or verify at http://examplebank-kyc-update.example.xyz',
  },
  {
    key: 'defensiveTip',
    text: 'Safety Alert: Never share your OTP, UPI PIN, or password with anyone. Your bank never asks for confidential codes over a phone call.',
  },
  {
    key: 'fakeKycKn',
    text: 'ತುರ್ತು: ನಿಮ್ಮ KYC ಅವಧಿ ಮುಗಿದಿದೆ. ತಕ್ಷಣ ನಿಮ್ಮ OTP ಹೇಳಿ, ಇಲ್ಲದಿದ್ದರೆ ನಿಮ್ಮ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ.',
  },
  {
    key: 'digitalArrestHi',
    text: 'सीबीआई केस दर्ज है। आप डिजिटल अरेस्ट में हैं। तुरंत पैसे सुरक्षित खाते में ट्रांसफर करें और किसी को मत बताएं।',
  },
];

export const MessageScannerPanel: React.FC = () => {
  const { t } = useTranslation();
  const { notify } = useApp();
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handlePaste = async () => {
    try {
      const clip = await navigator.clipboard.readText();
      if (!clip) {
        notify(t('scanUi.clipboardEmpty'), 'info');
        return;
      }
      setText(clip.slice(0, 10000));
      setError(null);
    } catch {
      notify(t('scanUi.clipboardBlocked'), 'warning');
    }
  };

  const handleClear = () => {
    setText('');
    setResult(null);
    setError(null);
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!text.trim()) {
      setError(t('scanUi.msgRequired'));
      return;
    }
    setLoading(true);
    try {
      const res = await api.scanMessage(text, 'message');
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleAnalyze} className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-500/10 text-blue-600 dark:bg-blue-500/15 dark:text-blue-400">
              <MessageSquareWarning className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-heading text-xl font-bold text-cs-text">
                {t('scanners.message.title')}
              </h2>
              <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
                {t('scanUi.msgSubtitle')}
              </p>
            </div>
          </div>

          <div className="flex gap-2">
            <button type="button" onClick={handlePaste} className="cs-btn-secondary py-1.5 text-xs">
              <Clipboard className="h-3.5 w-3.5" /> {t('common.paste')}
            </button>
            <button
              type="button"
              onClick={handleClear}
              disabled={!text && !result && !error}
              className="cs-btn-secondary py-1.5 text-xs"
            >
              <Trash2 className="h-3.5 w-3.5" /> {t('common.clear')}
            </button>
          </div>
        </div>

        <div className="space-y-2">
          <textarea
            rows={6}
            maxLength={10000}
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              if (error) setError(null);
            }}
            placeholder={t('scannerUi.msgPlaceholder')}
            aria-label={t('scanners.message.title')}
            className="cs-input resize-y text-sm leading-relaxed"
          />

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-cs-muted">
            <span className="inline-flex items-center gap-1.5">
              <Info className="h-3.5 w-3.5 shrink-0 text-cs-cyan" />
              {t('common.privacyNote')}
            </span>
            <span className="rounded-md border border-cs-border bg-cs-bg-secondary px-2 py-0.5 font-mono text-[11px] tabular-nums">
              {text.length.toLocaleString()} / 10,000 {t('common.characters')}
            </span>
          </div>
        </div>

        {/* Fictional example pills */}
        <div className="space-y-2 border-t border-cs-border pt-4">
          <p className="text-xs font-semibold text-cs-muted">{t('scannerUi.tryExample')}</p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((ex) => (
              <button
                key={ex.key}
                type="button"
                onClick={() => {
                  setText(ex.text);
                  setResult(null);
                  setError(null);
                }}
                className="rounded-full border border-cs-border bg-cs-bg-secondary px-3 py-1.5 text-xs font-medium text-cs-text transition hover:border-cs-cyan hover:text-cs-cyan"
              >
                {t(`scanUi.msgExamples.${ex.key}`)}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-400"
          >
            {error}
          </p>
        )}

        <button type="submit" disabled={loading} className="cs-btn-primary w-full py-3 sm:w-auto">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Shield className="h-4 w-4" />}
          {loading ? t('scannerUi.scanning') : t('common.analyze')}
        </button>
      </form>

      {result && <RiskResultCard assessment={result} onReset={handleClear} />}
    </div>
  );
};
