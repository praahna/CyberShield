import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Award,
  CheckCircle2,
  Loader2,
  Search,
  ServerOff,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { CyberShieldLogo } from '../components/CyberShieldLogo';

type VerifyState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | {
      kind: 'valid';
      cert: {
        certificate_id: string;
        assessment_name: string;
        score?: number;
        total_questions?: number;
        percentage?: number;
        issued_date_ist: string;
        recipient_name?: string | null;
        identity_note?: string;
      };
    }
  | {
      kind: 'revoked';
      certId: string;
      issuedDate?: string;
      assessmentName?: string;
    }
  | { kind: 'not_found'; certId: string }
  | { kind: 'unavailable' };

export const VerifyCertificatePage: React.FC = () => {
  const { certificateId: routeCertId } = useParams<{ certificateId?: string }>();
  const navigate = useNavigate();
  const { t } = useTranslation();
  const { language } = useApp();

  const [inputId, setInputId] = useState(routeCertId || '');
  const [validationErr, setValidationErr] = useState<string | null>(null);
  const [state, setState] = useState<VerifyState>({ kind: 'idle' });

  // Prevent search engine indexing on certificate verification pages
  useEffect(() => {
    const meta = document.createElement('meta');
    meta.name = 'robots';
    meta.content = 'noindex, nofollow';
    document.head.appendChild(meta);
    return () => {
      document.head.removeChild(meta);
    };
  }, []);

  const runVerify = async (rawId: string) => {
    const clean = rawId.trim().toUpperCase();
    if (!clean) {
      setValidationErr(t('verify.emptyErr'));
      return;
    }
    setValidationErr(null);
    setState({ kind: 'loading' });

    try {
      const res = await api.verifyCertificate(clean, language);
      if (res.status === 'valid' && res.certificate) {
        setState({ kind: 'valid', cert: res.certificate });
      } else if (res.status === 'revoked') {
        setState({
          kind: 'revoked',
          certId: res.certificate?.certificate_id || clean,
          issuedDate: res.certificate?.issued_date_ist,
          assessmentName: res.certificate?.assessment_name,
        });
      } else {
        setState({ kind: 'not_found', certId: clean });
      }
    } catch (err: any) {
      const status = err?.response?.status;
      if (status === 404) {
        setState({ kind: 'not_found', certId: clean });
      } else {
        // NEVER present server/network errors as invalid certificates!
        setState({ kind: 'unavailable' });
      }
    }
  };

  useEffect(() => {
    if (routeCertId) {
      setInputId(routeCertId);
      runVerify(routeCertId);
    } else {
      setState({ kind: 'idle' });
    }
  }, [routeCertId, language]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const clean = inputId.trim().toUpperCase();
    if (!clean) {
      setValidationErr(t('verify.emptyErr'));
      return;
    }
    navigate(`/verify/${encodeURIComponent(clean)}`);
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-10 sm:px-6 sm:py-14">
      <div className="space-y-2 text-center">
        <div className="mx-auto flex w-fit items-center gap-2.5">
          <CyberShieldLogo size={38} />
          <span className="font-heading text-2xl font-extrabold text-cs-text">
            Cyber<span className="text-cs-cyan">Shield</span>
          </span>
        </div>
        <h1 className="font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
          {t('verify.title')}
        </h1>
        <p className="mx-auto max-w-xl text-sm leading-relaxed text-cs-muted">
          {t('verify.subtitle')}
        </p>
      </div>

      {/* Manual Verification Tool */}
      <form onSubmit={handleSubmit} className="cs-card space-y-3 p-5 sm:p-6">
        <label className="text-xs font-semibold text-cs-text">{t('verify.inputLabel')}</label>
        <div className="flex flex-col gap-2.5 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-cs-muted" />
            <input
              type="text"
              value={inputId}
              onChange={(e) => {
                setInputId(e.target.value.toUpperCase());
                if (validationErr) setValidationErr(null);
              }}
              placeholder="CS-2026-XXXXXXXXXXXXXXXXXXXXXXXXXX"
              aria-label={t('verify.inputLabel')}
              className="cs-input pl-10 font-mono text-sm uppercase"
              autoComplete="off"
              spellCheck={false}
            />
          </div>
          <button type="submit" disabled={state.kind === 'loading'} className="cs-btn-primary sm:shrink-0">
            {state.kind === 'loading' ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <ShieldCheck className="h-4 w-4" />
            )}
            {t('verify.verifyBtn')}
          </button>
        </div>
        {validationErr && (
          <p role="alert" className="text-xs font-medium text-red-600 dark:text-red-400">
            {validationErr}
          </p>
        )}
      </form>

      {/* Verification States */}
      {state.kind === 'loading' && (
        <div className="cs-card flex flex-col items-center gap-3 p-10 text-center text-sm text-cs-muted">
          <Loader2 className="h-8 w-8 animate-spin text-cs-cyan" />
          <span>{t('verify.checking')}</span>
        </div>
      )}

      {state.kind === 'valid' && (
        <div className="cs-card space-y-5 border-t-4 border-t-emerald-500 p-6 sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-4 py-1.5 text-sm font-bold text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" /> {t('verify.statusValid')}
            </span>
            <Award className="h-7 w-7 text-amber-600 dark:text-amber-400" />
          </div>

          <div className="grid gap-4 rounded-xl border border-cs-border bg-cs-bg-secondary p-5 text-sm sm:grid-cols-2">
            {state.cert.recipient_name && (
              <div className="sm:col-span-2">
                <p className="text-xs text-cs-muted">{t('verify.recipient')}</p>
                <p className="mt-0.5 font-heading text-2xl font-extrabold text-cs-text">
                  {state.cert.recipient_name}
                </p>
              </div>
            )}

            <div className="sm:col-span-2">
              <p className="text-xs text-cs-muted">{t('verify.certIdLabel')}</p>
              <p className="mt-0.5 break-all font-mono text-sm font-semibold text-cs-cyan">
                {state.cert.certificate_id}
              </p>
            </div>

            <div className="sm:col-span-2">
              <p className="text-xs text-cs-muted">{t('verify.assessmentLabel')}</p>
              <p className="mt-0.5 font-semibold text-cs-text">{state.cert.assessment_name}</p>
            </div>

            <div>
              <p className="text-xs text-cs-muted">{t('verify.scoreLabel')}</p>
              <p className="mt-0.5 font-heading text-lg font-extrabold tabular-nums text-cs-text">
                {state.cert.score} / {state.cert.total_questions} ({state.cert.percentage}%)
              </p>
            </div>

            <div>
              <p className="text-xs text-cs-muted">{t('verify.issuedLabel')}</p>
              <p className="mt-0.5 font-semibold tabular-nums text-cs-text">
                {state.cert.issued_date_ist}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-cs-border bg-cs-bg-secondary/60 p-3.5 text-xs leading-relaxed text-cs-muted">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
            <span>{t('verify.identityDisclaimer')}</span>
          </div>
        </div>
      )}

      {state.kind === 'revoked' && (
        <div className="cs-card space-y-3 border-t-4 border-t-red-500 p-6 text-center sm:p-8">
          <ShieldAlert className="mx-auto h-12 w-12 text-red-600 dark:text-red-400" />
          <h2 className="font-heading text-2xl font-extrabold text-red-600 dark:text-red-400">
            {t('verify.statusRevoked')}
          </h2>
          <p className="font-mono text-xs text-cs-muted">{state.certId}</p>
          <p className="mx-auto max-w-md text-sm text-cs-muted">{t('verify.revokedDesc')}</p>
        </div>
      )}

      {state.kind === 'not_found' && (
        <div className="cs-card space-y-3 border-t-4 border-t-amber-500 p-6 text-center sm:p-8">
          <XCircle className="mx-auto h-12 w-12 text-amber-600 dark:text-amber-400" />
          <h2 className="font-heading text-2xl font-extrabold text-cs-text">
            {t('verify.statusNotFound')}
          </h2>
          <p className="font-mono text-xs text-cs-muted">{state.certId}</p>
          <p className="mx-auto max-w-md text-sm text-cs-muted">{t('verify.notFoundDesc')}</p>
        </div>
      )}

      {state.kind === 'unavailable' && (
        <div className="cs-card space-y-3 border-t-4 border-t-slate-400 p-6 text-center sm:p-8">
          <ServerOff className="mx-auto h-12 w-12 text-cs-muted" />
          <h2 className="font-heading text-2xl font-extrabold text-cs-text">
            {t('verify.statusUnavailable')}
          </h2>
          <p className="mx-auto max-w-md text-sm text-cs-muted">{t('verify.unavailableDesc')}</p>
          <button
            type="button"
            onClick={() => runVerify(inputId)}
            className="cs-btn-secondary mx-auto text-xs"
          >
            {t('common.retry')}
          </button>
        </div>
      )}
    </div>
  );
};
