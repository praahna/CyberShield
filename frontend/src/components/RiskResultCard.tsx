import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Download,
  HelpCircle,
  Info,
  PhoneCall,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import type { RiskAssessment } from '../types';
import { SpeakButton } from './SpeakButton';
import { scoreRatioToWords, type SpeechLang } from '../utils/numberToWords';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { translateRiskLevel } from '../utils/i18nContent';

interface RiskResultCardProps {
  assessment: RiskAssessment;
  onReset: () => void;
}

export const RiskResultCard: React.FC<RiskResultCardProps> = ({ assessment, onReset }) => {
  const { t } = useTranslation();
  const { notify, language } = useApp();
  const [downloading, setDownloading] = useState(false);
  const [techOpen, setTechOpen] = useState(false);

  const isUnable = assessment.risk_level === 'Unable to Assess' || assessment.risk_score === null;
  const score = assessment.risk_score ?? 0;
  const localizedLevel = translateRiskLevel(assessment.risk_level, t);

  const palette = isUnable
    ? {
        stroke: '#94A3B8',
        text: 'text-cs-muted',
        bg: 'bg-slate-500/10 border-slate-500/30',
        topAccent: 'border-t-slate-400',
        icon: HelpCircle,
      }
    : assessment.risk_level === 'High Risk'
      ? {
          stroke: '#EF4444',
          text: 'text-red-600 dark:text-red-400',
          bg: 'bg-red-500/10 border-red-500/35',
          topAccent: 'border-t-red-500',
          icon: ShieldAlert,
        }
      : assessment.risk_level === 'Medium Risk'
        ? {
            stroke: '#F59E0B',
            text: 'text-amber-700 dark:text-amber-400',
            bg: 'bg-amber-500/10 border-amber-500/35',
            topAccent: 'border-t-amber-500',
            icon: AlertTriangle,
          }
        : {
            stroke: '#22C55E',
            text: 'text-emerald-700 dark:text-emerald-400',
            bg: 'bg-emerald-500/10 border-emerald-500/35',
            topAccent: 'border-t-emerald-500',
            icon: CheckCircle2,
          };

  const StatusIcon = palette.icon;
  const radius = 58;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = isUnable ? circumference : circumference * (1 - score / 100);

  // Short, calm, plain-language summary for everyday & elderly users
  const plainSummary = isUnable
    ? t('risk.summaryUnable')
    : assessment.risk_level === 'High Risk'
      ? t('risk.summaryHigh', { category: assessment.suspected_category })
      : assessment.risk_level === 'Medium Risk'
        ? t('risk.summaryMedium', { category: assessment.suspected_category })
        : t('risk.summaryLow');

  // Separate, natural conversational speech script (never reads raw "100 / 100 HIGH RISK"!)
  const speechLang: SpeechLang = language === 'kn' || language === 'hi' ? language : 'en';
  const spokenRatio = scoreRatioToWords(score, 100, speechLang);
  const topRecs = assessment.recommendations.slice(0, 4).join(' ');
  const spokenSummary = isUnable
    ? t('risk.spokenUnable', { reason: assessment.limitations })
    : assessment.risk_level === 'High Risk'
      ? t('risk.spokenHigh', {
          ratio: spokenRatio,
          category: assessment.suspected_category,
          recommendations: topRecs,
        })
      : assessment.risk_level === 'Medium Risk'
        ? t('risk.spokenMedium', {
            ratio: spokenRatio,
            category: assessment.suspected_category,
            recommendations: topRecs,
          })
        : t('risk.spokenLow', {
            ratio: spokenRatio,
            recommendations: topRecs,
          });

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      await api.downloadPdfReport({
        ...assessment,
        language,
      } as RiskAssessment & { language: string });
      notify(t('risk.pdfSuccess'), 'success');
    } catch (err) {
      notify(extractErrorMessage(err, t('risk.pdfError')), 'error');
    } finally {
      setDownloading(false);
    }
  };

  const isPaymentQr =
    assessment.input_type === 'qr' &&
    /upi|payment/i.test(assessment.suspected_category || '');

  const hasUrlMeta =
    (assessment.input_type === 'url' || assessment.input_type === 'qr') &&
    Boolean(assessment.metadata?.hostname);

  const hasAppPermMeta =
    assessment.input_type === 'app' &&
    Array.isArray(assessment.metadata?.permission_notes) &&
    assessment.metadata.permission_notes.length > 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className={`cs-card space-y-6 border-t-4 p-5 sm:p-7 ${palette.topAccent}`}
      aria-live="polite"
    >
      {/* Prominent non-technical caution banners */}
      {isPaymentQr && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs leading-relaxed text-cs-text">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" />
          <span>
            <strong className="text-amber-700 dark:text-amber-400">
              {t('scanUi.qrPaymentBannerTitle')}:{' '}
            </strong>
            {t('scanUi.qrPaymentBannerDesc')}
          </span>
        </div>
      )}

      {assessment.metadata?.is_shortener && assessment.metadata?.shortener_warning && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs leading-relaxed text-cs-text">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" />
          <span>
            <strong className="text-amber-700 dark:text-amber-400">
              {t('risk.shortenerWarning')}:{' '}
            </strong>
            {assessment.metadata.shortener_warning}
          </span>
        </div>
      )}

      {/* 1. Risk Score and Classification + 2. Short Plain-Language Summary */}
      <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-start">
        <div className="relative flex h-36 w-36 shrink-0 items-center justify-center">
          <svg className="h-36 w-36 -rotate-90" viewBox="0 0 140 140" aria-hidden="true">
            <circle
              cx="70"
              cy="70"
              r={radius}
              stroke="rgba(148,163,184,0.22)"
              strokeWidth="12"
              fill="none"
            />
            <motion.circle
              cx="70"
              cy="70"
              r={radius}
              stroke={palette.stroke}
              strokeWidth="12"
              strokeLinecap="round"
              fill="none"
              strokeDasharray={circumference}
              initial={{ strokeDashoffset: circumference }}
              animate={{ strokeDashoffset: dashOffset }}
              transition={{ duration: 0.75, ease: 'easeOut' }}
            />
          </svg>
          <div className="absolute flex flex-col items-center text-center">
            <span className={`font-heading text-3xl font-extrabold tabular-nums ${palette.text}`}>
              {isUnable ? '—' : score}
            </span>
            <span className="text-[11px] font-medium text-cs-muted">
              {isUnable ? 'N/A' : '/ 100'}
            </span>
          </div>
        </div>

        <div className="flex-1 space-y-3 text-center sm:text-left">
          <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 text-sm font-bold ${palette.bg} ${palette.text}`}
            >
              <StatusIcon className="h-4 w-4 shrink-0" />
              {localizedLevel}
            </span>
          </div>

          <h3 className="font-heading text-xl font-bold text-cs-text sm:text-2xl">
            {assessment.suspected_category}
          </h3>

          {/* Short Plain-Language Summary */}
          <p className="text-sm leading-relaxed text-cs-text/90 sm:text-base">{plainSummary}</p>

          {/* Actions */}
          <div className="flex flex-wrap items-center justify-center gap-2 pt-1.5 sm:justify-start">
            <SpeakButton text={spokenSummary} label={t('risk.listenResult')} />
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloading}
              className="cs-btn-secondary py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5" />
              {downloading ? t('common.loading') : t('risk.downloadPdf')}
            </button>
            <button type="button" onClick={onReset} className="cs-btn-secondary py-1.5 text-xs">
              <RefreshCw className="h-3.5 w-3.5" />
              {t('risk.scanAgain')}
            </button>
            {(assessment.risk_level === 'High Risk' ||
              assessment.risk_level === 'Medium Risk') && (
              <Link
                to="/emergency"
                className={
                  assessment.risk_level === 'High Risk'
                    ? 'cs-btn-danger py-1.5 text-xs'
                    : 'cs-btn-warning py-1.5 text-xs'
                }
              >
                <PhoneCall className="h-3.5 w-3.5" />
                {t('risk.emergencyBtn')}
              </Link>
            )}
          </div>
        </div>
      </div>

      {/* 3. Recommended Safety Actions */}
      <div className="space-y-2.5 border-t border-cs-border pt-5">
        <h4 className="font-heading text-base font-bold text-cs-text">
          {t('risk.recommendations')}
        </h4>
        <ul className="space-y-2">
          {assessment.recommendations.map((rec, i) => (
            <li
              key={i}
              className="flex items-start gap-2.5 rounded-xl border border-cs-border bg-cs-bg-secondary px-4 py-3 text-sm leading-relaxed text-cs-text"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <span>{rec}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* 4. Detected Warning Signs (Plain Language — NO rule IDs, weights, or trigger dumps) */}
      <div className="space-y-3 border-t border-cs-border pt-5">
        <h4 className="font-heading text-base font-bold text-cs-text">
          {t('risk.warningSigns')} ({assessment.indicators.length})
        </h4>
        {assessment.indicators.length === 0 ? (
          <p className="rounded-xl border border-cs-border bg-cs-bg-secondary p-4 text-sm leading-relaxed text-cs-muted">
            {isUnable ? assessment.limitations : t('risk.zeroNote')}
          </p>
        ) : (
          <div className="space-y-2.5">
            {assessment.indicators.map((ind) => (
              <div
                key={`${ind.rule_id}-${ind.title}`}
                className="flex items-start gap-3 rounded-xl border border-cs-border bg-cs-bg-secondary p-4"
              >
                {ind.severity === 'high' ? (
                  <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-red-400" />
                ) : ind.severity === 'medium' ? (
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-700 dark:text-amber-400" />
                ) : (
                  <Info className="mt-0.5 h-5 w-5 shrink-0 text-blue-600 dark:text-blue-400" />
                )}
                <div className="min-w-0 flex-1 space-y-1">
                  <p className="text-sm font-bold text-cs-text">{ind.title}</p>
                  <p className="text-sm leading-relaxed text-cs-muted">{ind.explanation}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 5. Collapsible Technical Details (collapsed by default) */}
      <div className="overflow-hidden rounded-xl border border-cs-border bg-cs-bg-secondary/50">
        <button
          type="button"
          onClick={() => setTechOpen((v) => !v)}
          aria-expanded={techOpen}
          className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left text-xs font-semibold text-cs-muted transition hover:bg-cs-bg-secondary hover:text-cs-text"
        >
          <span>{t('risk.techDetailsTitle')}</span>
          <ChevronDown
            className={`h-4 w-4 shrink-0 transition-transform duration-150 ${
              techOpen ? 'rotate-180' : ''
            }`}
          />
        </button>

        {techOpen && (
          <div className="space-y-4 border-t border-cs-border p-4 text-xs">
            {/* Risk band scale & input source */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="rounded-full border border-cs-border bg-cs-card px-2.5 py-0.5 font-mono text-[11px] text-cs-muted">
                {t('risk.sourceLabel')}: {assessment.input_type.replace('_', ' ').toUpperCase()}
              </span>
              <div className="flex flex-wrap items-center gap-3 text-[11px] font-semibold">
                <span className="inline-flex items-center gap-1.5 text-emerald-700 dark:text-emerald-400">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  {t('risk.scaleLow')}
                </span>
                <span className="inline-flex items-center gap-1.5 text-amber-700 dark:text-amber-400">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  {t('risk.scaleMed')}
                </span>
                <span className="inline-flex items-center gap-1.5 text-red-600 dark:text-red-400">
                  <span className="h-2 w-2 rounded-full bg-red-500" />
                  {t('risk.scaleHigh')}
                </span>
              </div>
            </div>

            {/* Static URL Metadata */}
            {hasUrlMeta && (
              <div className="grid grid-cols-2 gap-3 rounded-xl border border-cs-border bg-cs-card p-3.5 sm:grid-cols-3 lg:grid-cols-4">
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.hostname')}</p>
                  <p className="truncate font-mono font-semibold text-cs-text" title={assessment.metadata!.hostname}>
                    {assessment.metadata!.hostname}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.regDomain')}</p>
                  <p className="truncate font-mono font-semibold text-cs-text">
                    {assessment.metadata!.registered_domain || 'N/A'}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.protocol')}</p>
                  <p className="font-semibold text-cs-text">
                    {String(assessment.metadata!.protocol || '—').toUpperCase()}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.subdomains')}</p>
                  <p className="font-semibold text-cs-text">
                    {assessment.metadata!.subdomain_count ?? 0}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.fileExt')}</p>
                  <p className="font-semibold text-cs-text">
                    {assessment.metadata!.file_extension || t('risk.none')}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.urlLength')}</p>
                  <p className="font-semibold text-cs-text">
                    {assessment.metadata!.url_length ?? '—'}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.isShortener')}</p>
                  <p className="font-semibold text-cs-text">
                    {assessment.metadata!.is_shortener ? t('risk.yesUnknown') : t('risk.no')}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-cs-muted">{t('risk.visitedRemotely')}</p>
                  <p className="font-semibold text-emerald-700 dark:text-emerald-400">
                    {t('risk.noStaticOnly')}
                  </p>
                </div>
              </div>
            )}

            {/* App Permission Context Breakdown */}
            {hasAppPermMeta && (
              <div className="space-y-2">
                <p className="font-bold uppercase tracking-wider text-cs-muted">
                  {t('risk.permissionReview')}
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {assessment.metadata!.permission_notes.map((p: any) => (
                    <div
                      key={p.permission}
                      className="rounded-lg border border-cs-border bg-cs-card p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-cs-text">{p.label}</span>
                        <span className="rounded bg-cs-bg-secondary px-1.5 py-0.5 text-[10px] font-bold uppercase text-cs-muted">
                          {p.risk}
                        </span>
                      </div>
                      <p className="mt-1 text-cs-muted">{p.note}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Internal Rule IDs, Weights & Trigger Context */}
            {assessment.indicators.length > 0 && (
              <div className="space-y-2">
                <p className="font-bold uppercase tracking-wider text-cs-muted">
                  {t('risk.ruleBreakdown')}
                </p>
                <div className="space-y-2">
                  {assessment.indicators.map((ind) => (
                    <div
                      key={`tech-${ind.rule_id}-${ind.title}`}
                      className="rounded-lg border border-cs-border bg-cs-card p-3 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-cs-text">
                          {ind.rule_id}
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-cs-bg-secondary px-2 py-0.5 text-[10px] font-bold uppercase text-cs-muted">
                            {ind.severity}
                          </span>
                          <span className="font-mono text-[11px] font-bold tabular-nums text-cs-cyan">
                            +{ind.weight}
                          </span>
                        </div>
                      </div>
                      <p className="text-[11px] text-cs-muted">{ind.title}</p>
                      {ind.evidence && (
                        <p className="rounded border border-cs-border bg-cs-bg-secondary px-2 py-1 font-mono text-[11px] text-cs-cyan break-all">
                          {t('risk.triggerContext')}: {ind.evidence}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* 6. Assessment Limitations */}
      <div className="flex items-start gap-3 rounded-xl border border-cs-border bg-cs-bg-secondary/60 p-4 text-xs leading-relaxed text-cs-muted">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cs-accent" />
        <div>
          <strong className="text-cs-text">{t('risk.limitations')}: </strong>
          {t('risk.indicativeNote')} {assessment.limitations}
        </div>
      </div>
    </motion.div>
  );
};
