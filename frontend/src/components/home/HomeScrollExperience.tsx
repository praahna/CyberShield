import React, { useEffect, useRef, useState } from 'react';
import {
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from 'framer-motion';
import { Link2, Lock, Mail, Mic, QrCode, Smartphone, type LucideIcon } from 'lucide-react';
import { CyberShieldLogo } from '../CyberShieldLogo';

interface OrbitIconConfig {
  id: string;
  icon: LucideIcon;
  /** Desktop offset from center in px */
  dx: number;
  dy: number;
  /** Color theme matching scanner iconography */
  color: string;
  dur: string;
  delay: string;
  hideOnTiny?: boolean;
}

const ORBIT_ICONS: OrbitIconConfig[] = [
  {
    id: 'mail',
    icon: Mail,
    dx: -150,
    dy: -92,
    color: 'text-blue-600 dark:text-blue-400 border-blue-500/25',
    dur: '4.6s',
    delay: '0s',
  },
  {
    id: 'link',
    icon: Link2,
    dx: 148,
    dy: -82,
    color: 'text-cyan-700 dark:text-cyan-400 border-cyan-500/25',
    dur: '5.2s',
    delay: '0.4s',
  },
  {
    id: 'qr',
    icon: QrCode,
    dx: -148,
    dy: 84,
    color: 'text-emerald-700 dark:text-emerald-400 border-emerald-500/25',
    dur: '4.9s',
    delay: '0.9s',
  },
  {
    id: 'lock',
    icon: Lock,
    dx: 146,
    dy: 88,
    color: 'text-sky-700 dark:text-sky-400 border-sky-500/25',
    dur: '5.6s',
    delay: '0.2s',
  },
  {
    id: 'app',
    icon: Smartphone,
    dx: -18,
    dy: -152,
    color: 'text-amber-700 dark:text-amber-400 border-amber-500/25',
    dur: '5.4s',
    delay: '0.7s',
    hideOnTiny: true,
  },
  {
    id: 'voice',
    icon: Mic,
    dx: 14,
    dy: 152,
    color: 'text-violet-600 dark:text-violet-400 border-violet-500/25',
    dur: '5.0s',
    delay: '1.1s',
    hideOnTiny: true,
  },
];

const PARTICLES = [
  { x: '16%', y: '22%', size: 4, color: 'bg-cyan-400', dur: '4.2s', delay: '0s' },
  { x: '84%', y: '18%', size: 3.5, color: 'bg-blue-400', dur: '5.1s', delay: '0.6s' },
  { x: '22%', y: '78%', size: 3.5, color: 'bg-emerald-400', dur: '4.8s', delay: '1.2s' },
  { x: '78%', y: '74%', size: 4, color: 'bg-sky-400', dur: '5.6s', delay: '0.3s' },
  { x: '48%', y: '8%', size: 3, color: 'bg-cyan-300', dur: '4.4s', delay: '0.9s' },
  { x: '8%', y: '50%', size: 3, color: 'bg-blue-500', dur: '5.8s', delay: '1.5s' },
  { x: '92%', y: '48%', size: 3.5, color: 'bg-cyan-400', dur: '4.9s', delay: '0.4s' },
  { x: '34%', y: '90%', size: 3, color: 'bg-blue-400', dur: '5.3s', delay: '0.7s' },
  { x: '66%', y: '88%', size: 2.5, color: 'bg-emerald-400', dur: '4.5s', delay: '1.1s' },
  { x: '30%', y: '12%', size: 2.5, color: 'bg-sky-400', dur: '6.0s', delay: '0.5s' },
  { x: '70%', y: '12%', size: 3, color: 'bg-cyan-400', dur: '5.2s', delay: '1.4s' },
  { x: '52%', y: '94%', size: 2.5, color: 'bg-cyan-300', dur: '4.7s', delay: '0.2s' },
];

/** Individual security vector node that smoothly converges toward the shield center on scroll. */
const ConvergingSecurityIcon: React.FC<{
  cfg: OrbitIconConfig;
  progress: MotionValue<number>;
  compact: boolean;
  prefersReduced: boolean;
}> = ({ cfg, progress, compact, prefersReduced }) => {
  const Icon = cfg.icon;
  const scaleFactor = compact ? 0.66 : 1;
  const startX = Math.round(cfg.dx * scaleFactor);
  const startY = Math.round(cfg.dy * scaleFactor);

  // Pull icons gracefully inward into the shield pedestal as user scrolls down
  const x = useTransform(progress, [0, 0.72, 1], prefersReduced ? [startX, startX, startX] : [startX, startX * 0.22, 0]);
  const y = useTransform(progress, [0, 0.72, 1], prefersReduced ? [startY, startY, startY] : [startY, startY * 0.22, 0]);
  const scale = useTransform(progress, [0, 0.65, 1], prefersReduced ? [1, 1, 1] : [1, 0.84, 0.42]);
  const opacity = useTransform(progress, [0, 0.58, 0.92], prefersReduced ? [1, 1, 1] : [1, 0.9, 0]);
  const rotate = useTransform(
    progress,
    [0, 1],
    prefersReduced ? [0, 0] : [0, cfg.dx > 0 ? -18 : 18],
  );

  // Compute subtle beam line angle toward center (visual indicator during idle)
  const beamLen = Math.max(40, Math.hypot(startX, startY) - 62);
  const angleDeg = (Math.atan2(-startY, -startX) * 180) / Math.PI;

  return (
    <motion.div
      style={{ x, y, scale, opacity, rotate }}
      className={`pointer-events-none absolute z-30 flex items-center justify-center will-change-transform ${
        cfg.hideOnTiny ? 'hidden sm:flex' : 'flex'
      }`}
    >
      {/* Faint radial tether pointing toward shield center */}
      <div
        aria-hidden="true"
        style={{
          width: `${Math.round(beamLen)}px`,
          transformOrigin: 'left center',
          transform: `rotate(${angleDeg}deg)`,
        }}
        className="pointer-events-none absolute left-1/2 top-1/2 hidden h-px bg-gradient-to-r from-cyan-400/35 via-blue-400/15 to-transparent sm:block"
      />
      <div
        style={{ '--i-dur': cfg.dur, '--i-delay': cfg.delay } as React.CSSProperties}
        className={`cs-home-icon-bob cs-card flex h-10 w-10 items-center justify-center rounded-xl backdrop-blur-md sm:h-11 sm:w-11 ${cfg.color}`}
      >
        <Icon className="h-4 w-4 sm:h-5 sm:w-5" strokeWidth={1.9} />
      </div>
    </motion.div>
  );
};

/**
 * Interactive 3D-style cybersecurity shield driven by BOTH scroll progress
 * and gentle desktop pointer tilt. Automatically adapts on mobile and pauses off-screen.
 */
export const ScrollHeroShield: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const prefersReduced = Boolean(useReducedMotion());
  const containerRef = useRef<HTMLDivElement>(null);
  const [inView, setInView] = useState(true);
  const [isCompact, setIsCompact] = useState(false);

  // Smooth mouse tilt layered independently on top of scroll transform
  const ptrX = useMotionValue(0);
  const ptrY = useMotionValue(0);
  const tiltY = useSpring(useTransform(ptrX, [-0.5, 0.5], [-10, 10]), { stiffness: 160, damping: 22 });
  const tiltX = useSpring(useTransform(ptrY, [-0.5, 0.5], [10, -10]), { stiffness: 160, damping: 22 });

  useEffect(() => {
    const mq = window.matchMedia('(max-width: 639px)');
    const sync = () => setIsCompact(mq.matches);
    sync();
    mq.addEventListener?.('change', sync);
    return () => mq.removeEventListener?.('change', sync);
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(
      ([entry]) => setInView(entry.isIntersecting),
      { threshold: 0.02 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (prefersReduced || e.pointerType !== 'mouse') return;
    const rect = e.currentTarget.getBoundingClientRect();
    ptrX.set((e.clientX - rect.left) / rect.width - 0.5);
    ptrY.set((e.clientY - rect.top) / rect.height - 0.5);
  };

  const handlePointerLeave = () => {
    ptrX.set(0);
    ptrY.set(0);
  };

  // Scroll-linked 3D rotation, depth scale, and vertical glide
  const shieldRotateY = useTransform(progress, [0, 0.5, 1], prefersReduced ? [0, 0, 0] : [0, 18, 30]);
  const shieldRotateX = useTransform(progress, [0, 0.5, 1], prefersReduced ? [0, 0, 0] : [0, -7, -14]);
  const shieldScale = useTransform(progress, [0, 0.45, 1], prefersReduced ? [1, 1, 1] : [1, 1.12, 0.9]);
  const shieldY = useTransform(progress, [0, 1], prefersReduced ? [0, 0] : [0, 44]);

  const outerRingRotate = useTransform(progress, [0, 1], prefersReduced ? [0, 0] : [0, 145]);
  const innerRingRotate = useTransform(progress, [0, 1], prefersReduced ? [0, 0] : [0, -110]);
  const glowScale = useTransform(progress, [0, 0.5, 1], prefersReduced ? [1, 1, 1] : [1, 1.32, 0.85]);
  const glowOpacity = useTransform(progress, [0, 0.45, 1], prefersReduced ? [0.7, 0.7, 0.7] : [0.68, 1, 0.3]);
  const particlesScale = useTransform(progress, [0, 1], prefersReduced ? [1, 1] : [1, 0.62]);
  const particlesOpacity = useTransform(progress, [0, 0.85, 1], prefersReduced ? [0.85, 0.85, 0.85] : [0.9, 0.45, 0.15]);

  return (
    <div
      ref={containerRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      aria-hidden="true"
      className={`cs-home-3d-stage relative mx-auto flex h-[300px] w-full max-w-[380px] select-none items-center justify-center sm:h-[380px] sm:max-w-[430px] lg:h-[420px] lg:max-w-[460px] ${
        inView ? '' : 'cs-home-paused'
      }`}
    >
      {/* Localized radial cyber grid fading softly at edges */}
      <div className="cs-home-shield-grid pointer-events-none absolute inset-0 rounded-full opacity-80" />

      {/* Dynamic glowing core aura responding to scroll */}
      <motion.div
        style={{ scale: glowScale, opacity: glowOpacity }}
        className="pointer-events-none absolute h-56 w-56 rounded-full bg-gradient-to-tr from-blue-500/25 via-cyan-400/25 to-emerald-400/15 blur-3xl sm:h-72 sm:w-72"
      />

      {/* Ambient expanding radar pulse rings */}
      <div className="cs-home-pulse-ring pointer-events-none absolute h-52 w-52 rounded-full border border-cyan-400/35 sm:h-64 sm:w-64" />
      <div className="cs-home-pulse-ring-delayed pointer-events-none absolute h-52 w-52 rounded-full border border-blue-500/30 sm:h-64 sm:w-64" />

      {/* Subtle floating particle field converging gently with scroll */}
      <motion.div
        style={{ scale: particlesScale, opacity: particlesOpacity }}
        className="pointer-events-none absolute inset-0"
      >
        {PARTICLES.map((p, idx) => (
          <span
            key={idx}
            style={
              {
                left: p.x,
                top: p.y,
                width: `${p.size}px`,
                height: `${p.size}px`,
                '--p-dur': p.dur,
                '--p-delay': p.delay,
              } as React.CSSProperties
            }
            className={`cs-home-particle absolute rounded-full ${p.color} shadow-[0_0_8px_rgba(6,182,212,0.55)]`}
          />
        ))}
      </motion.div>

      {/* Scroll-driven 3D shield assembly */}
      <motion.div
        style={{
          y: shieldY,
          scale: shieldScale,
          rotateY: shieldRotateY,
          rotateX: shieldRotateX,
        }}
        className="cs-home-3d-preserve relative flex items-center justify-center will-change-transform"
      >
        {/* Interactive pointer tilt layer */}
        <motion.div
          style={prefersReduced ? undefined : { rotateX: tiltX, rotateY: tiltY }}
          className="cs-home-3d-preserve relative flex h-[240px] w-[240px] items-center justify-center sm:h-[300px] sm:w-[300px]"
        >
          {/* Back depth glowing bezel plate */}
          <div
            style={{ transform: 'translateZ(-30px)' }}
            className="cs-home-bevel-plate pointer-events-none absolute h-[182px] w-[182px] rounded-full sm:h-[224px] sm:w-[224px]"
          />

          {/* Outer scroll-rotated precision telemetry ring */}
          <motion.div
            style={{ rotate: outerRingRotate, transform: 'translateZ(-6px)' }}
            className="pointer-events-none absolute h-[244px] w-[244px] will-change-transform sm:h-[304px] sm:w-[304px]"
          >
            <svg viewBox="0 0 320 320" className="cs-home-ring-spin h-full w-full" fill="none">
              <circle
                cx="160"
                cy="160"
                r="152"
                stroke="currentColor"
                className="text-cyan-600/25 dark:text-cyan-400/25"
                strokeWidth="1.2"
                strokeDasharray="6 11"
              />
              <path
                d="M 160 8 A 152 152 0 0 1 285 74"
                stroke="#06B6D4"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeOpacity="0.72"
              />
              <path
                d="M 160 312 A 152 152 0 0 1 35 246"
                stroke="#3B82F6"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeOpacity="0.58"
              />
              <circle cx="160" cy="8" r="4" fill="#06B6D4" />
              <circle cx="312" cy="160" r="3" fill="#3B82F6" />
              <circle cx="160" cy="312" r="3.5" fill="#22C55E" />
            </svg>
          </motion.div>

          {/* Mid counter-rotating calibrated radar ring */}
          <motion.div
            style={{ rotate: innerRingRotate, transform: 'translateZ(10px)' }}
            className="pointer-events-none absolute h-[196px] w-[196px] will-change-transform sm:h-[244px] sm:w-[244px]"
          >
            <svg viewBox="0 0 260 260" className="cs-home-ring-spin-rev h-full w-full" fill="none">
              <circle
                cx="130"
                cy="130"
                r="122"
                stroke="currentColor"
                className="text-blue-600/20 dark:text-blue-400/25"
                strokeWidth="1.2"
                strokeDasharray="2 7"
              />
              <path
                d="M 130 8 A 122 122 0 0 1 252 130"
                stroke="#22C55E"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeOpacity="0.58"
              />
              <path
                d="M 130 252 A 122 122 0 0 1 8 130"
                stroke="#38BDF8"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeOpacity="0.62"
              />
              <circle cx="252" cy="130" r="3" fill="#22C55E" />
              <circle cx="8" cy="130" r="2.8" fill="#38BDF8" />
            </svg>
          </motion.div>

          {/* Front elevated 3D shield pedestal housing the exact existing logo */}
          <div
            style={{ transform: 'translateZ(28px)' }}
            className="cs-home-pedestal relative z-10 flex h-36 w-36 items-center justify-center overflow-hidden rounded-[2rem] backdrop-blur-md transition-transform duration-300 hover:scale-[1.03] sm:h-44 sm:w-44"
          >
            {/* Subtle top glass edge highlight */}
            <div className="pointer-events-none absolute inset-x-4 top-0 h-px bg-gradient-to-r from-transparent via-cyan-300/65 to-transparent" />
            {/* Vertical scanning beam */}
            <div className="cs-home-scan-sweep pointer-events-none absolute inset-0 bg-gradient-to-b from-transparent via-cyan-400/22 to-transparent" />
            {/* Shield corner calibration ticks */}
            <span className="pointer-events-none absolute left-3 top-3 h-2.5 w-2.5 rounded-tl border-l border-t border-cyan-400/60" />
            <span className="pointer-events-none absolute right-3 top-3 h-2.5 w-2.5 rounded-tr border-r border-t border-cyan-400/60" />
            <span className="pointer-events-none absolute bottom-3 left-3 h-2.5 w-2.5 rounded-bl border-b border-l border-cyan-400/60" />
            <span className="pointer-events-none absolute bottom-3 right-3 h-2.5 w-2.5 rounded-br border-b border-r border-cyan-400/60" />

            <div className="relative z-10 drop-shadow-[0_10px_22px_rgba(6,182,212,0.34)]">
              <CyberShieldLogo size={isCompact ? 76 : 94} />
            </div>
          </div>
        </motion.div>
      </motion.div>

      {/* Six floating threat-vector icons converging smoothly toward the shield on scroll */}
      {ORBIT_ICONS.map((cfg) => (
        <ConvergingSecurityIcon
          key={cfg.id}
          cfg={cfg}
          progress={progress}
          compact={isCompact}
          prefersReduced={prefersReduced}
        />
      ))}
    </div>
  );
};

/** Luminous scroll-linked seam transitioning naturally from the hero into the scanners section. */
export const HeroToScannersBridge: React.FC = () => {
  const ref = useRef<HTMLDivElement>(null);
  const prefersReduced = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start 95%', 'end 40%'],
  });
  const lineScale = useSpring(scrollYProgress, { stiffness: 160, damping: 28 });

  return (
    <div ref={ref} aria-hidden="true" className="relative mx-auto flex h-10 w-full max-w-xs items-center justify-center overflow-hidden">
      <div className="h-full w-px bg-cs-border/70" />
      <motion.div
        style={{ scaleY: prefersReduced ? 1 : lineScale, originY: 0 }}
        className="absolute top-0 h-full w-[2px] bg-gradient-to-b from-cyan-400 via-blue-500 to-transparent shadow-[0_0_10px_rgba(6,182,212,0.65)]"
      />
    </div>
  );
};

/** Staggered scroll-driven card reveal that plays smoothly forward and backward. */
export const ScrollCardReveal: React.FC<{
  children: React.ReactNode;
  index?: number;
  className?: string;
  direction?: 'up' | 'left' | 'right';
}> = ({ children, index = 0, className = '', direction = 'up' }) => {
  const prefersReduced = useReducedMotion();
  const initialOffset =
    direction === 'left'
      ? { x: -24, y: 12 }
      : direction === 'right'
        ? { x: 24, y: 12 }
        : { x: 0, y: 26 };

  return (
    <motion.div
      initial={prefersReduced ? { opacity: 1, x: 0, y: 0, scale: 1 } : { opacity: 0, ...initialOffset, scale: 0.97 }}
      whileInView={{ opacity: 1, x: 0, y: 0, scale: 1 }}
      viewport={{ once: false, amount: 0.14 }}
      transition={{
        duration: prefersReduced ? 0 : 0.48,
        delay: prefersReduced ? 0 : Math.min(index * 0.055, 0.3),
        ease: [0.22, 1, 0.36, 1],
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
};

/** Scroll-progress-driven horizontal (desktop) / vertical (mobile) timeline wrapper for How CyberShield Works. */
export interface TimelineStepItem {
  num: string;
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  desc: string;
  accent: string;
}

export const ScrollTimelineSection: React.FC<{
  steps: TimelineStepItem[];
  stepLabel: (num: string) => string;
}> = ({ steps, stepLabel }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const prefersReduced = useReducedMotion();
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start 84%', 'center 46%'],
  });
  const smoothProgress = useSpring(scrollYProgress, { stiffness: 150, damping: 28, mass: 0.3 });

  // Sequential activation glow for each of the 3 steps as the progress line passes through
  const step0Scale = useTransform(smoothProgress, [0, 0.18, 0.3], prefersReduced ? [1, 1, 1] : [0.92, 1.08, 1]);
  const step1Scale = useTransform(smoothProgress, [0.28, 0.5, 0.65], prefersReduced ? [1, 1, 1] : [0.92, 1.08, 1]);
  const step2Scale = useTransform(smoothProgress, [0.62, 0.85, 1], prefersReduced ? [1, 1, 1] : [0.92, 1.08, 1]);
  const stepScales = [step0Scale, step1Scale, step2Scale];

  const step0Opacity = useTransform(smoothProgress, [0, 0.2], prefersReduced ? [1, 1] : [0.45, 1]);
  const step1Opacity = useTransform(smoothProgress, [0.26, 0.52], prefersReduced ? [1, 1] : [0.4, 1]);
  const step2Opacity = useTransform(smoothProgress, [0.58, 0.88], prefersReduced ? [1, 1] : [0.4, 1]);
  const stepOpacities = [step0Opacity, step1Opacity, step2Opacity];

  return (
    <div ref={containerRef} className="relative grid gap-8 md:grid-cols-3 md:gap-6">
      {/* Desktop base rail + live scroll-progress fill */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-[16%] right-[16%] top-7 hidden h-[2px] overflow-hidden rounded-full bg-cs-border md:block"
      >
        <motion.div
          style={{ scaleX: prefersReduced ? 1 : smoothProgress, originX: 0 }}
          className="h-full w-full bg-gradient-to-r from-blue-500 via-cyan-400 to-emerald-400 shadow-[0_0_12px_rgba(6,182,212,0.7)]"
        />
      </div>

      {/* Mobile base vertical rail + live scroll-progress fill */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute bottom-10 left-7 top-10 w-[2px] overflow-hidden rounded-full bg-cs-border md:hidden"
      >
        <motion.div
          style={{ scaleY: prefersReduced ? 1 : smoothProgress, originY: 0 }}
          className="h-full w-full bg-gradient-to-b from-blue-500 via-cyan-400 to-emerald-400 shadow-[0_0_10px_rgba(6,182,212,0.6)]"
        />
      </div>

      {steps.map((step, idx) => {
        const Icon = step.icon;
        return (
          <motion.div
            key={step.num}
            style={{ opacity: stepOpacities[idx] ?? 1 }}
            className="relative flex items-start gap-4 md:flex-col md:items-center md:text-center"
          >
            <motion.div
              style={{ scale: stepScales[idx] ?? 1 }}
              className={`relative z-10 flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl border bg-cs-card shadow-md ${step.accent}`}
            >
              <Icon className="h-6 w-6" />
            </motion.div>
            <div className="space-y-1.5 pt-0.5 md:pt-2">
              <span className="text-[11px] font-bold uppercase tracking-widest text-cs-cyan">
                {stepLabel(step.num)}
              </span>
              <h3 className="font-heading text-lg font-bold text-cs-text">{step.title}</h3>
              <p className="max-w-xs text-sm leading-relaxed text-cs-muted">{step.desc}</p>
            </div>
          </motion.div>
        );
      })}
    </div>
  );
};

/** Subtle heading reveal band for Home sections. */
export const ScrollSectionHeading: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => {
  const prefersReduced = useReducedMotion();
  return (
    <motion.div
      initial={prefersReduced ? { opacity: 1, y: 0 } : { opacity: 0, y: 18 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: false, amount: 0.28 }}
      transition={{ duration: prefersReduced ? 0 : 0.45, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
};
