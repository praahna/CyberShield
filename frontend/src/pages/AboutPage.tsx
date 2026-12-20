import React, { useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion, useScroll, useSpring, useTransform } from 'framer-motion';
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
import {
  AlternatingParallaxItem,
  EditorialMaskedReveal,
  EditorialParallaxSection,
  EditorialRule,
  EditorialStorySpine,
  SpineChapterNode,
} from '../components/about/AboutScrollStory';
import '../components/about/about-motion.css';

export const AboutPage: React.FC = () => {
  const { t } = useTranslation();
  const { health } = useApp();
  const prefersReduced = Boolean(useReducedMotion());
  const [techOpen, setTechOpen] = useState(false);

  const storyRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress: storyRaw } = useScroll({
    target: storyRef,
    offset: ['start 72%', 'end 88%'],
  });
  const storyProgress = useSpring(storyRaw, { stiffness: 130, damping: 28, mass: 0.3 });

  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress: heroRaw } = useScroll({
    target: heroRef,
    offset: ['start start', 'end start'],
  });
  const heroHeadingY = useTransform(heroRaw, [0, 1], prefersReduced ? [0, 0] : [0, -18]);
  const heroIntroOpacity = useTransform(heroRaw, [0, 0.9], prefersReduced ? [1, 1] : [1, 0.45]);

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
    <div className="cs-about-editorial-bg overflow-x-clip">
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-12">
        {/* Flowing editorial container with scroll-driven spine */}
        <div ref={storyRef} className="relative pl-6 sm:pl-7 md:pl-8">
          <EditorialStorySpine progress={storyProgress} />

          <div className="space-y-10 sm:space-y-12">
            {/* A. Editorial Opening — About CyberShield */}
            <motion.header
              ref={heroRef}
              style={{ y: heroHeadingY, opacity: heroIntroOpacity }}
              className="relative space-y-4 pb-2 will-change-transform"
            >
              <SpineChapterNode label="intro" />
              <EditorialMaskedReveal immediate>
                <h1 className="flex items-center gap-3 font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl lg:text-5xl">
                  <Shield className="h-8 w-8 shrink-0 text-cs-cyan sm:h-9 sm:w-9" />
                  <span>{t('about.title')}</span>
                </h1>
              </EditorialMaskedReveal>

              <EditorialMaskedReveal immediate delay={0.12}>
                <p className="max-w-3xl text-sm leading-relaxed text-cs-muted sm:text-base lg:text-lg">
                  {t('about.introBody')}
                </p>
              </EditorialMaskedReveal>

              <div className="pt-2">
                <EditorialRule />
              </div>
            </motion.header>

            {/* B. Our Mission — Layered Parallax Editorial Quote Block */}
            <EditorialParallaxSection
              chapterIndex="01"
              accentBar
              direction="left"
              className="cs-card overflow-hidden space-y-2.5 p-6 pl-7 sm:p-7 sm:pl-8"
            >
              <EditorialMaskedReveal>
                <h2 className="font-heading text-lg font-bold tracking-tight text-cs-text sm:text-xl">
                  {t('about.missionTitle')}
                </h2>
              </EditorialMaskedReveal>
              <p className="relative z-10 max-w-3xl text-sm leading-relaxed text-cs-text/90 sm:text-base">
                {t('about.missionBody')}
              </p>
            </EditorialParallaxSection>

            {/* C. Key Features — Alternating Parallax Grid */}
            <section className="relative space-y-5">
              <SpineChapterNode label="02" />
              <div className="flex items-baseline justify-between gap-4">
                <EditorialMaskedReveal>
                  <h2 className="font-heading text-xl font-bold tracking-tight text-cs-text sm:text-2xl">
                    {t('about.featuresTitle')}
                  </h2>
                </EditorialMaskedReveal>
                <span
                  aria-hidden="true"
                  className="cs-about-chapter-num hidden select-none font-heading text-4xl font-extrabold leading-none sm:inline"
                >
                  02
                </span>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {keyFeatures.map((feat, idx) => {
                  const Icon = feat.icon;
                  return (
                    <AlternatingParallaxItem key={feat.label} index={idx}>
                      <div className="cs-card cs-about-feature-card flex h-full items-center gap-3 p-4 hover:-translate-y-0.5 hover:border-cs-cyan/40">
                        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${feat.color}`}>
                          <Icon className="h-4 w-4" />
                        </div>
                        <span className="text-xs font-semibold leading-snug text-cs-text sm:text-sm">
                          {feat.label}
                        </span>
                      </div>
                    </AlternatingParallaxItem>
                  );
                })}
              </div>
            </section>

            <EditorialRule />

            {/* D. Developed By — Interactive Team Showcase (preserves TEAM & PERSONAL variants) */}
            <div className="relative">
              <SpineChapterNode label="team" />
              <TeamShowcase />
            </div>

            <EditorialRule />

            {/* F. Privacy and Data Protection — Opposing Layered Reveal */}
            <EditorialParallaxSection
              id="privacy"
              chapterIndex="03"
              direction="right"
              className="cs-card scroll-mt-24 space-y-4 overflow-hidden p-6 sm:p-7"
            >
              <EditorialMaskedReveal>
                <h2 className="flex items-center gap-2 font-heading text-lg font-bold text-cs-text sm:text-xl">
                  <Lock className="h-5 w-5 shrink-0 text-cs-success" /> {t('about.privacyTitle')}
                </h2>
              </EditorialMaskedReveal>
              <p className="relative z-10 max-w-3xl text-sm leading-relaxed text-cs-muted">
                {t('about.privacyBody')}
              </p>
              {privacyPoints.length > 0 && (
                <ul className="relative z-10 grid gap-2.5 text-sm leading-relaxed text-cs-muted sm:grid-cols-2">
                  {privacyPoints.map((pt, i) => (
                    <motion.li
                      key={i}
                      initial={prefersReduced ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
                      whileInView={{ opacity: 1, y: 0 }}
                      viewport={{ once: false, amount: 0.25 }}
                      transition={{
                        duration: prefersReduced ? 0 : 0.42,
                        delay: prefersReduced ? 0 : (i % 4) * 0.05,
                        ease: [0.16, 1, 0.3, 1],
                      }}
                      className="flex items-start gap-2 rounded-xl border border-cs-border bg-cs-bg-secondary p-3 text-xs transition-colors hover:border-cs-success/40"
                    >
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-cs-success" />
                      <span>{pt}</span>
                    </motion.li>
                  ))}
                </ul>
              )}
            </EditorialParallaxSection>

            {/* E. Technical Details (Collapsible, closed by default) */}
            <EditorialParallaxSection
              chapterIndex="04"
              direction="up"
              className="cs-card overflow-hidden"
            >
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
                  className={`h-4 w-4 shrink-0 text-cs-muted transition-transform duration-200 ${
                    techOpen ? 'rotate-180' : ''
                  }`}
                />
              </button>

              <AnimatePresence initial={false}>
                {techOpen && (
                  <motion.div
                    initial={prefersReduced ? { opacity: 1 } : { height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={prefersReduced ? { opacity: 0 } : { height: 0, opacity: 0 }}
                    transition={{ duration: prefersReduced ? 0 : 0.3, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden"
                  >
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
                  </motion.div>
                )}
              </AnimatePresence>
            </EditorialParallaxSection>

            {/* G. Cinematic Closing Transition & Disclaimer */}
            <motion.section
              initial={prefersReduced ? { opacity: 1, y: 0 } : { opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: false, amount: 0.25 }}
              transition={{ duration: prefersReduced ? 0 : 0.65, ease: [0.16, 1, 0.3, 1] }}
              className="cs-about-closing-veil relative rounded-2xl border border-cs-border/80 p-5 text-xs leading-relaxed text-cs-muted backdrop-blur-sm sm:p-6"
            >
              <SpineChapterNode label="disclaimer" />
              <div className="flex items-start gap-3">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-cs-cyan" />
                <p>
                  <strong className="text-cs-text">{t('about.disclaimerTitle')}</strong>{' '}
                  {t('about.disclaimerBody')}
                </p>
              </div>
            </motion.section>
          </div>
        </div>
      </div>
    </div>
  );
};
