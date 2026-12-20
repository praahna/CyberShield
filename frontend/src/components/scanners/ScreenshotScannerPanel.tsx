import React, { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  Shield,
  Trash2,
  Upload,
  XCircle,
} from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import { useApp } from '../../contexts/AppContext';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

interface UncertainWord {
  text: string;
  confidence: number;
  reason: string;
}

interface OcrMeta {
  extraction_status: 'success' | 'review_required' | 'unable';
  ocr_confidence: number;
  quality_score: number;
  detected_language_labels: string[];
  used_languages: string[];
  preprocessing_used?: string;
  auto_detect_used?: boolean;
  uncertain_words: UncertainWord[];
  quality_warnings: string[];
  image_metrics?: {
    sharpness_score?: number;
    dark_mode_detected?: boolean;
    low_resolution?: boolean;
    skew_corrected_deg?: number;
  };
}

export const ScreenshotScannerPanel: React.FC = () => {
  const { t } = useTranslation();
  const { health } = useApp();
  const fileRef = useRef<HTMLInputElement>(null);

  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [autoDetect, setAutoDetect] = useState(true);
  const [ocrLangs, setOcrLangs] = useState<string[]>(['eng']);
  const [extractedText, setExtractedText] = useState('');
  const [extracting, setExtracting] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [ocrMeta, setOcrMeta] = useState<OcrMeta | null>(null);
  const [unableMessage, setUnableMessage] = useState<string | null>(null);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const ocrAvailable = health?.capabilities.ocr.available;

  const pickFile = (selected: File | null) => {
    setError(null);
    setOcrMeta(null);
    setUnableMessage(null);
    setResult(null);
    setExtractedText('');
    if (!selected) return;
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(selected.type)) {
      setError(t('scanUi.ocrFormatErr'));
      return;
    }
    if (preview) URL.revokeObjectURL(preview);
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
  };

  const clearImage = () => {
    if (preview) URL.revokeObjectURL(preview);
    setFile(null);
    setPreview(null);
    setExtractedText('');
    setOcrMeta(null);
    setUnableMessage(null);
    setResult(null);
    setError(null);
    if (fileRef.current) fileRef.current.value = '';
  };

  const toggleLang = (lang: string) => {
    setAutoDetect(false);
    setOcrLangs((prev) =>
      prev.includes(lang) ? (prev.length > 1 ? prev.filter((l) => l !== lang) : prev) : [...prev, lang],
    );
  };

  const handleExtract = async () => {
    if (!file) return;
    setExtracting(true);
    setError(null);
    setOcrMeta(null);
    setUnableMessage(null);
    setResult(null);
    try {
      const langsToSend = autoDetect ? ['auto'] : ocrLangs;
      const data = await api.extractScreenshot(file, langsToSend);
      setExtractedText(data.extracted_text || '');
      setOcrMeta({
        extraction_status: data.extraction_status || 'success',
        ocr_confidence: data.ocr_confidence ?? 0,
        quality_score: data.quality_score ?? 0,
        detected_language_labels: data.detected_language_labels || [],
        used_languages: data.used_languages || [],
        preprocessing_used: data.preprocessing_used,
        auto_detect_used: data.auto_detect_used,
        uncertain_words: data.uncertain_words || [],
        quality_warnings: data.quality_warnings || [],
        image_metrics: data.image_metrics,
      });
    } catch (err: any) {
      const respData = err?.response?.data;
      if (respData?.extraction_status === 'unable') {
        setExtractedText('');
        setUnableMessage(respData.error || t('scanUi.ocrUnableDefault'));
        setOcrMeta({
          extraction_status: 'unable',
          ocr_confidence: respData.ocr_confidence ?? 0,
          quality_score: respData.quality_score ?? 0,
          detected_language_labels: [],
          used_languages: respData.used_languages || [],
          uncertain_words: [],
          quality_warnings: respData.quality_warning ? [respData.quality_warning] : [],
          image_metrics: respData.image_metrics,
        });
      } else {
        setError(extractErrorMessage(err, t('scanUi.ocrFailDefault')));
      }
    } finally {
      setExtracting(false);
    }
  };

  const handleAnalyzeText = async () => {
    if (!extractedText.trim()) {
      setError(t('scanUi.ocrEmptyAnalyze'));
      return;
    }
    setAnalyzing(true);
    setError(null);
    try {
      // Tag as 'screenshot' so it is counted ONCE accurately (failed OCR is never counted)
      const res = await api.scanMessage(extractedText, 'screenshot');
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const confColor =
    (ocrMeta?.ocr_confidence ?? 0) >= 80
      ? 'bg-emerald-500'
      : (ocrMeta?.ocr_confidence ?? 0) >= 60
        ? 'bg-amber-500'
        : 'bg-red-500';

  return (
    <div className="space-y-6">
      <div className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-500/10 text-violet-600 dark:bg-violet-500/15 dark:text-violet-400">
            <ImageIcon className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-heading text-xl font-bold text-cs-text">
              {t('scanners.screenshot.title')}
            </h2>
            <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
              {t('scanners.screenshot.desc')}
            </p>
          </div>
        </div>

        {/* Honest unavailable notice when Tesseract is not installed */}
        {ocrAvailable === false && (
          <div className="space-y-1.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-cs-text">
            <p className="flex items-center gap-2 font-bold text-amber-700 dark:text-amber-400">
              <AlertTriangle className="h-4 w-4 shrink-0" /> {t('scanUi.ocrUnavailableTitle')}
            </p>
            <p className="text-cs-muted">{t('scanUi.ocrUnavailableDesc')}</p>
          </div>
        )}

        {/* Language Mode Selection */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="font-semibold text-cs-muted">{t('scanUi.ocrLangLabel')}</span>
          <label
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 font-semibold transition ${
              autoDetect
                ? 'border-cs-cyan bg-cs-cyan/15 text-cyan-700 dark:text-cyan-400'
                : 'border-cs-border bg-cs-bg-secondary text-cs-text'
            }`}
          >
            <input
              type="checkbox"
              checked={autoDetect}
              onChange={(e) => setAutoDetect(e.target.checked)}
              className="accent-cyan-500"
            />
            <span>{t('scanUi.autoDetect')}</span>
          </label>
          {[
            { code: 'eng', label: 'English (eng)' },
            { code: 'kan', label: 'Kannada (kan)' },
            { code: 'hin', label: 'Hindi (hin)' },
          ].map((l) => (
            <label
              key={l.code}
              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 transition ${
                !autoDetect && ocrLangs.includes(l.code)
                  ? 'border-cs-accent bg-cs-accent/15 text-cs-text'
                  : 'border-cs-border bg-cs-bg-secondary text-cs-muted'
              }`}
            >
              <input
                type="checkbox"
                checked={!autoDetect && ocrLangs.includes(l.code)}
                onChange={() => toggleLang(l.code)}
                className="accent-blue-500"
              />
              <span>{l.label}</span>
            </label>
          ))}
        </div>

        {/* Professional Drag & Drop Upload Area */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            if (!isDragging) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            pickFile(e.dataTransfer.files?.[0] ?? null);
          }}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition ${
            isDragging
              ? 'border-cs-cyan bg-cs-cyan/10'
              : 'border-cs-border bg-cs-bg-secondary/60 hover:border-cs-accent'
          }`}
        >
          {preview ? (
            <div className="w-full space-y-4">
              <div className="mx-auto overflow-hidden rounded-xl border border-cs-border bg-cs-bg p-2 sm:max-w-lg">
                <img
                  src={preview}
                  alt={t('scanUi.ocrPreviewAlt')}
                  className="mx-auto max-h-72 rounded-lg object-contain"
                />
              </div>
              {file && (
                <p className="text-[11px] font-medium text-cs-muted">
                  {file.name} • {(file.size / 1024).toFixed(0)} KB
                </p>
              )}
              <div className="flex flex-wrap justify-center gap-2">
                <button
                  type="button"
                  onClick={handleExtract}
                  disabled={extracting}
                  className="cs-btn-primary text-xs"
                >
                  {extracting ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : ocrMeta ? (
                    <RefreshCw className="h-4 w-4" />
                  ) : (
                    <FileText className="h-4 w-4" />
                  )}
                  {extracting
                    ? t('scanUi.ocrExtracting')
                    : ocrMeta
                      ? t('scanUi.ocrRetry')
                      : t('scannerUi.extractTextBtn')}
                </button>
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  disabled={extracting}
                  className="cs-btn-secondary text-xs"
                >
                  <Upload className="h-4 w-4" /> {t('scanUi.ocrReplace')}
                </button>
                <button type="button" onClick={clearImage} className="cs-btn-secondary text-xs">
                  <Trash2 className="h-4 w-4" /> {t('scanUi.ocrRemove')}
                </button>
              </div>
            </div>
          ) : (
            <div className="space-y-3 py-5">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-500/10 text-violet-600 dark:bg-violet-500/15 dark:text-violet-400">
                <ImageIcon className="h-6 w-6" />
              </div>
              <p className="text-sm font-semibold text-cs-text">{t('scanUi.ocrDropTitle')}</p>
              <p className="text-xs text-cs-muted">{t('scanUi.ocrDropHint')}</p>
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="cs-btn-secondary text-xs"
              >
                <Upload className="h-4 w-4" /> {t('scanUi.ocrSelectBtn')}
              </button>
            </div>
          )}
          <input
            ref={fileRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
          />
        </div>

        {/* 3-State OCR Status Card (explicitly separate from Scam Risk Score) */}
        {ocrMeta && (
          <div
            className={`space-y-3 rounded-2xl border p-4 text-xs ${
              ocrMeta.extraction_status === 'success'
                ? 'border-emerald-500/40 bg-emerald-500/10'
                : ocrMeta.extraction_status === 'review_required'
                  ? 'border-amber-500/40 bg-amber-500/10'
                  : 'border-red-500/40 bg-red-500/10'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-bold text-cs-text">
                {ocrMeta.extraction_status === 'success' && (
                  <>
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                    {t('scanUi.ocrStatusSuccess')}
                  </>
                )}
                {ocrMeta.extraction_status === 'review_required' && (
                  <>
                    <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                    {t('scanUi.ocrStatusReview')}
                  </>
                )}
                {ocrMeta.extraction_status === 'unable' && (
                  <>
                    <XCircle className="h-4 w-4 text-red-600 dark:text-red-400" />
                    {t('scanUi.ocrStatusUnable')}
                  </>
                )}
              </span>

              {ocrMeta.detected_language_labels.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-cs-muted">{t('scanUi.detectedLabel')}:</span>
                  {ocrMeta.detected_language_labels.map((lbl) => (
                    <span
                      key={lbl}
                      className="rounded-full border border-cs-border bg-cs-card px-2.5 py-0.5 text-[11px] font-semibold text-cs-cyan"
                    >
                      {lbl}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {unableMessage && (
              <p className="text-sm font-medium text-cs-text">{unableMessage}</p>
            )}

            {ocrMeta.extraction_status !== 'unable' && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-cs-text">{t('scanUi.ocrConfLabel')}</span>
                  <span className="font-bold tabular-nums text-cs-text">
                    {ocrMeta.ocr_confidence.toFixed(1)}%
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-cs-bg-secondary">
                  <div
                    className={`h-full transition-all ${confColor}`}
                    style={{ width: `${Math.min(100, Math.max(0, ocrMeta.ocr_confidence))}%` }}
                  />
                </div>
                <div className="flex flex-wrap gap-3 text-[11px] text-cs-muted">
                  <span>{ocrMeta.used_languages.join('+')}</span>
                  {ocrMeta.image_metrics?.dark_mode_detected && (
                    <span>{t('scanUi.ocrDarkInverted')}</span>
                  )}
                  {ocrMeta.image_metrics?.sharpness_score !== undefined && (
                    <span>
                      {t('scanUi.ocrSharpness')}: {ocrMeta.image_metrics.sharpness_score}
                    </span>
                  )}
                </div>
              </div>
            )}

            {ocrMeta.quality_warnings.length > 0 && (
              <ul className="list-disc space-y-1 pl-5 text-cs-muted">
                {ocrMeta.quality_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            )}

            {ocrMeta.uncertain_words.length > 0 && (
              <div className="space-y-1.5 rounded-xl border border-amber-500/35 bg-cs-card p-3">
                <p className="font-bold text-amber-700 dark:text-amber-400">
                  {t('scanUi.ocrUncertainTitle')}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {ocrMeta.uncertain_words.map((u, i) => (
                    <span
                      key={`${u.text}-${i}`}
                      title={u.reason}
                      className="rounded-md border border-amber-500/50 bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-cs-text"
                    >
                      {u.text} <span className="text-cs-muted">({Math.round(u.confidence)}%)</span>
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-400"
          >
            {error}
          </p>
        )}

        {/* Review & Edit Extracted Text */}
        <div className="space-y-2 border-t border-cs-border pt-4">
          <label className="text-xs font-semibold text-cs-text">
            {t('scanUi.ocrReviewLabel')}
          </label>
          <textarea
            rows={5}
            value={extractedText}
            onChange={(e) => {
              setExtractedText(e.target.value);
              if (error) setError(null);
            }}
            placeholder={t('scanUi.ocrReviewPlaceholder')}
            className="cs-input text-sm leading-relaxed"
          />
          <button
            type="button"
            onClick={handleAnalyzeText}
            disabled={analyzing || (!extractedText.trim() && ocrMeta?.extraction_status === 'unable')}
            className="cs-btn-primary w-full py-3 sm:w-auto"
          >
            {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Shield className="h-4 w-4" />}
            {analyzing ? t('scannerUi.scanning') : t('scanUi.ocrAnalyzeBtn')}
          </button>
        </div>
      </div>

      {result && <RiskResultCard assessment={result} onReset={clearImage} />}
    </div>
  );
};
