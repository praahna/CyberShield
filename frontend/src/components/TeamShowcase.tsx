import React, { useEffect, useRef, useState } from 'react';
import { motion, useReducedMotion, useScroll, useTransform } from 'framer-motion';
import { useTranslation } from 'react-i18next';
import {
  MAIN_PROFILE,
  SUPPORTING_MEMBERS,
  TEAM_SHOWCASE_VARIANT,
  type SupportingMember,
  type TeamShowcaseVariant,
} from '../data/teamConfig';

interface TeamShowcaseProps {
  variant?: TeamShowcaseVariant;
}

/** Subtle GitHub brand mark (inline SVG keeps zero extra deps). */
const GitHubIcon: React.FC<{ className?: string }> = ({ className = 'h-4 w-4' }) => (
  <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
    <path d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0 0 22 12.017C22 6.484 17.522 2 12 2Z" />
  </svg>
);

/** Subtle LinkedIn brand mark (inline SVG keeps zero extra deps). */
const LinkedInIcon: React.FC<{ className?: string }> = ({ className = 'h-4 w-4' }) => (
  <svg viewBox="0 0 24 24" fill="currentColor" className={className} aria-hidden="true">
    <path d="M19 3A2 2 0 0 1 21 5v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77Z" />
  </svg>
);

