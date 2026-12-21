import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { motion, useReducedMotion, useScroll, useSpring, useTransform } from 'framer-motion';
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  ExternalLink,
  Gamepad2,
  HelpCircle,
  Image as ImageIcon,
  Layers,
  Link2,
  MessageSquareWarning,
  Mic,
  PhoneCall,
  QrCode,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { SpeakButton } from '../components/SpeakButton';
import {
  HeroToScannersBridge,
  ScrollCardReveal,
  ScrollHeroShield,
  ScrollSectionHeading,
  ScrollTimelineSection,
} from '../components/home/HomeScrollExperience';
import '../components/home/home-motion.css';
import { useApp } from '../contexts/AppContext';
import { api } from '../services/api';
import type { StatisticsResponse } from '../types';

/** Lightweight count-up hook that instantly settles under prefers-reduced-motion. */
function useCountUp(target: number, durationMs = 700): number {
  const [value, setValue] = useState(0);

  useEffect(() => {
    if (target <= 0) {
      setValue(0);
      return;
    }
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      setValue(target);
      return;
    }
    let rafId = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / durationMs);
      const eased = 1 - Math.pow(1 - progress, 3);
      setValue(Math.round(target * eased));
      if (progress < 1) {
        rafId = requestAnimationFrame(tick);
      }
    };
    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [target, durationMs]);

  return value;
}

