import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Clipboard,
  Loader2,
  PhoneCall,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import { useApp } from '../../contexts/AppContext';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

const DA_EXAMPLES = [
  {
    key: 'courierCbi',
    text: 'A caller claiming to be from FedEx and Mumbai CBI says a parcel with my Aadhaar has illegal drugs. They put me under digital arrest, told me to stay on Skype video call, not tell my family, and transfer a refundable security deposit to RBI verification account.',
  },
  {
    key: 'traiHi',
    text: 'ट्राई अधिकारी बोल रहा हूँ, आपका आधार मनी लॉन्ड्रिंग में है। वीडियो कॉल पर बने रहें, किसी को मत बताएं और तुरंत पैसे सत्यापन खाते में ट्रांसफर करें।',
  },
  {
    key: 'awareness',
    text: 'Police never arrest anyone through WhatsApp video calls. There is no such thing as digital arrest in India.',
  },
];

export const DigitalArrestPanel: React.FC = () => {
  const { t } = useTranslation();
  const { notify } = useApp();
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const rawRedFlags = t('scanUi.daRedFlags', { returnObjects: true });
  const redFlags = Array.isArray(rawRedFlags) ? (rawRedFlags as string[]) : [];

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
      setError(t('scanUi.daRequired'));
      return;
    }
    setLoading(true);
    try {
      const res = await api.scanDigitalArrest(text);
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Urgent Educational Notice */}
      <div className="cs-card border-red-500/40 bg-red-500/10 p-5">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
          <div className="space-y-1">
            <h2 className="flex items-center gap-2 font-heading text-lg font-extrabold text-red-600 dark:text-red-400">
              <ShieldAlert className="h-5 w-5 shrink-0" />
              {t('scanUi.daAlertTitle')}
            </h2>
            <p className="max-w-2xl text-xs leading-relaxed text-cs-text/90">
              {t('scanUi.daAlertDesc')}
            </p>
          </div>
          <div className="flex flex-wrap gap-2 lg:shrink-0">
            <a href="tel:1930" className="cs-btn-danger py-2 text-xs">
              <PhoneCall className="h-3.5 w-3.5" /> {t('home.call1930')}
            </a>
            <a href="tel:112" className="cs-btn-warning py-2 text-xs">
              <PhoneCall className="h-3.5 w-3.5" /> {t('home.call112')}
            </a>
            <Link to="/emergency" className="cs-btn-secondary py-2 text-xs">
              {t('scanUi.reportingGuide')}
            </Link>
          </div>
        </div>
      </div>

      {/* Warning Sign Reference Strip */}
      {redFlags.length > 0 && (
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {redFlags.map((flag, i) => (
            <div
              key={i}
              className="flex items-start gap-2 rounded-xl border border-cs-border bg-cs-bg-secondary p-3 text-xs leading-snug text-cs-text"
            >
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
              <span>{flag}</span>
            </div>
          ))}
        </div>
      )}

      <form onSubmit={handleAnalyze} className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-500/10 text-red-600 dark:bg-red-500/15 dark:text-red-400">
              <ShieldAlert className="h-5 w-5" />
            </div>
            <div>
              <h3 className="font-heading text-xl font-bold text-cs-text">
                {t('scanners.digitalArrest.title')}
              </h3>
              <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
                {t('scanners.digitalArrest.desc')}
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

        <textarea
          rows={5}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            if (error) setError(null);
          }}
          placeholder={t('scannerUi.daPlaceholder')}
          aria-label={t('scanners.digitalArrest.title')}
          className="cs-input text-sm leading-relaxed"
        />

        <div className="space-y-2 border-t border-cs-border pt-4">
          <p className="text-xs font-semibold text-cs-muted">{t('scannerUi.tryExample')}</p>
          <div className="flex flex-wrap gap-2">
            {DA_EXAMPLES.map((ex) => (
              <button
                key={ex.key}
                type="button"
                onClick={() => {
                  setText(ex.text);
                  setResult(null);
                  setError(null);
                }}
                className="rounded-full border border-cs-border bg-cs-bg-secondary px-3 py-1.5 text-xs font-medium text-cs-text transition hover:border-red-500/60 hover:text-red-500"
              >
                {t(`scanUi.daExamples.${ex.key}`)}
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
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldAlert className="h-4 w-4" />}
          {loading ? t('scannerUi.scanning') : t('scannerUi.detectDigitalArrest')}
        </button>
      </form>

      {result && <RiskResultCard assessment={result} onReset={handleClear} />}
    </div>
  );
};