/** Interactive pointer spotlight + gentle 3D perspective tilt wrapper (desktop pointer only). */
const TiltSurface: React.FC<{
  children: React.ReactNode;
  className?: string;
  spotlightColor: string;
  maxTilt?: number;
}> = ({ children, className = '', spotlightColor, maxTilt = 3.5 }) => {
  const prefersReduced = useReducedMotion();
  const [tilt, setTilt] = useState({ rx: 0, ry: 0, mx: 50, my: 50, hovered: false });

  const handleMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (prefersReduced || e.pointerType !== 'mouse') return;
    const rect = e.currentTarget.getBoundingClientRect();
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    setTilt({
      rx: (0.5 - py) * 2 * maxTilt,
      ry: (px - 0.5) * 2 * maxTilt,
      mx: px * 100,
      my: py * 100,
      hovered: true,
    });
  };

  const handleLeave = () => {
    setTilt((prev) => ({ ...prev, rx: 0, ry: 0, hovered: false }));
  };

  return (
    <div
      onPointerMove={handleMove}
      onPointerLeave={handleLeave}
      style={{
        transform: prefersReduced
          ? undefined
          : `perspective(1050px) rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
        transition: tilt.hovered ? 'transform 120ms ease-out' : 'transform 380ms cubic-bezier(0.22,1,0.36,1)',
      }}
      className={`relative will-change-transform ${className}`}
    >
      {/* Cursor-following radial highlight */}
      {!prefersReduced && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-20 rounded-[inherit] transition-opacity duration-300"
          style={{
            opacity: tilt.hovered ? 1 : 0,
            background: `radial-gradient(360px circle at ${tilt.mx}% ${tilt.my}%, ${spotlightColor}, transparent 68%)`,
          }}
        />
      )}
      {children}
    </div>
  );
};

/** Futuristic PV shield monogram with circuit traces, particles & scan sheen. */
const MainShieldArtwork: React.FC<{ monogram: string }> = ({ monogram }) => (
  <div className="relative flex h-44 w-44 shrink-0 items-center justify-center sm:h-52 sm:w-52">
    {/* Subtle halo glow */}
    <div
      aria-hidden="true"
      className="pointer-events-none absolute h-36 w-36 rounded-full bg-blue-400/15 blur-2xl dark:bg-cyan-500/20"
    />

    {/* Orbiting geometric circuit ring */}
    <svg
      viewBox="0 0 220 220"
      className="cs-team-spin-slow pointer-events-none absolute h-full w-full"
      fill="none"
      aria-hidden="true"
    >
      <circle
        cx="110"
        cy="110"
        r="98"
        stroke="currentColor"
        className="text-cyan-700/30 dark:text-cyan-400/25"
        strokeWidth="1"
        strokeDasharray="6 10"
      />
      <path
        d="M 110 12 A 98 98 0 0 1 208 110"
        stroke="#06B6D4"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeOpacity="0.65"
      />
      <circle cx="110" cy="12" r="3" fill="#3B82F6" />
      <circle cx="208" cy="110" r="3" fill="#06B6D4" />
      <circle cx="12" cy="110" r="2.2" fill="#22C55E" fillOpacity="0.7" />
    </svg>

    {/* Decorative static circuit traces */}
    <svg viewBox="0 0 220 220" className="pointer-events-none absolute h-full w-full" fill="none" aria-hidden="true">
      <path d="M 16 64 L 46 64 L 62 80" stroke="#3B82F6" strokeOpacity="0.38" strokeWidth="1.2" />
      <path d="M 204 156 L 174 156 L 158 140" stroke="#06B6D4" strokeOpacity="0.38" strokeWidth="1.2" />
      <circle cx="16" cy="64" r="2.5" fill="#3B82F6" className="cs-team-node" />
      <circle cx="204" cy="156" r="2.5" fill="#06B6D4" className="cs-team-node" />
      <circle cx="48" cy="176" r="2" fill="#22C55E" className="cs-team-drift" fillOpacity="0.7" />
      <circle cx="172" cy="44" r="2" fill="#38BDF8" className="cs-team-drift-alt" fillOpacity="0.7" />
    </svg>

    {/* Shield Frame + PV Monogram */}
    <div className="group/shield relative z-10 flex h-32 w-28 items-center justify-center overflow-hidden transition-transform duration-300 hover:scale-105 sm:h-36 sm:w-32">
      <svg viewBox="0 0 120 138" className="absolute inset-0 h-full w-full" fill="none" aria-hidden="true">
        <defs>
          <linearGradient id="pvShieldStroke" x1="12" y1="8" x2="108" y2="128" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#3B82F6" />
            <stop offset="55%" stopColor="#06B6D4" />
            <stop offset="100%" stopColor="#22C55E" />
          </linearGradient>
          <linearGradient id="pvShieldFill" x1="60" y1="8" x2="60" y2="132" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#162844" />
            <stop offset="100%" stopColor="#081322" />
          </linearGradient>
        </defs>
        <path
          d="M60 6L10 26v38c0 34 21.5 58 50 68 28.5-10 50-34 50-68V26L60 6z"
          fill="url(#pvShieldFill)"
          stroke="url(#pvShieldStroke)"
          strokeWidth="3"
        />
        <path
          d="M60 15L19 31.5v32c0 28.5 17.5 48.5 41 57.5 23.5-9 41-29 41-57.5v-32L60 15z"
          stroke="#38BDF8"
          strokeOpacity="0.28"
          strokeWidth="1.2"
        />
      </svg>

      {/* Scanning sheen inside shield */}
      <div
        aria-hidden="true"
        className="cs-team-sheen pointer-events-none absolute inset-x-3 top-0 h-14 bg-gradient-to-b from-transparent via-cyan-300/25 to-transparent"
      />

      <span className="relative z-10 font-heading text-3xl font-extrabold tracking-tight text-white drop-shadow-[0_2px_12px_rgba(6,182,212,0.45)] sm:text-4xl">
        {monogram}
      </span>
    </div>
  </div>
);

/** Theme palettes matching dark & light mode seamlessly (inspired by reference layered cards). */
const MEMBER_THEMES: Record<
  SupportingMember['accent'],
  {
    frame: string;
    innerPanel: string;
    spotlight: string;
    accentText: string;
    badgeBg: string;
    stroke: string;
    glow: string;
  }
> = {
  purple: {
    frame:
      'bg-gradient-to-br from-purple-500/45 via-fuchsia-500/25 to-violet-900/50 dark:from-purple-500/45 dark:via-fuchsia-500/20 dark:to-indigo-950/70',
    innerPanel:
      'bg-gradient-to-b from-purple-50 via-white to-violet-50/80 dark:from-[#17112B] dark:via-[#0E1326] dark:to-[#0A0F1F]',
    spotlight: 'rgba(168, 85, 247, 0.16)',
    accentText: 'text-purple-700 dark:text-purple-300',
    badgeBg: 'border-purple-500/30 bg-purple-500/10 text-purple-700 dark:text-purple-300',
    stroke: '#A855F7',
    glow: 'hover:shadow-[0_14px_38px_-14px_rgba(168,85,247,0.45)]',
  },
  emerald: {
    frame:
      'bg-gradient-to-br from-emerald-500/45 via-teal-500/25 to-emerald-900/50 dark:from-emerald-500/45 dark:via-teal-500/20 dark:to-emerald-950/70',
    innerPanel:
      'bg-gradient-to-b from-emerald-50 via-white to-teal-50/80 dark:from-[#0C211D] dark:via-[#0B1722] dark:to-[#08121B]',
    spotlight: 'rgba(16, 185, 129, 0.16)',
    accentText: 'text-emerald-700 dark:text-emerald-300',
    badgeBg: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    stroke: '#10B981',
    glow: 'hover:shadow-[0_14px_38px_-14px_rgba(16,185,129,0.45)]',
  },
  cyan: {
    frame:
      'bg-gradient-to-br from-cyan-500/45 via-sky-500/25 to-blue-900/50 dark:from-cyan-500/45 dark:via-blue-500/20 dark:to-slate-900/70',
    innerPanel:
      'bg-gradient-to-b from-cyan-50 via-white to-sky-50/80 dark:from-[#0C202E] dark:via-[#0C1726] dark:to-[#08111F]',
    spotlight: 'rgba(6, 182, 212, 0.16)',
    accentText: 'text-cyan-700 dark:text-cyan-300',
    badgeBg: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300',
    stroke: '#06B6D4',
    glow: 'hover:shadow-[0_14px_38px_-14px_rgba(6,182,212,0.45)]',
  },
};

/** Distinctive abstract cybersecurity graphic behind each supporting member's monogram. */
const MemberVisual: React.FC<{ member: SupportingMember; stroke: string }> = ({ member, stroke }) => {
  if (member.visual === 'particles') {
    return (
      <svg viewBox="0 0 260 150" className="absolute inset-0 h-full w-full" fill="none" aria-hidden="true">
        <polygon
          points="130,18 182,48 182,102 130,132 78,102 78,48"
          stroke={stroke}
          strokeOpacity="0.32"
          strokeWidth="1.2"
          className="cs-team-spin-slow"
        />
        <polygon
          points="130,34 168,56 168,94 130,116 92,94 92,56"
          stroke={stroke}
          strokeOpacity="0.2"
          strokeWidth="1"
          strokeDasharray="4 6"
        />
        {[
          [42, 34, 2.5], [218, 38, 2.2], [52, 118, 2], [208, 114, 2.8],
          [86, 26, 1.8], [178, 126, 1.8], [28, 76, 2], [232, 74, 1.8],
        ].map(([cx, cy, r], i) => (
          <circle
            key={i}
            cx={cx}
            cy={cy}
            r={r}
            fill={stroke}
            className={i % 2 === 0 ? 'cs-team-drift' : 'cs-team-drift-alt'}
            fillOpacity="0.65"
          />
        ))}
      </svg>
    );
  }

  if (member.visual === 'network') {
    const nodes: Array<[number, number]> = [
      [38, 36], [96, 28], [166, 28], [224, 42],
      [48, 112], [102, 124], [172, 120], [218, 108],
    ];
    const links: Array<[number, number]> = [
      [0, 1], [1, 2], [2, 3], [0, 4], [4, 5], [5, 6], [6, 7], [3, 7], [1, 5], [2, 6],
    ];
    return (
      <svg viewBox="0 0 260 150" className="absolute inset-0 h-full w-full" fill="none" aria-hidden="true">
        {links.map(([a, b], i) => (
          <line
            key={i}
            x1={nodes[a][0]}
            y1={nodes[a][1]}
            x2={nodes[b][0]}
            y2={nodes[b][1]}
            stroke={stroke}
            strokeOpacity="0.24"
            strokeWidth="1.1"
          />
        ))}
        {nodes.map(([cx, cy], i) => (
          <circle
            key={i}
            cx={cx}
            cy={cy}
            r={i % 3 === 0 ? 3.2 : 2.3}
            fill={stroke}
            className="cs-team-node"
            style={{ animationDelay: `${i * 0.35}s` }}
          />
        ))}
      </svg>
    );
  }

  // Electronic PCB circuit traces
  return (
    <svg viewBox="0 0 260 150" className="absolute inset-0 h-full w-full" fill="none" aria-hidden="true">
      <path d="M16 40 H64 L82 58 H104" stroke={stroke} strokeOpacity="0.32" strokeWidth="1.3" />
      <path d="M244 40 H196 L178 58 H156" stroke={stroke} strokeOpacity="0.32" strokeWidth="1.3" />
      <path d="M22 110 H72 L92 90 H106" stroke={stroke} strokeOpacity="0.32" strokeWidth="1.3" />
      <path d="M238 110 H188 L168 90 H154" stroke={stroke} strokeOpacity="0.32" strokeWidth="1.3" />
      <path d="M16 40 H64 L82 58 H104" stroke={stroke} strokeWidth="2" className="cs-team-pulse-line" />
      <path d="M244 110 H188 L168 90 H154" stroke={stroke} strokeWidth="2" className="cs-team-pulse-line-delay-1" />
      {[
        [16, 40], [244, 40], [22, 110], [238, 110],
      ].map(([cx, cy], i) => (
        <circle key={i} cx={cx} cy={cy} r="3" fill={stroke} className="cs-team-node" />
      ))}
    </svg>
  );
};

export const TeamShowcase: React.FC<TeamShowcaseProps> = ({
  variant = TEAM_SHOWCASE_VARIANT,
}) => {
  const { t } = useTranslation();
  const prefersReduced = useReducedMotion();
  const sectionRef = useRef<HTMLElement>(null);
  const [inViewport, setInViewport] = useState(true);

  const isTeam = variant === 'team';

  // Pause continuous ambient animations when outside viewport for smooth battery/perf
  useEffect(() => {
    const el = sectionRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(
      ([entry]) => setInViewport(entry.isIntersecting),
      { threshold: 0.05 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // Scroll-linked progress exclusively for this section (never hijacks scroll or locks viewport)
  const { scrollYProgress } = useScroll({
    target: sectionRef,
    offset: ['start 92%', 'center 42%'],
  });

  const headingY = useTransform(scrollYProgress, [0, 0.35], prefersReduced ? [0, 0] : [26, 0]);
  const headingOpacity = useTransform(scrollYProgress, [0, 0.3], prefersReduced ? [1, 1] : [0.22, 1]);
  const mainY = useTransform(scrollYProgress, [0.08, 0.55], prefersReduced ? [0, 0] : [30, 0]);
  const mainScale = useTransform(scrollYProgress, [0.08, 0.55], prefersReduced ? [1, 1] : [0.96, 1]);
  const mainOpacity = useTransform(scrollYProgress, [0.08, 0.45], prefersReduced ? [1, 1] : [0.3, 1]);
  const branchProgress = useTransform(scrollYProgress, [0.3, 0.78], prefersReduced ? [1, 1] : [0, 1]);

  // Smooth staggered scroll-linked reveal for supporting cards (forward & reverse)
  // Finishes smoothly well before bottom-of-viewport on short laptop and mobile screens.
  const card0Y = useTransform(scrollYProgress, [0.34, 0.66], prefersReduced ? [0, 0] : [26, 0]);
  const card1Y = useTransform(scrollYProgress, [0.42, 0.74], prefersReduced ? [0, 0] : [32, 0]);
  const card2Y = useTransform(scrollYProgress, [0.5, 0.82], prefersReduced ? [0, 0] : [38, 0]);
  const cardYs = [card0Y, card1Y, card2Y];

  const card0Op = useTransform(scrollYProgress, [0.32, 0.56], prefersReduced ? [1, 1] : [0.22, 1]);
  const card1Op = useTransform(scrollYProgress, [0.4, 0.64], prefersReduced ? [1, 1] : [0.22, 1]);
  const card2Op = useTransform(scrollYProgress, [0.48, 0.72], prefersReduced ? [1, 1] : [0.22, 1]);
  const cardOps = [card0Op, card1Op, card2Op];

  return (
    <section
      ref={sectionRef}
      aria-labelledby="team-showcase-heading"
      className={`py-4 sm:py-6 ${inViewport ? '' : 'cs-team-paused'}`}
    >
      {/* 1. Two-Line Bold Heading with Masked Editorial Reveal */}
      <div className="mb-8 overflow-hidden text-center sm:mb-10">
        <motion.div style={{ y: headingY, opacity: headingOpacity }}>
          <h2
            id="team-showcase-heading"
            className="font-heading text-4xl font-extrabold uppercase leading-[0.98] tracking-tight sm:text-5xl lg:text-6xl"
          >
            <span className="block text-cs-text">
              {isTeam ? t('team.headingLine1') : t('team.personalHeadingLine1')}
            </span>
            <span className="cs-heading-gradient block">
              {isTeam ? t('team.headingLine2') : t('team.personalHeadingLine2')}
            </span>
          </h2>
        </motion.div>
      </div>

      {/* 2. Main Profile Card (Praahna V — centred, 600–750px wide on desktop) */}
      <motion.div
        style={{ y: mainY, scale: mainScale, opacity: mainOpacity }}
        className="relative z-10 mx-auto w-full max-w-[720px] will-change-transform"
      >
        <TiltSurface
          spotlightColor="rgba(6, 182, 212, 0.14)"
          maxTilt={2.5}
          className="rounded-[1.75rem] bg-gradient-to-br from-blue-500/50 via-cyan-400/35 to-blue-700/45 p-[2px] shadow-[0_18px_50px_-20px_rgba(6,182,212,0.38)] transition-shadow duration-300 hover:shadow-[0_22px_60px_-18px_rgba(6,182,212,0.5)]"
        >
          <div className="cs-team-grid-bg relative overflow-hidden rounded-[calc(1.75rem-2px)] bg-gradient-to-b from-white via-sky-50/60 to-blue-50/50 p-6 backdrop-blur-md dark:from-[#102038]/95 dark:via-[#0B1729]/95 dark:to-[#07111F]/95 sm:p-8">
            <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-center sm:gap-8">
              {/* Futuristic PV Shield Emblem */}
              <MainShieldArtwork monogram={MAIN_PROFILE.monogram} />

              {/* Profile Details */}
              <div className="min-w-0 flex-1 space-y-3 text-center sm:text-left">
                <span className="inline-flex items-center rounded-full border border-cs-cyan/35 bg-cs-cyan/10 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-cs-cyan">
                  {t(MAIN_PROFILE.roleKey)}
                </span>

                <h3 className="font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
                  {MAIN_PROFILE.name}
                </h3>

                <p className="text-sm font-medium leading-relaxed text-cs-muted">
                  {t(MAIN_PROFILE.departmentKey)}
                </p>

                {/* Dedicated GitHub & LinkedIn Icon Buttons */}
                <div className="flex flex-wrap items-center justify-center gap-2.5 pt-2 sm:justify-start">
                  <a
                    href={MAIN_PROFILE.githubUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label="Praahna V on GitHub"
                    className="inline-flex items-center gap-2 rounded-xl border border-cs-border bg-cs-card px-3.5 py-2 text-xs font-semibold text-cs-text shadow-sm transition hover:-translate-y-0.5 hover:border-cs-cyan/50 hover:text-cs-cyan focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
                  >
                    <GitHubIcon className="h-4 w-4 shrink-0" />
                    <span>GitHub</span>
                  </a>
                  <a
                    href={MAIN_PROFILE.linkedinUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label="Praahna V on LinkedIn"
                    className="inline-flex items-center gap-2 rounded-xl border border-cs-border bg-cs-card px-3.5 py-2 text-xs font-semibold text-cs-text shadow-sm transition hover:-translate-y-0.5 hover:border-cs-accent/50 hover:text-cs-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70"
                  >
                    <LinkedInIcon className="h-4 w-4 shrink-0" />
                    <span>LinkedIn</span>
                  </a>
                </div>
              </div>
            </div>
          </div>
        </TiltSurface>
      </motion.div>

      {/* 3. Connected Team Member Cards (TEAM variant ONLY) */}
      {isTeam && SUPPORTING_MEMBERS.length > 0 && (
        <>
          {/* Desktop / Tablet Symmetrical SVG Circuit Branching */}
          <div className="relative z-0 -my-1 hidden h-20 w-full md:block" aria-hidden="true">
            <svg viewBox="0 0 900 84" className="h-full w-full overflow-visible" preserveAspectRatio="none" fill="none">
              {/* Trunk from main card bottom center */}
              <motion.path
                d="M 450 0 V 30"
                stroke="#06B6D4"
                strokeWidth="2"
                strokeOpacity="0.55"
                style={{ pathLength: branchProgress }}
              />
              {/* Left branch -> Purple accent */}
              <motion.path
                d="M 450 30 H 168 Q 150 30 150 48 V 84"
                stroke="#A855F7"
                strokeWidth="2"
                strokeOpacity="0.55"
                style={{ pathLength: branchProgress }}
              />
              {/* Center branch -> Emerald accent */}
              <motion.path
                d="M 450 30 V 84"
                stroke="#10B981"
                strokeWidth="2"
                strokeOpacity="0.6"
                style={{ pathLength: branchProgress }}
              />
              {/* Right branch -> Cyan accent */}
              <motion.path
                d="M 450 30 H 732 Q 750 30 750 48 V 84"
                stroke="#06B6D4"
                strokeWidth="2"
                strokeOpacity="0.55"
                style={{ pathLength: branchProgress }}
              />

              {/* Subtle travelling light pulses along branches */}
              <path
                d="M 450 0 V 30 H 168 Q 150 30 150 48 V 84"
                stroke="#C084FC"
                strokeWidth="2.4"
                strokeLinecap="round"
                className="cs-team-pulse-line"
              />
              <path
                d="M 450 0 V 84"
                stroke="#34D399"
                strokeWidth="2.4"
                strokeLinecap="round"
                className="cs-team-pulse-line-delay-1"
              />
              <path
                d="M 450 0 V 30 H 732 Q 750 30 750 48 V 84"
                stroke="#22D3EE"
                strokeWidth="2.4"
                strokeLinecap="round"
                className="cs-team-pulse-line-delay-2"
              />

              {/* Junction node */}
              <circle cx="450" cy="30" r="4.5" fill="#06B6D4" className="cs-team-node" />
              <circle cx="150" cy="82" r="3" fill="#A855F7" />
              <circle cx="450" cy="82" r="3" fill="#10B981" />
              <circle cx="750" cy="82" r="3" fill="#06B6D4" />
            </svg>
          </div>

          {/* Mobile Vertical Circuit Spine Connector */}
          <div className="relative flex justify-center py-0 md:hidden" aria-hidden="true">
            <div className="h-8 w-0.5 bg-gradient-to-b from-cyan-400 via-purple-400 to-emerald-400 opacity-60" />
          </div>

          {/* Three Equal Supporting Member Cards (scroll-linked staggered choreography) */}
          <div className="relative z-10 grid grid-cols-1 gap-5 md:grid-cols-3 md:gap-5">
            {SUPPORTING_MEMBERS.map((member, idx) => {
              const theme = MEMBER_THEMES[member.accent];
              return (
                <motion.div
                  key={member.id}
                  style={{ y: cardYs[idx] ?? 0, opacity: cardOps[idx] ?? 1 }}
                  className="relative flex flex-col items-stretch will-change-transform"
                >
                  {/* Mobile vertical connector between stacked cards */}
                  {idx > 0 && (
                    <div
                      aria-hidden="true"
                      className="mx-auto -mt-5 mb-0 h-5 w-0.5 bg-gradient-to-b from-cs-border to-cs-cyan/60 md:hidden"
                    />
                  )}

                  {/* Reference-inspired thick layered gradient outer frame */}
                  <TiltSurface
                    spotlightColor={theme.spotlight}
                    maxTilt={3.5}
                    className={`flex h-full flex-col rounded-[1.5rem] p-2.5 shadow-card transition-shadow duration-300 ${theme.frame} ${theme.glow}`}
                  >
                    <div
                      className={`relative flex h-full min-h-[252px] flex-col justify-between overflow-hidden rounded-[1.1rem] border border-cs-border p-4 ${theme.innerPanel}`}
                    >
                      {/* Top subtle telemetry label */}
                      <div className="relative z-10 flex items-center justify-between text-[10px] font-bold uppercase tracking-widest text-cs-muted">
                        <span className={theme.accentText}>{member.codeLabel}</span>
                        <span>{t(member.departmentKey)}</span>
                      </div>

                      {/* Monogram-centred abstract cybersecurity artwork */}
                      <div className="relative my-2 flex flex-1 items-center justify-center">
                        <MemberVisual member={member} stroke={theme.stroke} />
                        <div
                          className={`relative z-10 flex h-16 w-16 items-center justify-center rounded-2xl border bg-cs-card/90 shadow-lg backdrop-blur-sm transition-transform duration-300 hover:scale-105 ${theme.badgeBg}`}
                        >
                          <span className="font-heading text-2xl font-extrabold tracking-tight text-cs-text">
                            {member.monogram}
                          </span>
                        </div>
                      </div>

                      {/* Layered bottom-left name & role badge (non-clickable — zero link arrow) */}
                      <div className="relative z-10 rounded-xl border border-cs-border bg-cs-card/95 px-3.5 py-2.5 shadow-sm backdrop-blur-sm">
                        <span
                          className={`inline-block rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${theme.badgeBg}`}
                        >
                          {t(member.roleKey)}
                        </span>
                        <h3 className="mt-1 font-heading text-lg font-extrabold tracking-tight text-cs-text">
                          {member.name}
                        </h3>
                      </div>
                    </div>
                  </TiltSurface>
                </motion.div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
};
