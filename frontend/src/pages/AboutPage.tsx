import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Award,
  BarChart3,
  Bot,
  CheckCircle2,
  ChevronDown,
  Gamepad2,
  Globe,
  HelpCircle,
  Info,
  Lock,
  PhoneCall,
  ScanSearch,
  Server,
  Shield,
  XCircle,
} from 'lucide-react';
import { useApp } from '../contexts/AppContext';
import { TeamShowcase } from '../components/TeamShowcase';

export const AboutPage: React.FC = () => {
  const { t } = useTranslation();
  const { health } = useApp();
  const [techOpen, setTechOpen] = useState(false);

  const geminiActive = Boolean(
    health?.capabilities.gemini_ai_chatbot.enabled &&
      health?.capabilities.gemini_ai_chatbot.connected,
  );

  // Safe, non-sensitive capability checks (no API keys, paths, or model versions exposed)
  const statusRows = [
    {
      label: t('about.status.db'),
      ok: Boolean(health?.database_connected),
      detail: health?.database_connected ? t('about.status.connected') : t('about.status.unreachable'),
    },
    {
      label: t('about.status.qr'),
      ok: Boolean(health?.capabilities.qr_opencv.available),
      detail: health?.capabilities.qr_opencv.available ? t('about.status.ready') : t('about.status.unavailable'),
    },
    {
      label: t('about.status.ocr'),
      ok: Boolean(health?.capabilities.ocr.available),
      detail: health?.capabilities.ocr.available
        ? `${t('about.status.ready')} (${(health.capabilities.ocr.installed_languages || []).join(', ')})`
        : t('about.status.unavailable'),
    },
    {
      label: t('about.status.audio'),
      ok: Boolean(health?.capabilities.audio_transcription.available),
      detail: health?.capabilities.audio_transcription.available
        ? t('about.status.ready')
        : t('about.status.unavailable'),
    },
    {
      label: t('about.status.gemini'),
      ok: geminiActive,
      detail: geminiActive ? t('about.status.geminiOn') : t('about.status.geminiOff'),
    },
  ];

  const keyFeatures = [
    { icon: ScanSearch, label: t('about.features.scanners'), color: 'text-cs-accent bg-blue-500/10' },
    { icon: Bot, label: t('about.features.chatbot'), color: 'text-cs-cyan bg-cyan-500/10' },
    { icon: Globe, label: t('about.features.multilingual'), color: 'text-cs-success bg-emerald-500/10' },
    { icon: Gamepad2, label: t('about.features.simulator'), color: 'text-cs-accent bg-blue-500/10' },
    { icon: HelpCircle, label: t('about.features.quiz'), color: 'text-cs-warning bg-amber-500/10' },
    { icon: Award, label: t('about.features.certificates'), color: 'text-cs-warning bg-amber-500/10' },
    { icon: BarChart3, label: t('about.features.statistics'), color: 'text-cs-cyan bg-cyan-500/10' },
    { icon: PhoneCall, label: t('about.features.emergency'), color: 'text-cs-danger bg-red-500/10' },
  ];

  const rawPrivacyPoints = t('about.privacyPoints', { returnObjects: true });
  const privacyPoints = Array.isArray(rawPrivacyPoints) ? (rawPrivacyPoints as string[]) : [];

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
      {/* A. About CyberShield */}
      <div className="space-y-2">
        <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
          <Shield className="h-8 w-8 shrink-0 text-cs-cyan" /> {t('about.title')}
        </h1>
        <p className="max-w-3xl text-sm leading-relaxed text-cs-muted sm:text-base">
          {t('about.introBody')}
        </p>
      </div>

      {/* B. Our Mission */}
      <section className="cs-card space-y-2.5 border-l-4 border-l-cyan-500 p-6">
        <h2 className="font-heading text-lg font-bold text-cs-text">{t('about.missionTitle')}</h2>
        <p className="text-sm leading-relaxed text-cs-text/90 sm:text-base">
          {t('about.missionBody')}
        </p>
      </section>

      {/* C. Key Features */}
      <section className="space-y-3">
        <h2 className="font-heading text-xl font-bold text-cs-text">{t('about.featuresTitle')}</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {keyFeatures.map((feat) => {
            const Icon = feat.icon;
            return (
              <div key={feat.label} className="cs-card flex items-center gap-3 p-4">
                <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${feat.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
                <span className="text-xs font-semibold leading-snug text-cs-text sm:text-sm">
                  {feat.label}
                </span>
              </div>
            );
          })}
        </div>
      </section>

      {/* D. Developed By — Interactive Team Showcase */}
      <TeamShowcase />

      {/* F. Privacy and Data Protection */}
      <section id="privacy" className="cs-card scroll-mt-24 space-y-4 p-6">
        <h2 className="flex items-center gap-2 font-heading text-lg font-bold text-cs-text">
          <Lock className="h-5 w-5 shrink-0 text-cs-success" /> {t('about.privacyTitle')}
        </h2>
        <p className="text-sm leading-relaxed text-cs-muted">{t('about.privacyBody')}</p>
        {privacyPoints.length > 0 && (
          <ul className="grid gap-2.5 text-sm leading-relaxed text-cs-muted sm:grid-cols-2">
            {privacyPoints.map((pt, i) => (
              <li
                key={i}
                className="flex items-start gap-2 rounded-xl border border-cs-border bg-cs-bg-secondary p-3 text-xs"
              >
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cs-success" />
                <span>{pt}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* E. Technical Details (Collapsible, closed by default) */}
      <section className="cs-card overflow-hidden">
        <button
          type="button"
          onClick={() => setTechOpen((v) => !v)}
          aria-expanded={techOpen}
          className="flex w-full items-center justify-between gap-2 px-6 py-4 text-left transition hover:bg-cs-card-hover"
        >
          <span className="flex items-center gap-2 font-heading text-base font-bold text-cs-text">
            <Server className="h-4 w-4 shrink-0 text-cs-accent" />
            {t('about.statusTitle')}
          </span>
          <ChevronDown
            className={`h-4 w-4 shrink-0 text-cs-muted transition-transform duration-150 ${
              techOpen ? 'rotate-180' : ''
            }`}
          />
        </button>

        {techOpen && (
          <div className="divide-y divide-cs-border border-t border-cs-border px-6 pb-4">
            {statusRows.map((row) => (
              <div key={row.label} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
                <span className="font-semibold text-cs-text">{row.label}</span>
                <span
                  className={`inline-flex items-center gap-1.5 text-xs font-medium ${
                    row.ok ? 'text-cs-success' : 'text-cs-warning'
                  }`}
                >
                  {row.ok ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                  ) : (
                    <XCircle className="h-4 w-4 shrink-0" />
                  )}
                  {row.detail}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* G. Disclaimer */}
      <section className="cs-card flex items-start gap-3 p-5 text-xs leading-relaxed text-cs-muted">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cs-cyan" />
        <p>
          <strong className="text-cs-text">{t('about.disclaimerTitle')}</strong>{' '}
          {t('about.disclaimerBody')}
        </p>
      </section>
    </div>
  );
};
