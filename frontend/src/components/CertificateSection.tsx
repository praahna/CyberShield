import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Award,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Download,
  ExternalLink,
  Image as ImageIcon,
  Loader2,
  Lock,
  QrCode,
  Share2,
  ShieldCheck,
  X,
} from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { formatIstDate } from '../utils/datetime';
import {
  type CertLanguage,
  type CertificateRenderData,
  buildCertificatePdfBlob,
  buildCertificatePngBlob,
  canShareFiles,
  createCertificateFile,
  isIosBrowser,
  renderCertificateCanvas,
  shareCertificateFile,
} from '../utils/certificateRenderer';

export interface IssuedCertState {
  certificate_id: string;
  issued_date_ist: string;
  score: number;
  total_questions: number;
  percentage: number;
  recipient_name: string | null;
  consent_public_display: boolean;
  verification_url: string;
  is_local_verification: boolean;
  qr_data_url: string;
}

interface CertificateSectionProps {
  assessmentType: 'practice' | 'pre' | 'post';
  score: number;
  totalQuestions: number;
  percentage: number;
  attemptToken: string | null;
  verifiedAttempt: boolean;
  serverEligible?: boolean;
  checkingEligibility?: boolean;
  initialCertTab?: 'private' | 'verifiable';
  initialCertLang?: CertLanguage;
  initialIssuedCert?: IssuedCertState | null;
  onCertStateChange?: (patch: {
    certTab?: 'private' | 'verifiable';
    certLang?: CertLanguage;
    issuedCert?: IssuedCertState | null;
  }) => void;
}

function detectBrowserLabel(): string {
  if (typeof navigator === 'undefined') return 'Unknown';
  const ua = navigator.userAgent || '';
  if (/CriOS/i.test(ua)) return 'iOS Chrome';
  if (/FxiOS/i.test(ua)) return 'iOS Firefox';
  if (/iPad|iPhone|iPod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)) {
    return 'iOS Safari / WebKit';
  }
  if (/SamsungBrowser/i.test(ua)) return 'Samsung Internet';
  if (/Android/i.test(ua) && /Chrome/i.test(ua)) return 'Android Chrome';
  return 'Desktop / Other';
}

