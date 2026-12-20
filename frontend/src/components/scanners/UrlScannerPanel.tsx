import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Clipboard, Info, Link2, Loader2, Shield, Trash2 } from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import { useApp } from '../../contexts/AppContext';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

const SAMPLE_URLS = [
  { key: 'brand', url: 'http://sbi-kyc-update-login.verify.example.xyz/confirm' },
  { key: 'ipApk', url: 'http://198.51.100.14/downloads/eChallan.apk' },
  { key: 'shortener', url: 'https://bit.ly/example-offer' },
  { key: 'normal', url: 'https://www.example.com/about' },
];

export const UrlScannerPanel: React.FC = () => {
  const { t } = useTranslation();
  const { notify } = useApp();
  const [url, setUrl] = useState('');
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
      setUrl(clip.trim());
      setError(null);
    } catch {
      notify(t('scanUi.clipboardBlocked'), 'warning');
    }
  };

  const handleClear = () => {
    setUrl('');
    setResult(null);
    setError(null);
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!url.trim()) {
      setError(t('scanUi.urlRequired'));
      return;
    }
    setLoading(true);
    try {
      const res = await api.scanUrl(url.trim(), 'url');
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
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-cyan-500/10 text-cyan-700 dark:bg-cyan-500/15 dark:text-cyan-400">
              <Link2 className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-heading text-xl font-bold text-cs-text">
                {t('scanners.url.title')}
              </h2>
              <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
                {t('scanUi.urlSubtitle')}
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
              disabled={!url && !result && !error}
              className="cs-btn-secondary py-1.5 text-xs"
            >
              <Trash2 className="h-3.5 w-3.5" /> {t('common.clear')}
            </button>
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl border border-cs-cyan/30 bg-cs-cyan/10 p-3 text-xs leading-relaxed text-cs-text">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-700 dark:text-cyan-400" />
          <span>{t('scannerUi.staticOnlyNote')}</span>
        </div>

        <div className="relative">
          <Link2 className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-cs-muted" />
          <input
            type="text"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              if (error) setError(null);
            }}
            placeholder={t('scannerUi.urlPlaceholder')}
            aria-label={t('scanners.url.title')}
            className="cs-input pl-10 font-mono text-sm"
            autoComplete="off"
            spellCheck={false}
          />
        </div>

        <div className="space-y-2 border-t border-cs-border pt-4">
          <p className="text-xs font-semibold text-cs-muted">{t('scannerUi.tryExample')}</p>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_URLS.map((s) => (
              <button
                key={s.key}
                type="button"
                onClick={() => {
                  setUrl(s.url);
                  setResult(null);
                  setError(null);
                }}
                className="rounded-full border border-cs-border bg-cs-bg-secondary px-3 py-1.5 text-xs font-medium text-cs-text transition hover:border-cs-cyan hover:text-cs-cyan"
              >
                {t(`scanUi.urlExamples.${s.key}`)}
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
          {loading ? t('scannerUi.scanning') : t('scannerUi.scanUrlBtn')}
        </button>
      </form>

      {result && <RiskResultCard assessment={result} onReset={handleClear} />}
    </div>
  );
};
