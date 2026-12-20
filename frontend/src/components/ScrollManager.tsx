import { useEffect, useRef } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';
import { speechService } from '../services/speechService';

/**
 * Global scroll position manager for CyberShield.
 *
 * - Browser Back / Forward (POP): preserves native scroll restoration.
 * - Hash links (e.g. /about#privacy): scrolls to the target section cleanly
 *   with sticky-navbar clearance (configured via CSS `scroll-padding-top`).
 * - New route navigations (PUSH / REPLACE to a different pathname): resets
 *   scroll position to the top instantly, overriding CSS `scroll-behavior: smooth`
 *   so there is zero animation or flickering.
 * - Language/theme/Family Mode toggles, form interactions, and same-page
 *   query-param filters (e.g. Scan Centre tabs) never reset scroll position.
 */
export const ScrollManager: React.FC = () => {
  const { pathname, hash } = useLocation();
  const navigationType = useNavigationType();
  const prevPathnameRef = useRef<string>(pathname);
  const isFirstRenderRef = useRef<boolean>(true);

  useEffect(() => {
    if (typeof window !== 'undefined' && 'scrollRestoration' in window.history) {
      window.history.scrollRestoration = 'auto';
    }
  }, []);

  useEffect(() => {
    const prevPathname = prevPathnameRef.current;
    prevPathnameRef.current = pathname;

    // On initial hard load with a hash, jump to the anchor once mounted
    if (isFirstRenderRef.current) {
      isFirstRenderRef.current = false;
      if (hash) {
        const targetId = hash.slice(1);
        window.requestAnimationFrame(() => {
          const el = document.getElementById(targetId);
          if (el) el.scrollIntoView({ behavior: 'auto', block: 'start' });
        });
      }
      return;
    }

    // Stop any active text-to-speech playback cleanly when leaving a page
    if (pathname !== prevPathname) {
      speechService.stop();
    }

    // Preserve browser Back / Forward scroll position
    if (navigationType === 'POP') {
      return;
    }

    // Preserve intentional in-page or cross-page hash/anchor links
    if (hash) {
      const targetId = hash.slice(1);
      window.requestAnimationFrame(() => {
        const el = document.getElementById(targetId);
        if (el) {
          el.scrollIntoView({ behavior: 'auto', block: 'start' });
        }
      });
      return;
    }

    // Only reset scroll when navigating to a genuinely different page
    if (pathname !== prevPathname) {
      window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
      // Fallback for older browsers that ignore behavior: 'instant'
      document.documentElement.scrollTop = 0;
      document.body.scrollTop = 0;
    }
  }, [pathname, hash, navigationType]);

  return null;
};
