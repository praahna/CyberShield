import React, { useRef } from 'react';
import {
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from 'framer-motion';

/** Editorial masked line reveal for headings — readable immediately and silky on scroll. */
export const EditorialMaskedReveal: React.FC<{
  children: React.ReactNode;
  className?: string;
  delay?: number;
  immediate?: boolean;
}> = ({ children, className = '', delay = 0, immediate = false }) => {
  const prefersReduced = Boolean(useReducedMotion());

  if (prefersReduced) {
    return <div className={className}>{children}</div>;
  }

  return (
    <div className={`overflow-hidden ${className}`}>
      {immediate ? (
        <motion.div
          initial={{ y: '38%', opacity: 0.2 }}
          animate={{ y: '0%', opacity: 1 }}
          transition={{ duration: 0.65, delay, ease: [0.16, 1, 0.3, 1] }}
        >
          {children}
        </motion.div>
      ) : (
        <motion.div
          initial={{ y: '105%', opacity: 0 }}
          whileInView={{ y: '0%', opacity: 1 }}
          viewport={{ once: false, amount: 0.28 }}
          transition={{ duration: 0.62, delay, ease: [0.16, 1, 0.3, 1] }}
        >
          {children}
        </motion.div>
      )}
    </div>
  );
};

/** Architectural hairline rule drawing left-to-right linked to scroll position. */
export const EditorialRule: React.FC<{ className?: string }> = ({ className = '' }) => {
  const ref = useRef<HTMLDivElement>(null);
  const prefersReduced = Boolean(useReducedMotion());
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start 95%', 'end 60%'],
  });
  const scaleX = useSpring(scrollYProgress, { stiffness: 150, damping: 28 });

  return (
    <div ref={ref} aria-hidden="true" className={`relative h-px w-full overflow-hidden bg-cs-border/60 ${className}`}>
      <motion.div
        style={{ scaleX: prefersReduced ? 1 : scaleX, originX: 0 }}
        className="h-full w-full bg-gradient-to-r from-cyan-500/80 via-blue-500/65 to-emerald-500/55"
      />
    </div>
  );
};

/** Continuous flowing vertical digital connection spine down the left edge of About. */
export const EditorialStorySpine: React.FC<{ progress: MotionValue<number> }> = ({ progress }) => {
  const prefersReduced = Boolean(useReducedMotion());
  const dotTop = useTransform(progress, [0, 1], ['0%', '100%']);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none absolute bottom-10 left-2.5 top-2 z-0 w-[2px] sm:left-3 md:left-0"
    >
      {/* Subtle architectural base line */}
      <div className="h-full w-full rounded-full bg-cs-border/45" />
      {/* Scroll-driven illuminated fill */}
      <motion.div
        style={{ scaleY: prefersReduced ? 1 : progress, originY: 0 }}
        className="absolute inset-0 h-full w-full rounded-full bg-gradient-to-b from-cyan-400 via-blue-500 to-emerald-400 shadow-[0_0_10px_rgba(6,182,212,0.55)]"
      />
      {/* Travelling luminous node tracking reading position */}
      {!prefersReduced && (
        <motion.span
          style={{ top: dotTop }}
          className="absolute -left-[4px] h-[10px] w-[10px] -translate-y-1/2 rounded-full border-2 border-cs-bg bg-cyan-400 shadow-[0_0_12px_rgba(6,182,212,0.9)]"
        />
      )}
    </div>
  );
};

/** Node marker aligned dead-center on the story spine for each editorial chapter. */
export const SpineChapterNode: React.FC<{ label?: string }> = ({ label }) => (
  <span
    aria-hidden="true"
    className="pointer-events-none absolute -left-[36px] top-3 hidden h-2.5 w-2.5 items-center justify-center rounded-full border border-cyan-400/75 bg-cs-bg md:flex"
  >
    <span className="h-1 w-1 rounded-full bg-cyan-400" />
    {label && <span className="sr-only">{label}</span>}
  </span>
);

/** Layered parallax block with optional chapter watermark index & vertical accent bar draw. */
export const EditorialParallaxSection: React.FC<{
  id?: string;
  chapterIndex?: string;
  accentBar?: boolean;
  direction?: 'up' | 'left' | 'right';
  className?: string;
  children: React.ReactNode;
}> = ({ id, chapterIndex, accentBar = false, direction = 'up', className = '', children }) => {
  const ref = useRef<HTMLElement>(null);
  const prefersReduced = Boolean(useReducedMotion());

  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start 92%', 'end 20%'],
  });
  const smooth = useSpring(scrollYProgress, { stiffness: 130, damping: 26, mass: 0.3 });

  const watermarkY = useTransform(smooth, [0, 1], prefersReduced ? [0, 0] : [18, -22]);
  const barScaleY = useTransform(smooth, [0, 0.45], prefersReduced ? [1, 1] : [0, 1]);

  const initialOffset =
    direction === 'left' ? { x: -22, y: 14 } : direction === 'right' ? { x: 22, y: 14 } : { x: 0, y: 24 };

  return (
    <motion.section
      ref={ref}
      id={id}
      initial={prefersReduced ? { opacity: 1, x: 0, y: 0 } : { opacity: 0, ...initialOffset }}
      whileInView={{ opacity: 1, x: 0, y: 0 }}
      viewport={{ once: false, amount: 0.16 }}
      transition={{ duration: prefersReduced ? 0 : 0.62, ease: [0.16, 1, 0.3, 1] }}
      className="relative"
    >
      <SpineChapterNode label={chapterIndex} />

      <div className={`relative ${className}`}>
        {chapterIndex && (
          <motion.span
            aria-hidden="true"
            style={{ y: watermarkY }}
            className="cs-about-chapter-num pointer-events-none absolute -top-5 right-3 select-none font-heading text-6xl font-extrabold leading-none opacity-55 sm:text-7xl"
          >
            {chapterIndex}
          </motion.span>
        )}

        {accentBar && (
          <motion.div
            aria-hidden="true"
            style={{ scaleY: prefersReduced ? 1 : barScaleY, originY: 0 }}
            className="pointer-events-none absolute bottom-0 left-0 top-0 w-1 rounded-l-2xl bg-gradient-to-b from-cyan-400 via-blue-500 to-emerald-400"
          />
        )}

        {children}
      </div>
    </motion.section>
  );
};

/** Subtle alternating vertical drift wrapper for capability grid cards. */
export const AlternatingParallaxItem: React.FC<{
  index: number;
  className?: string;
  children: React.ReactNode;
}> = ({ index, className = '', children }) => {
  const prefersReduced = Boolean(useReducedMotion());
  const fromLeft = index % 2 === 0;

  return (
    <motion.div
      initial={
        prefersReduced
          ? { opacity: 1, y: 0, x: 0 }
          : { opacity: 0, y: fromLeft ? 20 : 30, x: fromLeft ? -10 : 10 }
      }
      whileInView={{ opacity: 1, y: 0, x: 0 }}
      viewport={{ once: false, amount: 0.18 }}
      transition={{
        duration: prefersReduced ? 0 : 0.5,
        delay: prefersReduced ? 0 : (index % 4) * 0.06,
        ease: [0.16, 1, 0.3, 1],
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
};