function formatBytes(bytes: number): string {
  if (!bytes) return '0 B';
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

export const CertificateSection: React.FC<CertificateSectionProps> = ({
  assessmentType,
  score,
  totalQuestions,
  percentage,
  attemptToken,
  verifiedAttempt,
  serverEligible = false,
  checkingEligibility = false,
  initialCertTab = 'private',
  initialCertLang,
  initialIssuedCert = null,
  onCertStateChange,
}) => {
  const { t } = useTranslation();
  const { language: siteLang, notify } = useApp();

  const [certTab, setCertTab] = useState<'private' | 'verifiable'>(
    initialIssuedCert ? 'verifiable' : initialCertTab,
  );
  const [certLang, setCertLang] = useState<CertLanguage>(initialCertLang || siteLang);
  // Private recipient name stays strictly in React memory — NEVER persisted or uploaded!
  const [recipientName, setRecipientName] = useState('');

  // NEVER preselect consent!
  const [consentAck, setConsentAck] = useState(false);
  const [consentPublicName, setConsentPublicName] = useState(false);

  const [issued, setIssued] = useState<IssuedCertState | null>(initialIssuedCert);
  const [issuing, setIssuing] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [showFallbackBar, setShowFallbackBar] = useState(false);
  const [copiedUrl, setCopiedUrl] = useState(false);

  // Pre-generated real Blob URLs & File objects — NEVER revoked while link is mounted!
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pngUrl, setPngUrl] = useState<string | null>(null);
  const [cachedPdfFile, setCachedPdfFile] = useState<File | null>(null);
  const [cachedPngFile, setCachedPngFile] = useState<File | null>(null);
  const [filesReady, setFilesReady] = useState(false);
  const [lastDiagEvent, setLastDiagEvent] = useState<string>('idle');

  const previewRef = useRef<HTMLCanvasElement>(null);
  const issuedDateLocal = useMemo(() => formatIstDate(new Date()), []);
  const isIos = useMemo(() => isIosBrowser(), []);
  const isSecure = useMemo(
    () => (typeof window !== 'undefined' ? Boolean(window.isSecureContext) : false),
    [],
  );
  const hasShareApi = useMemo(
    () => typeof navigator !== 'undefined' && typeof navigator.share === 'function',
    [],
  );
  const shareSupported = useMemo(() => isSecure && canShareFiles(), [isSecure]);
  const browserLabel = useMemo(() => detectBrowserLabel(), []);

  // Backend PDF attachment endpoint for VERIFIABLE certificates only (reliable on iOS Chrome/Safari HTTP!)
  const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
  const serverPdfUrl =
    certTab === 'verifiable' && issued
      ? `${apiBase}/api/certificates/${encodeURIComponent(issued.certificate_id)}/pdf?lang=${certLang}`
      : null;

  // Sync server-recovered certificate record (e.g. after refresh on iPhone)
  useEffect(() => {
    if (initialIssuedCert && !issued) {
      setIssued(initialIssuedCert);
    }
  }, [initialIssuedCert, issued]);

  // Can issue verified certificate using EITHER in-memory token OR HttpOnly server session!
  const hasServerEligibility = Boolean(attemptToken || serverEligible);
  const canIssueNow =
    hasServerEligibility &&
    consentAck &&
    (!consentPublicName || Boolean(recipientName.trim()));

  const disabledReason = useMemo(() => {
    if (issued || certTab !== 'verifiable' || checkingEligibility) return null;
    if (!hasServerEligibility) return t('cert.eligibilityLostMsg');
    if (!consentAck) return t('cert.disableReasonConsent');
    if (consentPublicName && !recipientName.trim()) return t('cert.disableReasonName');
    return null;
  }, [issued, certTab, checkingEligibility, hasServerEligibility, consentAck, consentPublicName, recipientName, t]);

  const activeBaseName =
    certTab === 'verifiable' && issued
      ? `CyberShield_Certificate_${issued.certificate_id}`
      : 'CyberShield_Private_Certificate';

  const activeData: CertificateRenderData = useMemo(
    () => ({
      recipientName:
        certTab === 'verifiable' && issued
          ? (issued.consent_public_display ? issued.recipient_name || '' : '')
          : recipientName,
      assessmentType,
      score: certTab === 'verifiable' && issued ? issued.score : score,
      totalQuestions: certTab === 'verifiable' && issued ? issued.total_questions : totalQuestions,
      percentage: certTab === 'verifiable' && issued ? issued.percentage : percentage,
      issuedDateIst: certTab === 'verifiable' && issued ? issued.issued_date_ist : issuedDateLocal,
      certificateId: certTab === 'verifiable' && issued ? issued.certificate_id : null,
      qrDataUrl: certTab === 'verifiable' && issued ? issued.qr_data_url : null,
      language: certLang,
    }),
    [certTab, issued, recipientName, assessmentType, score, totalQuestions, percentage, issuedDateLocal, certLang],
  );

  // Persist non-sensitive certificate metadata upward to QuizPage sessionStorage
  useEffect(() => {
    onCertStateChange?.({ certTab, certLang, issuedCert: issued });
  }, [certTab, certLang, issued, onCertStateChange]);

  // Pre-render live preview + pre-generate REAL Blob URLs and Files (never revoked while active!)
  useEffect(() => {
    let active = true;
    let createdPdfUrl: string | null = null;
    let createdPngUrl: string | null = null;

    setFilesReady(false);
    setError(null);

    const drawAndPrepare = async () => {
      try {
        const hiRes = await renderCertificateCanvas(activeData);
        if (!active) return;

        if (previewRef.current) {
          const preview = previewRef.current;
          preview.width = hiRes.width;
          preview.height = hiRes.height;
          const pCtx = preview.getContext('2d');
          if (pCtx) {
            pCtx.clearRect(0, 0, preview.width, preview.height);
            pCtx.drawImage(hiRes, 0, 0);
          }
        }

        const [pngBlob, pdfBlob] = await Promise.all([
          buildCertificatePngBlob(activeData),
          buildCertificatePdfBlob(activeData),
        ]);
        if (!active) return;

        if (!pngBlob.size || !pdfBlob.size) {
          throw new Error('Generated certificate file was empty.');
        }

        const pngFile = createCertificateFile(pngBlob, `${activeBaseName}.png`);
        const pdfFile = createCertificateFile(pdfBlob, `${activeBaseName}.pdf`);
        createdPngUrl = URL.createObjectURL(pngBlob);
        createdPdfUrl = URL.createObjectURL(pdfBlob);

        setCachedPngFile(pngFile);
        setCachedPdfFile(pdfFile);
        setPngUrl(createdPngUrl);
        setPdfUrl(createdPdfUrl);
        setFilesReady(true);
        setLastDiagEvent(`ready (pdf=${formatBytes(pdfBlob.size)}, png=${formatBytes(pngBlob.size)})`);
      } catch (err) {
        if (!active) return;
        const msg = err instanceof Error ? err.message : 'Canvas generation failed.';
        setLastDiagEvent(`prep-error: ${msg}`);
        setError(t('cert.downloadErr'));
      }
    };

    const timer = window.setTimeout(() => {
      void drawAndPrepare();
    }, 80);

    return () => {
      active = false;
      window.clearTimeout(timer);
      // Delay revoking previous URLs generously so in-flight mobile saves are never aborted
      if (createdPdfUrl) {
        const toRevoke = createdPdfUrl;
        window.setTimeout(() => URL.revokeObjectURL(toRevoke), 120000);
      }
      if (createdPngUrl) {
        const toRevoke = createdPngUrl;
        window.setTimeout(() => URL.revokeObjectURL(toRevoke), 120000);
      }
    };
  }, [activeData, activeBaseName, t]);

  const handleIssueVerifiable = async () => {
    if (!hasServerEligibility) {
      setError(t('cert.eligibilityLostMsg'));
      return;
    }
    if (!consentAck) {
      setError(t('cert.consentRequiredErr'));
      return;
    }
    if (consentPublicName && !recipientName.trim()) {
      setError(t('cert.nameRequiredErr'));
      return;
    }

    setError(null);
    setStatusMsg(null);
    setShowFallbackBar(false);
    setIssuing(true);
    try {
      const res = await api.issueCertificate({
        attempt_token: attemptToken || undefined,
        recipient_name: consentPublicName ? recipientName.trim() : undefined,
        consent_acknowledged: true,
        consent_public_display: consentPublicName,
        language: certLang,
      });
      setIssued({
        certificate_id: res.certificate.certificate_id,
        issued_date_ist: res.certificate.issued_date_ist,
        score: res.certificate.score,
        total_questions: res.certificate.total_questions,
        percentage: res.certificate.percentage,
        recipient_name: res.certificate.recipient_name,
        consent_public_display: res.certificate.consent_public_display,
        verification_url: res.verification_url,
        is_local_verification: res.is_local_verification,
        qr_data_url: res.qr_data_url,
      });
      setLastDiagEvent(`issued ${res.certificate.certificate_id}`);
      notify(t('cert.issuedOk'), 'success');
    } catch (err) {
      const msg = extractErrorMessage(err, t('cert.issueErr'));
      setError(msg);
      setLastDiagEvent(`issue-error: ${msg}`);
    } finally {
      setIssuing(false);
    }
  };

  const handleWithdrawConsent = async () => {
    if (!issued || !hasServerEligibility) return;
    setWithdrawing(true);
    setError(null);
    setStatusMsg(null);
    try {
      const res = await api.updateCertificateConsent(issued.certificate_id, {
        attempt_token: attemptToken || undefined,
        consent_public_display: false,
      });
      setIssued((prev) =>
        prev
          ? {
              ...prev,
              recipient_name: res.certificate.recipient_name,
              consent_public_display: false,
            }
          : null,
      );
      setConsentPublicName(false);
      notify(t('cert.consentWithdrawnOk'), 'info');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setWithdrawing(false);
    }
  };

  // Synchronous native share trigger (must run immediately inside the tap gesture!)
  const handleShare = async () => {
    if (certTab === 'verifiable' && !issued) {
      setError(t('cert.issueFirstErr'));
      return;
    }
    setError(null);
    setStatusMsg(null);

    if (!isSecure) {
      setShowFallbackBar(true);
      setStatusMsg(t('cert.httpShareNotice'));
      setLastDiagEvent('share-blocked: insecure HTTP context');
      return;
    }

    const file = cachedPdfFile || cachedPngFile;
    if (!file || !canShareFiles(file)) {
      setShowFallbackBar(true);
      setStatusMsg(t('cert.noShareFallback'));
      setLastDiagEvent(`share-unsupported: hasShare=${hasShareApi}, ready=${Boolean(file)}`);
      return;
    }

    setSharing(true);
    const outcome = await shareCertificateFile(file, 'CyberShield Certificate');
    setSharing(false);
    if (outcome.status === 'shared') {
      setStatusMsg(t('cert.sharedOk'));
      setShowFallbackBar(false);
      setLastDiagEvent(`shared ${file.type} (${formatBytes(file.size)})`);
    } else if (outcome.status === 'cancelled') {
      setStatusMsg(t('cert.shareCancelled'));
      setLastDiagEvent('share-cancelled (AbortError)');
    } else {
      setShowFallbackBar(true);
      setStatusMsg(t('cert.noShareFallback'));
      setLastDiagEvent('share-fallback-required');
    }
  };

  const copyVerifyUrl = async () => {
    if (!issued) return;
    try {
      await navigator.clipboard.writeText(issued.verification_url);
      setCopiedUrl(true);
      notify(t('cert.linkCopied'), 'success');
      window.setTimeout(() => setCopiedUrl(false), 1800);
    } catch {
      notify(issued.verification_url, 'info');
    }
  };

  const canUseActions = !(certTab === 'verifiable' && !issued);
  // Verifiable PDF prefers REAL server Content-Disposition: attachment endpoint (reliable on iOS Chrome HTTP!)
  // Private PDF ALWAYS stays 100% client-side (never uploaded to any server!)
  const pdfHref =
    certTab === 'verifiable' && serverPdfUrl
      ? serverPdfUrl
      : pdfUrl;
  const pdfReady = certTab === 'verifiable' ? Boolean(serverPdfUrl) : Boolean(pdfUrl);
  const pngReady = Boolean(pngUrl);

  return (
    <div className="mx-auto max-w-4xl space-y-5 rounded-2xl border border-cs-border bg-cs-bg-secondary p-5 text-left sm:p-6">
      {/* Header + Independent Language Selector */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-500/15 text-amber-700 dark:text-amber-400">
            <Award className="h-5 w-5" />
          </div>
          <div>
            <h3 className="font-heading text-base font-bold text-cs-text">{t('cert.sectionTitle')}</h3>
            <p className="text-xs text-cs-muted">{t('cert.sectionSubtitle')}</p>
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs font-semibold text-cs-muted">
          <span>{t('cert.langLabel')}</span>
          <select
            aria-label={t('cert.langLabel')}
            value={certLang}
            onChange={(e) => setCertLang(e.target.value as CertLanguage)}
            className="rounded-lg border border-cs-border bg-cs-card px-2.5 py-1.5 text-xs font-semibold text-cs-text focus:border-cs-accent focus:outline-none"
          >
            <option value="en">English</option>
            <option value="kn">ಕನ್ನಡ</option>
            <option value="hi">हिंदी</option>
          </select>
        </label>
      </div>

      {/* Private vs Verifiable Mode Toggle */}
      <div className="grid gap-2.5 sm:grid-cols-2" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={certTab === 'private'}
          onClick={() => {
            setCertTab('private');
            setError(null);
            setStatusMsg(null);
            setShowFallbackBar(false);
          }}
          className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-left transition ${
            certTab === 'private'
              ? 'border-cs-cyan bg-cs-card ring-1 ring-cs-cyan/40'
              : 'border-cs-border bg-cs-card/50 hover:border-cs-accent/40'
          }`}
        >
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-cs-cyan" />
          <div>
            <span className="block text-sm font-bold text-cs-text">{t('cert.tabPrivate')}</span>
            <span className="text-xs text-cs-muted">{t('cert.tabPrivateDesc')}</span>
          </div>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={certTab === 'verifiable'}
          onClick={() => {
            setCertTab('verifiable');
            setError(null);
            setStatusMsg(null);
            setShowFallbackBar(false);
          }}
          className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-left transition ${
            certTab === 'verifiable'
              ? 'border-emerald-500/60 bg-cs-card ring-1 ring-emerald-500/40'
              : 'border-cs-border bg-cs-card/50 hover:border-cs-accent/40'
          }`}
        >
          <QrCode className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
          <div>
            <span className="block text-sm font-bold text-cs-text">{t('cert.tabVerifiable')}</span>
            <span className="text-xs text-cs-muted">{t('cert.tabVerifiableDesc')}</span>
          </div>
        </button>
      </div>

      {/* Recipient Name Input */}
      <div className="space-y-1.5">
        <label className="text-xs font-semibold text-cs-text">{t('cert.fullNameLabel')}</label>
        <input
          type="text"
          maxLength={120}
          value={recipientName}
          disabled={certTab === 'verifiable' && Boolean(issued)}
          onChange={(e) => {
            setRecipientName(e.target.value);
            if (error) setError(null);
          }}
          placeholder={t('cert.fullNamePlaceholder')}
          className="cs-input py-2.5 text-sm disabled:opacity-60"
        />
        <p className="text-[11px] text-cs-muted">
          {certTab === 'private' ? t('cert.privateNote') : t('cert.selfDeclaredNote')}
        </p>
      </div>

      {/* Verifiable Mode Consent Controls (NEVER preselected!) */}
      {certTab === 'verifiable' && !issued && (
        <div className="space-y-3 rounded-xl border border-cs-border bg-cs-card p-4 text-xs">
          {checkingEligibility && (
            <div className="flex items-center gap-2 text-cs-muted">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>{t('cert.checkingSession')}</span>
            </div>
          )}

          {!checkingEligibility && !hasServerEligibility && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-amber-700 dark:text-amber-400">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>
                {verifiedAttempt ? t('cert.eligibilityLostMsg') : t('cert.unverifiedAttemptErr')}
              </span>
            </div>
          )}

          <p className="font-semibold text-cs-text">{t('cert.publicInfoDisclosure')}</p>

          <label className="flex cursor-pointer items-start gap-2.5 text-cs-muted">
            <input
              type="checkbox"
              checked={consentAck}
              onChange={(e) => {
                setConsentAck(e.target.checked);
                if (error) setError(null);
              }}
              className="mt-0.5 h-4 w-4 shrink-0 rounded accent-emerald-600"
            />
            <span>{t('cert.consentAckLabel')}</span>
          </label>

          <label className="flex cursor-pointer items-start gap-2.5 text-cs-muted">
            <input
              type="checkbox"
              checked={consentPublicName}
              onChange={(e) => {
                setConsentPublicName(e.target.checked);
                if (error) setError(null);
              }}
              className="mt-0.5 h-4 w-4 shrink-0 rounded accent-emerald-600"
            />
            <span>{t('cert.consentNameLabel')}</span>
          </label>

          <div className="space-y-1.5 pt-1">
            <button
              type="button"
              disabled={issuing || checkingEligibility || !canIssueNow}
              onClick={handleIssueVerifiable}
              className="cs-btn-primary text-xs"
            >
              {issuing ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <ShieldCheck className="h-4 w-4" />
              )}
              {issuing ? t('cert.issuingBtn') : t('cert.issueBtn')}
            </button>
            {disabledReason && !issuing && hasServerEligibility && (
              <p className="text-[11px] text-cs-muted">{disabledReason}</p>
            )}
          </div>
        </div>
      )}

      {/* Issued Certificate Verification Box */}
      {certTab === 'verifiable' && issued && (
        <div className="space-y-3 rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-bold text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" /> {t('cert.issuedBadge')}
            </span>
            <span className="font-mono text-[11px] font-semibold text-cs-text">
              {issued.certificate_id}
            </span>
          </div>

          {issued.is_local_verification && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/15 p-2.5 text-[11px] text-cs-text">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" />
              <span>{t('cert.localOnlyWarn')}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={copyVerifyUrl} className="cs-btn-secondary py-1.5 text-xs">
              {copiedUrl ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <ClipboardCopy className="h-3.5 w-3.5" />}
              {copiedUrl ? t('cert.linkCopied') : t('cert.copyLink')}
            </button>
            <a
              href={`/verify/${issued.certificate_id}`}
              target="_blank"
              rel="noopener noreferrer"
              className="cs-btn-secondary py-1.5 text-xs"
            >
              {t('cert.openVerifyPage')} <ExternalLink className="h-3.5 w-3.5" />
            </a>
            {issued.consent_public_display && hasServerEligibility && (
              <button
                type="button"
                disabled={withdrawing}
                onClick={handleWithdrawConsent}
                className="inline-flex items-center gap-1.5 rounded-xl border border-cs-border bg-cs-card px-3 py-1.5 text-xs font-semibold text-cs-muted transition hover:border-red-500/40 hover:text-red-600 dark:hover:text-red-400"
              >
                {t('cert.withdrawConsent')}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Single Live A4 Landscape Preview (never duplicated below!) */}
      <div className="overflow-hidden rounded-xl border border-cs-border bg-[#FCFBF7] shadow-lg">
        <canvas
          ref={previewRef}
          aria-label={t('cert.previewAlt')}
          className="block h-auto w-full"
        />
      </div>

      {/* Compact Non-Duplicate Fallback Action Bar (shown only when native sharing is unavailable) */}
      {showFallbackBar && canUseActions && (
        <div className="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-cs-cyan/35 bg-cs-card p-3.5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            {pdfHref && (
              <a
                href={pdfHref}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => setLastDiagEvent('open-pdf-new-tab')}
                className="cs-btn-secondary py-1.5 text-xs"
              >
                <ExternalLink className="h-3.5 w-3.5" /> {t('cert.openInNewTab')}
              </a>
            )}
            {pngUrl && (
              <a
                href={pngUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => setLastDiagEvent('open-png-new-tab')}
                className="cs-btn-secondary py-1.5 text-xs"
              >
                <ImageIcon className="h-3.5 w-3.5" /> {t('cert.openPngNewTab')}
              </a>
            )}
          </div>
          <button
            type="button"
            onClick={() => setShowFallbackBar(false)}
            aria-label={t('cert.dismiss')}
            className="rounded-lg p-1 text-cs-muted hover:bg-cs-bg-secondary hover:text-cs-text"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {error && (
        <p
          role="alert"
          className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-xs font-medium text-red-600 dark:text-red-400"
        >
          {error}
        </p>
      )}

      {statusMsg && !error && (
        <p
          role="status"
          aria-live="polite"
          className="rounded-xl border border-cs-cyan/35 bg-cs-cyan/10 px-4 py-2.5 text-xs font-medium text-cs-text"
        >
          {statusMsg}
        </p>
      )}

      {/* Real Download Anchor Links + Synchronous Native Share Button */}
      <div className="flex flex-wrap items-center gap-2.5">
        {canUseActions && pdfReady && pdfHref ? (
          <a
            href={pdfHref}
            download={`${activeBaseName}.pdf`}
            rel="noopener"
            onClick={() => {
              setStatusMsg(t('cert.downloadStarted'));
              setLastDiagEvent(
                certTab === 'verifiable' && serverPdfUrl
                  ? 'anchor-click: server-pdf attachment'
                  : `anchor-click: client-pdf (${formatBytes(cachedPdfFile?.size || 0)})`,
              );
            }}
            className="cs-btn-primary flex-1 text-xs sm:flex-none"
          >
            <Download className="h-4 w-4" />
            {t('cert.downloadPdf')}
          </a>
        ) : (
          <button type="button" disabled className="cs-btn-primary flex-1 text-xs sm:flex-none">
            {canUseActions ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            {canUseActions ? t('cert.preparing') : t('cert.downloadPdf')}
          </button>
        )}

        {canUseActions && pngReady && pngUrl ? (
          <a
            href={pngUrl}
            download={`${activeBaseName}.png`}
            rel="noopener"
            onClick={() => {
              setStatusMsg(t('cert.downloadStarted'));
              setLastDiagEvent(`anchor-click: client-png (${formatBytes(cachedPngFile?.size || 0)})`);
            }}
            className="cs-btn-secondary flex-1 text-xs sm:flex-none"
          >
            <ImageIcon className="h-4 w-4" />
            {t('cert.downloadPng')}
          </a>
        ) : (
          <button type="button" disabled className="cs-btn-secondary flex-1 text-xs sm:flex-none">
            {canUseActions ? <Loader2 className="h-4 w-4 animate-spin" /> : <ImageIcon className="h-4 w-4" />}
            {canUseActions ? t('cert.preparing') : t('cert.downloadPng')}
          </button>
        )}

        <button
          type="button"
          onClick={handleShare}
          disabled={!canUseActions || sharing || (!filesReady && !serverPdfUrl)}
          className="cs-btn-secondary flex-1 text-xs sm:flex-none"
        >
          {sharing ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Share2 className="h-4 w-4" />
          )}
          {sharing ? t('cert.preparing') : t('cert.shareBtn')}
        </button>
      </div>

      {/* Clear reason when Download/Share wait for issuance */}
      {certTab === 'verifiable' && !issued && (
        <p className="text-[11px] text-cs-muted">{t('cert.issueFirstErr')}</p>
      )}

      {/* TEMPORARY DEVELOPMENT-ONLY DIAGNOSTICS (stripped completely from production builds!) */}
      {import.meta.env.DEV && (
        <details className="rounded-lg border border-dashed border-cs-border bg-cs-card/70 px-3 py-2 text-[10px] font-mono text-cs-muted">
          <summary className="cursor-pointer font-semibold">Dev Download Diagnostics</summary>
          <div className="mt-1.5 space-y-0.5 break-all">
            <div>browser: {browserLabel} | isIos: {String(isIos)}</div>
            <div>isSecureContext: {String(isSecure)} | navigator.share: {String(hasShareApi)} | canShareFiles: {String(shareSupported)}</div>
            <div>mode: {certTab} | pdfSource: {certTab === 'verifiable' && serverPdfUrl ? 'backend-attachment' : 'client-blob'}</div>
            <div>pdfFile: {cachedPdfFile ? `${cachedPdfFile.type} / ${formatBytes(cachedPdfFile.size)}` : 'pending'}</div>
            <div>pngFile: {cachedPngFile ? `${cachedPngFile.type} / ${formatBytes(cachedPngFile.size)}` : 'pending'}</div>
            <div>lastEvent: {lastDiagEvent}</div>
          </div>
        </details>
      )}
    </div>
  );
};
