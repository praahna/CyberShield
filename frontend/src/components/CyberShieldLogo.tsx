import React from 'react';
import { Lock, Link2, Mail, QrCode } from 'lucide-react';

export const CyberShieldLogo: React.FC<{ size?: number }> = ({ size = 34 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 64 64"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-hidden="true"
  >
    <defs>
      <linearGradient id="csLogoGrad" x1="8" y1="6" x2="56" y2="58" gradientUnits="userSpaceOnUse">
        <stop offset="0%" stopColor="#3B82F6" />
        <stop offset="100%" stopColor="#06B6D4" />
      </linearGradient>
    </defs>
    <path
      d="M32 4L8 14v16c0 15.2 10.2 26.8 24 30 13.8-3.2 24-14.8 24-30V14L32 4z"
      fill="url(#csLogoGrad)"
    />
    <path
      d="M32 10L14 17.5V30c0 11.4 7.5 20.5 18 23.6 10.5-3.1 18-12.2 18-23.6V17.5L32 10z"
      fill="#07111F"
    />
    <path
      d="M23 32.5l6 6 12-13"
      stroke="#22C55E"
      strokeWidth="4.5"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
);

/**
 * Lightweight SVG + CSS animated cybersecurity shield illustration.
 * Uses pure CSS keyframes that automatically pause under prefers-reduced-motion.
 */
export const InteractiveHeroShield: React.FC = () => {
  const floatingIcons = [
    {
      icon: Mail,
      className: 'top-6 left-2 sm:left-0 text-blue-600 dark:text-blue-400 cs-anim-float-1',
    },
    {
      icon: Link2,
      className: 'top-10 right-2 sm:right-0 text-cyan-700 dark:text-cyan-400 cs-anim-float-2',
    },
    {
      icon: QrCode,
      className: 'bottom-10 left-2 sm:left-0 text-emerald-700 dark:text-emerald-400 cs-anim-float-3',
    },
    {
      icon: Lock,
      className: 'bottom-6 right-2 sm:right-0 text-sky-700 dark:text-sky-400 cs-anim-float-4',
    },
  ];

  return (
    <div
      className="relative mx-auto flex h-[290px] w-full max-w-[340px] items-center justify-center sm:h-[340px] sm:max-w-[380px]"
      aria-hidden="true"
    >
      {/* Subtle radial cyan glow */}
      <div className="pointer-events-none absolute h-56 w-56 rounded-full bg-cyan-500/15 blur-3xl sm:h-64 sm:w-64" />

      {/* Outer slowly orbiting dashed SVG ring */}
      <svg
        viewBox="0 0 320 320"
        className="cs-anim-orbit pointer-events-none absolute h-[268px] w-[268px] sm:h-[316px] sm:w-[316px]"
        fill="none"
      >
        <circle
          cx="160"
          cy="160"
          r="152"
          stroke="currentColor"
          className="text-cs-cyan/20"
          strokeWidth="1"
          strokeDasharray="6 10"
        />
        <circle
          cx="160"
          cy="8"
          r="3.5"
          fill="#06B6D4"
          fillOpacity="0.85"
        />
        <circle
          cx="312"
          cy="160"
          r="2.5"
          fill="#3B82F6"
          fillOpacity="0.7"
        />
      </svg>

      {/* Inner reverse-orbiting arc SVG ring */}
      <svg
        viewBox="0 0 260 260"
        className="cs-anim-orbit-rev pointer-events-none absolute h-[212px] w-[212px] sm:h-[248px] sm:w-[248px]"
        fill="none"
      >
        <circle
          cx="130"
          cy="130"
          r="122"
          stroke="currentColor"
          className="text-cs-accent/20"
          strokeWidth="1.25"
        />
        <path
          d="M 130 8 A 122 122 0 0 1 252 130"
          stroke="#3B82F6"
          strokeWidth="2"
          strokeLinecap="round"
          strokeOpacity="0.55"
        />
        <path
          d="M 130 252 A 122 122 0 0 1 8 130"
          stroke="#22C55E"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeOpacity="0.45"
        />
        <circle cx="130" cy="252" r="3" fill="#22C55E" fillOpacity="0.75" />
      </svg>

      {/* Center Shield Pedestal */}
      <div className="relative z-10 flex h-36 w-36 items-center justify-center overflow-hidden rounded-[2rem] border border-cs-cyan/30 bg-gradient-to-b from-cs-card to-cs-bg-secondary shadow-glow transition-transform duration-300 hover:scale-[1.03] sm:h-44 sm:w-44">
        {/* Subtle vertical scanning light sweep */}
        <div className="cs-anim-scanline pointer-events-none absolute inset-x-0 top-1/2 h-10 bg-gradient-to-b from-transparent via-cyan-400/20 to-transparent" />
        <div className="relative z-10 drop-shadow-[0_6px_18px_rgba(6,182,212,0.28)]">
          <CyberShieldLogo size={88} />
        </div>
      </div>

      {/* Minimal icon-only floating nodes */}
      {floatingIcons.map(({ icon: Icon, className }, idx) => (
        <div
          key={idx}
          className={`cs-card absolute z-20 flex h-10 w-10 items-center justify-center rounded-xl backdrop-blur-sm sm:h-11 sm:w-11 ${className}`}
        >
          <Icon className="h-4 w-4 sm:h-5 sm:w-5" strokeWidth={1.9} />
        </div>
      ))}
    </div>
  );
};
