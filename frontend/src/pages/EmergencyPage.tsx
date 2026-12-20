import React from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  Lock,
  PhoneCall,
  ShieldAlert,
} from 'lucide-react';
import { SpeakButton } from '../components/SpeakButton';

export const EmergencyPage: React.FC = () => {
  const { t } = useTranslation();

  const sec1 = (t('emergency.sec1Items', { returnObjects: true }) as string[]) || [];
  const sec2 = (t('emergency.sec2Items', { returnObjects: true }) as string[]) || [];
  const sec3 = (t('emergency.sec3Items', { returnObjects: true }) as string[]) || [];
  const sec4 = (t('emergency.sec4Items', { returnObjects: true }) as string[]) || [];

  const summarySpeech = [
    t('emergency.title') + '.',
    `${t('emergency.helplineLabel')}. ${t('emergency.helplineDesc')}`,
    `${t('emergency.emergency112Label')}. ${t('emergency.emergency112Desc')}`,
    t('emergency.spokenActionsIntro'),
    ...sec1.slice(0, 3),
    ...sec3.slice(0, 2),
    ...sec4.slice(0, 2),
  ].join(' ');

  const actionSections = [
    { title: t('emergency.sec1Title'), items: sec1, icon: Building2, iconBg: 'bg-blue-500/10 text-cs-accent', check: 'text-cs-success' },
    { title: t('emergency.sec2Title'), items: sec2, icon: FileCheck2, iconBg: 'bg-cyan-500/10 text-cs-cyan', check: 'text-cs-cyan' },
    { title: t('emergency.sec3Title'), items: sec3, icon: AlertTriangle, iconBg: 'bg-amber-500/10 text-cs-warning', check: 'text-cs-warning' },
    { title: t('emergency.sec4Title'), items: sec4, icon: Lock, iconBg: 'bg-emerald-500/10 text-cs-success', check: 'text-cs-success' },
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
            <ShieldAlert className="h-8 w-8 shrink-0 text-cs-danger" /> {t('emergency.title')}
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-cs-muted">{t('emergency.note')}</p>
        </div>
        <SpeakButton text={summarySpeech} label={t('emergency.listen')} />
      </div>

      {/* Prominent 1930 / 112 / Official Portal Cards */}
      <div className="grid gap-4 md:grid-cols-3 md:gap-5">
        <div className="cs-card flex flex-col justify-between space-y-5 border-t-4 border-t-red-500 bg-red-500/5 p-6">
          <div className="space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wider text-cs-danger">
              {t('emergency.helplineLabel')}
            </p>
            <p className="font-heading text-5xl font-extrabold tabular-nums text-cs-text">1930</p>
            <p className="text-sm leading-relaxed text-cs-muted">{t('emergency.helplineDesc')}</p>
          </div>
          <a href="tel:1930" className="cs-btn-danger w-full">
            <PhoneCall className="h-4 w-4 shrink-0" /> {t('emergency.callNow')}
          </a>
        </div>

        <div className="cs-card flex flex-col justify-between space-y-5 border-t-4 border-t-amber-500 bg-amber-500/5 p-6">
          <div className="space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wider text-cs-warning">
              {t('emergency.emergency112Label')}
            </p>
            <p className="font-heading text-5xl font-extrabold tabular-nums text-cs-text">112</p>
            <p className="text-sm leading-relaxed text-cs-muted">{t('emergency.emergency112Desc')}</p>
          </div>
          <a href="tel:112" className="cs-btn-warning w-full">
            <PhoneCall className="h-4 w-4 shrink-0" /> {t('emergency.call112Now')}
          </a>
        </div>

        <div className="cs-card flex flex-col justify-between space-y-5 border-t-4 border-t-cyan-500 bg-cyan-500/5 p-6">
          <div className="space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wider text-cs-cyan">
              {t('emergency.portalLabel')}
            </p>
            <p className="font-heading text-2xl font-extrabold text-cs-text">cybercrime.gov.in</p>
            <p className="text-sm leading-relaxed text-cs-muted">{t('emergency.portalDesc')}</p>
          </div>
          <a
            href="https://cybercrime.gov.in/"
            target="_blank"
            rel="noopener noreferrer"
            className="cs-btn-primary w-full"
          >
            {t('emergency.openPortal')} <ExternalLink className="h-4 w-4 shrink-0" />
          </a>
        </div>
      </div>

      {/* Step-by-Step Action Cards */}
      <div className="grid gap-5 md:grid-cols-2">
        {actionSections.map((sec) => {
          const Icon = sec.icon;
          return (
            <div key={sec.title} className="cs-card space-y-4 p-6">
              <div className="flex items-center gap-3">
                <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${sec.iconBg}`}>
                  <Icon className="h-5 w-5" />
                </div>
                <h2 className="font-heading text-lg font-bold text-cs-text">{sec.title}</h2>
              </div>
              <ul className="space-y-2.5 text-sm leading-relaxed text-cs-muted">
                {sec.items.map((item, i) => (
                  <li key={i} className="flex items-start gap-2.5">
                    <CheckCircle2 className={`mt-0.5 h-4 w-4 shrink-0 ${sec.check}`} />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </div>
  );
};