const StatMetricCard: React.FC<{
  icon: React.ComponentType<{ className?: string }>;
  iconBg: string;
  label: string;
  numericValue?: number | null;
  suffix?: string;
  decimals?: number;
  valueClass: string;
}> = ({ icon: Icon, iconBg, label, numericValue, suffix = '', decimals = 0, valueClass }) => {
  const scaledTarget =
    numericValue !== null && numericValue !== undefined
      ? Math.round(numericValue * Math.pow(10, decimals))
      : 0;
  const animated = useCountUp(scaledTarget);
  const display =
    numericValue === null || numericValue === undefined
      ? '—'
      : decimals > 0
        ? `${(animated / Math.pow(10, decimals)).toFixed(decimals)}${suffix}`
        : `${animated}${suffix}`;

  return (
    <div className="cs-card flex items-start gap-3.5 p-5">
      <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${iconBg}`}>
        <Icon className="h-5 w-5" />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-cs-muted">{label}</p>
        <p className={`mt-1 font-heading text-2xl font-extrabold tabular-nums sm:text-3xl ${valueClass}`}>
          {display}
        </p>
      </div>
    </div>
  );
};

export const HomePage: React.FC = () => {
  const { t } = useTranslation();
  const { familyMode } = useApp();
  const prefersReduced = useReducedMotion();

  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress: heroRawProgress } = useScroll({
    target: heroRef,
    offset: ['start start', 'end start'],
  });
  const heroProgress = useSpring(heroRawProgress, { stiffness: 170, damping: 28, mass: 0.3 });

  const heroGridY = useTransform(heroProgress, [0, 1], prefersReduced ? [0, 0] : [0, 48]);
  const heroCopyY = useTransform(heroProgress, [0, 1], prefersReduced ? [0, 0] : [0, -28]);
  const heroCopyOpacity = useTransform(heroProgress, [0, 0.72, 1], prefersReduced ? [1, 1, 1] : [1, 0.86, 0.22]);

  const learnRef = useRef<HTMLElement>(null);
  const { scrollYProgress: learnProgress } = useScroll({
    target: learnRef,
    offset: ['start 90%', 'center 55%'],
  });
  const learnSmooth = useSpring(learnProgress, { stiffness: 140, damping: 26 });
  const simX = useTransform(learnSmooth, [0, 1], prefersReduced ? [0, 0] : [-24, 0]);
  const quizX = useTransform(learnSmooth, [0, 1], prefersReduced ? [0, 0] : [24, 0]);
  const learnOpacity = useTransform(learnSmooth, [0, 0.55], prefersReduced ? [1, 1] : [0.25, 1]);

  const [stats, setStats] = useState<StatisticsResponse | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState(false);

  const [scenarioCount, setScenarioCount] = useState<number>(15);
  const [quizBankTotal, setQuizBankTotal] = useState<number>(60);

  useEffect(() => {
    let active = true;
    setStatsLoading(true);
    setStatsError(false);
    api
      .getStatistics('all', 'real', 'all')
      .then((res) => {
        if (!active) return;
        if (!res?.totals) {
  setStats(null);
  setStatsError(true);
  return;
}
setStats(res);
      })
      .catch(() => {
        if (!active) return;
        setStats(null);
        setStatsError(true);
      })
      .finally(() => {
        if (active) setStatsLoading(false);
      });

    api
      .getSimulator()
      .then((res) => {
        if (active && res.total > 0) setScenarioCount(res.total);
      })
      .catch(() => {
        /* keep fallback known count */
      });

    api
      .getQuiz({ mode: 'practice', limit: 1 })
      .then((res) => {
        if (!active || !res.bank_counts) return;
        const total =
          (res.bank_counts.practice || 0) +
          (res.bank_counts.pre || 0) +
          (res.bank_counts.post || 0);
        if (total > 0) setQuizBankTotal(total);
      })
      .catch(() => {
        /* keep fallback known count */
      });

    return () => {
      active = false;
    };
  }, []);

  const scannerCards = [
    {
      to: '/scan?tab=message',
      icon: MessageSquareWarning,
      title: t('scanners.message.title'),
      desc: t('scanners.message.desc'),
      accent: 'text-blue-600 dark:text-blue-400 bg-blue-500/10 dark:bg-blue-500/15',
    },
    {
      to: '/scan?tab=url',
      icon: Link2,
      title: t('scanners.url.title'),
      desc: t('scanners.url.desc'),
      accent: 'text-cyan-700 dark:text-cyan-400 bg-cyan-500/10 dark:bg-cyan-500/15',
    },
    {
      to: '/scan?tab=digital-arrest',
      icon: ShieldAlert,
      title: t('scanners.digitalArrest.title'),
      desc: t('scanners.digitalArrest.desc'),
      accent: 'text-red-600 dark:text-red-400 bg-red-500/10 dark:bg-red-500/15',
    },
    {
      to: '/scan?tab=app',
      icon: Smartphone,
      title: t('scanners.app.title'),
      desc: t('scanners.app.desc'),
      accent: 'text-amber-700 dark:text-amber-400 bg-amber-500/10 dark:bg-amber-500/15',
    },
    {
      to: '/scan?tab=screenshot',
      icon: ImageIcon,
      title: t('scanners.screenshot.title'),
      desc: t('scanners.screenshot.desc'),
      accent: 'text-violet-600 dark:text-violet-400 bg-violet-500/10 dark:bg-violet-500/15',
    },
    {
      to: '/scan?tab=qr',
      icon: QrCode,
      title: t('scanners.qr.title'),
      desc: t('scanners.qr.desc'),
      accent: 'text-emerald-700 dark:text-emerald-400 bg-emerald-500/10 dark:bg-emerald-500/15',
    },
    {
      to: '/scan?tab=voice',
      icon: Mic,
      title: t('scanners.voice.title'),
      desc: t('scanners.voice.desc'),
      accent: 'text-sky-700 dark:text-sky-400 bg-sky-500/10 dark:bg-sky-500/15',
    },
  ];

  const steps = [
    {
      num: '01',
      icon: Layers,
      title: t('home.how1Title'),
      desc: t('home.how1Desc'),
      accent: 'text-blue-400 bg-blue-500/15 border-blue-500/30',
    },
    {
      num: '02',
      icon: ScanSearch,
      title: t('home.how2Title'),
      desc: t('home.how2Desc'),
      accent: 'text-cyan-400 bg-cyan-500/15 border-cyan-500/30',
    },
    {
      num: '03',
      icon: ClipboardCheck,
      title: t('home.how3Title'),
      desc: t('home.how3Desc'),
      accent: 'text-emerald-400 bg-emerald-500/15 border-emerald-500/30',
    },
  ];

  const commonThreats = [
    {
      title: t('home.threat1Title'),
      desc: t('home.threat1Desc'),
      icon: ShieldAlert,
      accent: 'text-red-600 dark:text-red-400 bg-red-500/10 dark:bg-red-500/15',
      to: '/learn?category=Digital%20Arrest',
    },
    {
      title: t('home.threat2Title'),
      desc: t('home.threat2Desc'),
      icon: MessageSquareWarning,
      accent: 'text-amber-700 dark:text-amber-400 bg-amber-500/10 dark:bg-amber-500/15',
      to: '/learn?category=Phishing',
    },
    {
      title: t('home.threat3Title'),
      desc: t('home.threat3Desc'),
      icon: Smartphone,
      accent: 'text-blue-600 dark:text-blue-400 bg-blue-500/10 dark:bg-blue-500/15',
      to: '/learn?category=Mobile%20App%20Safety',
    },
    {
      title: t('home.threat4Title'),
      desc: t('home.threat4Desc'),
      icon: QrCode,
      accent: 'text-cyan-700 dark:text-cyan-400 bg-cyan-500/10 dark:bg-cyan-500/15',
      to: '/learn?category=UPI%20and%20QR%20Fraud',
    },
  ];

  const rawTips = t('home.tips', { returnObjects: true });
  const safetyTips = Array.isArray(rawTips) ? (rawTips as string[]) : [];

  // Preserve Family Safety Mode's clean, accessible 4-action home
  if (familyMode) {
    return (
      <div className="mx-auto max-w-5xl space-y-8 px-4 py-10 sm:px-6">
        <div className="space-y-3 text-center">
          <h1 className="font-heading text-4xl font-extrabold text-cs-text">
            {t('hero.heading')}
          </h1>
          <p className="mx-auto max-w-2xl text-lg text-cs-muted">
            {t('home.familySubtitle')}
          </p>
          <SpeakButton
            label={t('family.listenTips')}
            text={`${t('home.spokenTipsIntro')} ${safetyTips.join(' ')}`}
            className="mt-2"
          />
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <Link
            to="/scan?tab=message"
            className="cs-card-interactive flex flex-col items-start gap-3 p-8"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-cs-accent/20 text-cs-accent">
              <MessageSquareWarning className="h-9 w-9" />
            </div>
            <h2 className="font-heading text-2xl font-bold text-cs-text">
              {t('family.checkMessage')}
            </h2>
            <p className="text-base text-cs-muted">{t('family.checkMessageDesc')}</p>
          </Link>

          <Link
            to="/scan?tab=screenshot"
            className="cs-card-interactive flex flex-col items-start gap-3 p-8"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-cs-cyan/20 text-cs-cyan">
              <Camera className="h-9 w-9" />
            </div>
            <h2 className="font-heading text-2xl font-bold text-cs-text">
              {t('family.checkScreenshot')}
            </h2>
            <p className="text-base text-cs-muted">{t('family.checkScreenshotDesc')}</p>
          </Link>

          <Link
            to="/learn"
            className="cs-card-interactive flex flex-col items-start gap-3 p-8"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-cs-success/20 text-cs-success">
              <Volume2 className="h-9 w-9" />
            </div>
            <h2 className="font-heading text-2xl font-bold text-cs-text">
              {t('family.listenTips')}
            </h2>
            <p className="text-base text-cs-muted">{t('family.listenTipsDesc')}</p>
          </Link>

          <Link
            to="/emergency"
            className="cs-card-interactive flex flex-col items-start gap-3 border-cs-danger/50 bg-cs-danger/10 p-8 hover:border-cs-danger"
          >
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-cs-danger/25 text-cs-danger">
              <PhoneCall className="h-9 w-9" />
            </div>
            <h2 className="font-heading text-2xl font-bold text-cs-text">
              {t('family.getHelp')}
            </h2>
            <p className="text-base text-cs-muted">{t('family.getHelpDesc')}</p>
          </Link>
        </div>
      </div>
    );
  }

  const hasAnyStats = Boolean(
    stats && (stats.totals.total_scans > 0 || stats.totals.completed_quizzes > 0),
  );

  return (
    <div className="overflow-x-clip">
      {/* 1. HERO SECTION — Scroll-Driven Cybersecurity Immersion */}
      <section ref={heroRef} className="cs-hero-surface relative overflow-x-clip border-b border-cs-border">
        {/* Subtle parallax grid depth veil */}
        <motion.div
          aria-hidden="true"
          style={{ y: heroGridY }}
          className="cs-grid-bg pointer-events-none absolute inset-0 opacity-65 will-change-transform"
        />

        {/* Subtle flowing bottom scan accent seam */}
        <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 h-px overflow-hidden">
          <div className="cs-home-beam-flow h-full w-1/2 bg-gradient-to-r from-transparent via-cyan-400/70 to-transparent" />
        </div>

        <div className="relative z-10 mx-auto grid max-w-7xl items-center gap-10 px-4 py-12 sm:px-6 md:py-16 lg:grid-cols-12 lg:gap-12 lg:py-20">
          <motion.div
            style={{ y: heroCopyY, opacity: heroCopyOpacity }}
            className="space-y-6 will-change-transform lg:col-span-7"
          >
            <span className="cs-badge">
              <Sparkles className="h-3.5 w-3.5 shrink-0" />
              {t('hero.badge')}
            </span>

            <h1 className="font-heading text-4xl font-extrabold leading-[1.12] tracking-tight text-cs-text sm:text-5xl lg:text-[3.5rem]">
              {t('hero.headingStart')}{' '}
              <span className="cs-heading-gradient">{t('hero.headingAccent')}</span>
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-cs-muted sm:text-lg">
              {t('hero.subheading')}
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link to="/scan" className="cs-btn-primary px-6 py-3 text-sm sm:text-base">
                {t('hero.ctaPrimary')} <ArrowRight className="h-4 w-4" />
              </Link>
              <Link to="/learn" className="cs-btn-secondary px-6 py-3 text-sm sm:text-base">
                <BookOpen className="h-4 w-4" /> {t('hero.ctaSecondary')}
              </Link>
            </div>

            <ul className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-2 text-xs font-medium text-cs-muted sm:text-sm">
              {[t('hero.trustFree'), t('hero.trustNoLogin'), t('hero.trustLanguages')].map(
                (item) => (
                  <li key={item} className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-cs-success" />
                    <span>{item}</span>
                  </li>
                ),
              )}
            </ul>
          </motion.div>

          <div className="lg:col-span-5">
            <ScrollHeroShield progress={heroProgress} />
          </div>
        </div>
      </section>

      {/* Natural scroll-linked transition seam into scanners */}
      <HeroToScannersBridge />

      {/* 2. ALL 7 SCANNERS (4 top row + 3 centred bottom row on desktop) */}
      <section className="mx-auto max-w-7xl px-4 pb-14 pt-6 sm:px-6 lg:pb-16 lg:pt-8">
        <ScrollSectionHeading className="mx-auto mb-10 max-w-2xl text-center">
          <h2 className="font-heading text-2xl font-extrabold tracking-tight text-cs-text sm:text-3xl">
            {t('scanners.sectionTitle')}
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-cs-muted sm:text-base">
            {t('scanners.sectionSubtitle')}
          </p>
        </ScrollSectionHeading>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:flex lg:flex-wrap lg:justify-center lg:gap-5">
          {scannerCards.map((card, idx) => {
            const Icon = card.icon;
            return (
              <ScrollCardReveal
                key={card.to}
                index={idx}
                className="flex lg:w-[calc(25%-15px)]"
              >
                <Link
                  to={card.to}
                  className="cs-card-interactive group flex w-full flex-col justify-between gap-4 p-5"
                >
                  <div className="space-y-3.5">
                    <div
                      className={`inline-flex h-11 w-11 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${card.accent}`}
                    >
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <h3 className="font-heading text-base font-bold text-cs-text">
                        {card.title}
                      </h3>
                      <p className="mt-1 text-sm leading-relaxed text-cs-muted">
                        {card.desc}
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-cs-accent transition-colors group-hover:text-cs-cyan">
                    {t('scanners.open')}
                    <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
                  </span>
                </Link>
              </ScrollCardReveal>
            );
          })}
        </div>
      </section>

      {/* 3. HOW CYBERSHIELD WORKS — Scroll-Progress 3-Step Timeline */}
      <section className="cs-grid-bg border-y border-cs-border bg-cs-bg-secondary/50 py-14 lg:py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <ScrollSectionHeading className="mb-10 text-center">
            <h2 className="font-heading text-2xl font-extrabold tracking-tight text-cs-text sm:text-3xl">
              {t('home.howTitle')}
            </h2>
          </ScrollSectionHeading>

          <ScrollTimelineSection
            steps={steps}
            stepLabel={(num) => t('home.stepLabel', { num })}
          />
        </div>
      </section>

      {/* 4. COMMON CYBER THREATS & SAFETY TIPS */}
      <section className="mx-auto grid max-w-7xl items-stretch gap-8 px-4 py-14 sm:px-6 lg:grid-cols-2 lg:py-16">
        <div className="flex flex-col space-y-4">
          <ScrollSectionHeading className="flex items-center justify-between gap-2">
            <h2 className="font-heading text-2xl font-extrabold tracking-tight text-cs-text">
              {t('home.threatsTitle')}
            </h2>
            <Link
              to="/learn"
              className="whitespace-nowrap text-xs font-semibold text-cs-cyan hover:underline"
            >
              {t('home.allGuides')}
            </Link>
          </ScrollSectionHeading>

          <div className="grid flex-1 gap-3">
            {commonThreats.map((item, idx) => {
              const Icon = item.icon;
              return (
                <ScrollCardReveal key={item.to} index={idx} direction="left">
                  <Link
                    to={item.to}
                    className="cs-card-interactive group flex items-start gap-3.5 p-4"
                  >
                    <div
                      className={`mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${item.accent}`}
                    >
                      <Icon className="h-5 w-5" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-heading text-base font-bold text-cs-text">
                          {item.title}
                        </h3>
                        <ArrowRight className="h-4 w-4 shrink-0 text-cs-muted transition-transform group-hover:translate-x-1 group-hover:text-cs-cyan" />
                      </div>
                      <p className="mt-1 text-sm leading-relaxed text-cs-muted">
                        {item.desc}
                      </p>
                    </div>
                  </Link>
                </ScrollCardReveal>
              );
            })}
          </div>
        </div>

        <div className="flex flex-col space-y-4">
          <ScrollSectionHeading className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-heading text-2xl font-extrabold tracking-tight text-cs-text">
              {t('home.tipsTitle')}
            </h2>
            <SpeakButton
              text={`${t('home.spokenTipsIntro')} ${safetyTips.join(' ')}`}
              label={t('home.listen')}
            />
          </ScrollSectionHeading>

          <ScrollCardReveal direction="right" className="flex flex-1">
            <div className="cs-card flex w-full flex-1 flex-col justify-between space-y-3.5 p-6">
              {safetyTips.map((tip, i) => (
                <motion.div
                  key={i}
                  initial={prefersReduced ? { opacity: 1, x: 0 } : { opacity: 0, x: 14 }}
                  whileInView={{ opacity: 1, x: 0 }}
                  viewport={{ once: false, amount: 0.2 }}
                  transition={{
                    duration: prefersReduced ? 0 : 0.36,
                    delay: prefersReduced ? 0 : Math.min(i * 0.05, 0.35),
                    ease: [0.22, 1, 0.36, 1],
                  }}
                  className="flex items-start gap-3 text-sm leading-relaxed text-cs-text"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cs-success" />
                  <span>{tip}</span>
                </motion.div>
              ))}
            </div>
          </ScrollCardReveal>
        </div>
      </section>

      {/* 5. INTERACTIVE LEARNING SECTION */}
      <section ref={learnRef} className="mx-auto max-w-7xl px-4 py-4 sm:px-6">
        <div className="grid gap-5 md:grid-cols-2">
          <motion.div
            style={{ x: simX, opacity: learnOpacity }}
            className="cs-card flex flex-col justify-between gap-6 border-cs-accent/30 bg-gradient-to-br from-blue-500/10 via-cs-card to-cs-bg-secondary p-7 will-change-transform"
          >
            <div className="space-y-3">
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-cs-accent/20 text-cs-accent">
                <Gamepad2 className="h-6 w-6" />
              </div>
              <h2 className="font-heading text-2xl font-bold text-cs-text">
                {t('home.simCtaTitle')}
              </h2>
              <p className="text-sm leading-relaxed text-cs-muted">
                {t('home.simCtaDesc', { count: scenarioCount })}
              </p>
            </div>
            <div>
              <Link to="/simulator" className="cs-btn-primary">
                {t('home.simCtaBtn')} <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </motion.div>

          <motion.div
            style={{ x: quizX, opacity: learnOpacity }}
            className="cs-card flex flex-col justify-between gap-6 border-cs-success/30 bg-gradient-to-br from-emerald-500/10 via-cs-card to-cs-bg-secondary p-7 will-change-transform"
          >
            <div className="space-y-3">
              <div className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-cs-success/20 text-cs-success">
                <HelpCircle className="h-6 w-6" />
              </div>
              <h2 className="font-heading text-2xl font-bold text-cs-text">
                {t('home.quizCtaTitle')}
              </h2>
              <p className="text-sm leading-relaxed text-cs-muted">
                {t('home.quizCtaDesc', { count: quizBankTotal })}
              </p>
            </div>
            <div>
              <Link
                to="/quiz"
                className="cs-btn-secondary border-cs-success/40 hover:border-cs-success/60 hover:bg-cs-success/10"
              >
                {t('home.quizCtaBtn')} <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </motion.div>
        </div>
      </section>

      {/* 6. CYBERSHIELD AT A GLANCE (LIVE REAL STATS ONLY) */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:py-16">
        <ScrollSectionHeading className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-heading text-2xl font-extrabold tracking-tight text-cs-text sm:text-3xl">
              {t('home.statsTitle')}
            </h2>
            <p className="mt-1 text-sm text-cs-muted">{t('home.statsSubtitle')}</p>
          </div>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-cs-cyan hover:underline"
          >
            <BarChart3 className="h-4 w-4" />
            {t('home.viewDashboard')}
          </Link>
        </ScrollSectionHeading>

        {statsLoading ? (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="cs-card h-24 animate-pulse p-5" />
            ))}
          </div>
        ) : statsError ? (
          <div className="cs-card p-6 text-center text-sm text-cs-muted">
            {t('home.statsUnavailable')}
          </div>
        ) : !hasAnyStats ? (
          <div className="cs-card p-6 text-center text-sm text-cs-muted">
            {t('home.noStatsYet')}
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <ScrollCardReveal index={0}>
                <StatMetricCard
                  icon={ShieldCheck}
                  iconBg="bg-blue-500/10 dark:bg-blue-500/15 text-blue-600 dark:text-blue-400"
                  label={t('home.kpiTotal')}
                  numericValue={stats?.totals.total_scans ?? 0}
                  valueClass="text-cs-text"
                />
              </ScrollCardReveal>
              <ScrollCardReveal index={1}>
                <StatMetricCard
                  icon={ShieldAlert}
                  iconBg="bg-red-500/10 dark:bg-red-500/15 text-red-600 dark:text-red-400"
                  label={t('home.kpiHigh')}
                  numericValue={stats?.totals.high_risk ?? 0}
                  valueClass="text-cs-danger"
                />
              </ScrollCardReveal>
              <ScrollCardReveal index={2}>
                <StatMetricCard
                  icon={HelpCircle}
                  iconBg="bg-cyan-500/10 dark:bg-cyan-500/15 text-cyan-700 dark:text-cyan-400"
                  label={t('home.kpiQuizzes')}
                  numericValue={stats?.totals.completed_quizzes ?? 0}
                  valueClass="text-cs-cyan"
                />
              </ScrollCardReveal>
              <ScrollCardReveal index={3}>
                <StatMetricCard
                  icon={BarChart3}
                  iconBg="bg-emerald-500/10 dark:bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                  label={t('home.kpiAvgQuiz')}
                  numericValue={stats?.totals.average_quiz_score ?? null}
                  suffix="%"
                  decimals={1}
                  valueClass="text-cs-success"
                />
              </ScrollCardReveal>
            </div>
            <p className="mt-3 text-xs text-cs-muted">{t('home.statsDisclaimer')}</p>
          </>
        )}
      </section>

      {/* 7. EMERGENCY HELP BANNER */}
      <section className="mx-auto max-w-7xl px-4 pb-8 sm:px-6">
        <ScrollCardReveal>
          <div className="cs-card border-cs-danger/40 bg-gradient-to-r from-red-500/10 via-cs-card to-amber-500/5 p-6 sm:p-8">
            <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
              <div className="space-y-1.5">
                <h2 className="flex items-center gap-2 font-heading text-xl font-extrabold text-cs-text sm:text-2xl">
                  <ShieldAlert className="h-6 w-6 shrink-0 text-cs-danger" />
                  {t('home.emergencyTitle')}
                </h2>
                <p className="max-w-2xl text-sm leading-relaxed text-cs-muted">
                  {t('home.emergencyDesc')}
                </p>
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:shrink-0 xl:flex xl:flex-nowrap xl:items-center">
                <a href="tel:1930" className="cs-btn-danger">
                  <PhoneCall className="h-4 w-4 shrink-0" /> {t('home.call1930')}
                </a>
                <a href="tel:112" className="cs-btn-warning">
                  <PhoneCall className="h-4 w-4 shrink-0" /> {t('home.call112')}
                </a>
                <a
                  href="https://cybercrime.gov.in/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="cs-btn-secondary"
                >
                  {t('home.visitPortal')} <ExternalLink className="h-4 w-4 shrink-0" />
                </a>
                <Link to="/emergency" className="cs-btn-secondary">
                  {t('home.viewEmergency')} <ArrowRight className="h-4 w-4 shrink-0" />
                </Link>
              </div>
            </div>
          </div>
        </ScrollCardReveal>
      </section>
    </div>
  );
};
