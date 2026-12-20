import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  Accessibility,
  BookOpen,
  ChevronDown,
  Gamepad2,
  Globe,
  HelpCircle,
  Menu,
  Moon,
  PhoneCall,
  Shield,
  Sun,
  X,
} from 'lucide-react';
import { CyberShieldLogo } from './CyberShieldLogo';
import { useApp } from '../contexts/AppContext';

export const Navbar: React.FC = () => {
  const { t } = useTranslation();
  const { theme, toggleTheme, familyMode, toggleFamilyMode, language, setLanguage } = useApp();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [learnOpen, setLearnOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const isLearnActive = ['/learn', '/simulator', '/quiz'].some((p) =>
    location.pathname.startsWith(p),
  );

  const learnSubItems = [
    {
      to: '/learn',
      label: t('nav.awarenessGuides'),
      desc: t('nav.awarenessGuidesDesc'),
      icon: BookOpen,
      iconColor: 'text-cs-cyan',
    },
    {
      to: '/simulator',
      label: t('nav.simulator'),
      desc: t('nav.simulatorDesc'),
      icon: Gamepad2,
      iconColor: 'text-cs-accent',
    },
    {
      to: '/quiz',
      label: t('nav.cyberQuiz'),
      desc: t('nav.cyberQuizDesc'),
      icon: HelpCircle,
      iconColor: 'text-cs-success',
    },
  ];

  // Close menus on route change
  useEffect(() => {
    setLearnOpen(false);
    setMenuOpen(false);
  }, [location.pathname, location.search]);

  // Close Learn dropdown on outside click or Escape key
  useEffect(() => {
    if (!learnOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setLearnOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setLearnOpen(false);
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [learnOpen]);

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `relative whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-colors duration-150 ${
      isActive
        ? 'bg-cs-accent/10 text-cs-accent font-semibold after:absolute after:bottom-0 after:left-2.5 after:right-2.5 after:h-0.5 after:rounded-full after:bg-cs-cyan'
        : 'text-cs-muted hover:bg-cs-bg-secondary hover:text-cs-text'
    }`;

  return (
    <header className="cs-nav-backdrop sticky top-0 z-40 border-b border-cs-border backdrop-blur-md">
      {familyMode && (
        <div className="bg-cs-accent px-4 py-1.5 text-center text-xs font-semibold text-white">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-center gap-3">
            <span>
              {t('family.bannerTitle')} — {t('family.bannerSubtitle')}
            </span>
            <button
              type="button"
              onClick={toggleFamilyMode}
              className="rounded-md bg-white/20 px-2.5 py-0.5 underline hover:bg-white/30"
            >
              {t('family.exit')}
            </button>
          </div>
        </div>
      )}

      <div className="mx-auto flex max-w-7xl items-center justify-between gap-2 px-4 py-2.5 sm:px-6">
        {/* Brand */}
        <Link
          to="/"
          className="flex shrink-0 items-center gap-2 text-cs-text focus-visible:rounded-lg"
          onClick={() => setMenuOpen(false)}
        >
          <CyberShieldLogo size={32} />
          <span className="whitespace-nowrap font-heading text-lg font-extrabold tracking-tight">
            Cyber<span className="text-cs-cyan">Shield</span>
          </span>
        </Link>

        {/* Desktop Navigation (single-line, zero overlap; collapses below xl for KN/HI safety) */}
        <nav
          className="hidden items-center gap-0.5 xl:flex"
          aria-label="Primary navigation"
        >
          <NavLink to="/" end className={navLinkClass}>
            {t('nav.home')}
          </NavLink>
          <NavLink to="/scan" className={navLinkClass}>
            {t('nav.scan')}
          </NavLink>

          {familyMode ? (
            <NavLink to="/learn" className={navLinkClass}>
              {t('nav.learn')}
            </NavLink>
          ) : (
            <div ref={dropdownRef} className="relative">
              <button
                type="button"
                aria-haspopup="menu"
                aria-expanded={learnOpen}
                onClick={() => setLearnOpen((v) => !v)}
                onKeyDown={(e) => {
                  if (e.key === 'ArrowDown' && !learnOpen) {
                    e.preventDefault();
                    setLearnOpen(true);
                  }
                }}
                className={`relative inline-flex items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-colors duration-150 ${
                  isLearnActive
                    ? 'bg-cs-accent/10 text-cs-accent font-semibold after:absolute after:bottom-0 after:left-2.5 after:right-2.5 after:h-0.5 after:rounded-full after:bg-cs-cyan'
                    : 'text-cs-muted hover:bg-cs-bg-secondary hover:text-cs-text'
                }`}
              >
                <span>{t('nav.learn')}</span>
                <ChevronDown
                  className={`h-3.5 w-3.5 shrink-0 transition-transform duration-150 ${
                    learnOpen ? 'rotate-180' : ''
                  }`}
                />
              </button>

              {learnOpen && (
                <div
                  role="menu"
                  aria-label={t('nav.learn')}
                  className="cs-card absolute left-0 top-full z-50 mt-2 w-72 overflow-hidden p-1.5 shadow-xl"
                >
                  {learnSubItems.map((item) => {
                    const Icon = item.icon;
                    const active = location.pathname.startsWith(item.to);
                    return (
                      <Link
                        key={item.to}
                        to={item.to}
                        role="menuitem"
                        onClick={() => setLearnOpen(false)}
                        className={`flex items-start gap-3 rounded-xl px-3 py-2.5 transition-colors ${
                          active
                            ? 'bg-cs-accent/15 text-cs-text'
                            : 'text-cs-text hover:bg-cs-bg-secondary'
                        }`}
                      >
                        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cs-border bg-cs-bg-secondary">
                          <Icon className={`h-4 w-4 ${item.iconColor}`} />
                        </span>
                        <span className="min-w-0">
                          <span className="block text-sm font-semibold leading-snug text-cs-text">
                            {item.label}
                          </span>
                          <span className="block text-xs leading-snug text-cs-muted">
                            {item.desc}
                          </span>
                        </span>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {!familyMode && (
            <NavLink to="/dashboard" className={navLinkClass}>
              {t('nav.dashboard')}
            </NavLink>
          )}
          <NavLink to="/emergency" className={navLinkClass}>
            {t('nav.emergency')}
          </NavLink>
          {!familyMode && (
            <NavLink to="/about" className={navLinkClass}>
              {t('nav.about')}
            </NavLink>
          )}
        </nav>

        {/* Right-side Controls */}
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
          {/* Language Selector */}
          <label className="relative inline-flex items-center">
            <Globe className="pointer-events-none absolute left-2 h-3.5 w-3.5 text-cs-muted" />
            <select
              aria-label="Select language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as 'en' | 'kn' | 'hi')}
              className="h-8 rounded-lg border border-cs-border bg-cs-bg-secondary pl-7 pr-1.5 text-xs font-semibold text-cs-text transition hover:border-cs-cyan/40 focus:border-cs-accent focus:outline-none"
            >
              <option value="en">EN</option>
              <option value="kn">ಕನ್ನಡ</option>
              <option value="hi">हिंदी</option>
            </select>
          </label>

          {/* Family Mode Toggle */}
          <button
            type="button"
            onClick={toggleFamilyMode}
            aria-pressed={familyMode}
            title={t('nav.familyMode')}
            className={`hidden h-8 items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 text-xs font-semibold transition sm:inline-flex ${
              familyMode
                ? 'border-cs-cyan bg-cs-cyan/15 text-cs-cyan'
                : 'border-cs-border bg-cs-bg-secondary text-cs-muted hover:border-cs-cyan/40 hover:text-cs-text'
            }`}
          >
            <Accessibility className="h-3.5 w-3.5 shrink-0" />
            <span className="hidden md:inline">{t('nav.familyModeShort')}</span>
          </button>

          {/* Dark / Light Mode Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            title={theme === 'dark' ? 'Light mode' : 'Dark mode'}
            className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-cs-border bg-cs-bg-secondary text-cs-text transition hover:border-cs-cyan/40 hover:bg-cs-card-hover"
          >
            {theme === 'dark' ? (
              <Sun className="h-4 w-4 text-cs-warning" />
            ) : (
              <Moon className="h-4 w-4 text-cs-accent" />
            )}
          </button>

          {/* Scan Now CTA */}
          <Link
            to="/scan"
            className="cs-btn-primary hidden h-8 px-3.5 py-0 text-xs sm:inline-flex"
          >
            <Shield className="h-3.5 w-3.5 shrink-0" />
            <span>{t('nav.scanNow')}</span>
          </Link>

          {/* Mobile / Tablet Menu Button */}
          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            aria-label="Toggle navigation menu"
            aria-expanded={menuOpen}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cs-border bg-cs-bg-secondary text-cs-text transition hover:border-cs-cyan/40 xl:hidden"
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile / Tablet Drawer */}
      {menuOpen && (
        <div className="border-t border-cs-border bg-cs-bg-secondary px-4 py-4 xl:hidden">
          <nav className="grid gap-1.5 sm:grid-cols-2" aria-label="Mobile navigation">
            <NavLink
              to="/"
              end
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                  isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                }`
              }
            >
              {t('nav.home')}
            </NavLink>
            <NavLink
              to="/scan"
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                  isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                }`
              }
            >
              {t('nav.scan')}
            </NavLink>

            {familyMode ? (
              <NavLink
                to="/learn"
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                    isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                  }`
                }
              >
                {t('nav.learn')}
              </NavLink>
            ) : (
              <div className="sm:col-span-2 rounded-xl border border-cs-border bg-cs-card/60 p-2">
                <p className="px-2 pb-1.5 pt-0.5 text-[11px] font-bold uppercase tracking-wider text-cs-muted">
                  {t('nav.learn')}
                </p>
                <div className="grid gap-1 sm:grid-cols-3">
                  {learnSubItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        onClick={() => setMenuOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold ${
                            isActive
                              ? 'bg-cs-accent text-white'
                              : 'text-cs-text hover:bg-cs-bg-secondary'
                          }`
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{item.label}</span>
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            )}

            {!familyMode && (
              <NavLink
                to="/dashboard"
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                    isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                  }`
                }
              >
                {t('nav.dashboard')}
              </NavLink>
            )}
            <NavLink
              to="/emergency"
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) =>
                `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                  isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                }`
              }
            >
              {t('nav.emergency')}
            </NavLink>
            {!familyMode && (
              <NavLink
                to="/about"
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) =>
                  `rounded-xl px-4 py-2.5 text-sm font-semibold ${
                    isActive ? 'bg-cs-accent text-white' : 'text-cs-text hover:bg-cs-card'
                  }`
                }
              >
                {t('nav.about')}
              </NavLink>
            )}
          </nav>

          <div className="mt-4 flex flex-wrap gap-2 border-t border-cs-border pt-3">
            <Link
              to="/scan"
              onClick={() => setMenuOpen(false)}
              className="cs-btn-primary flex-1 text-xs sm:hidden"
            >
              <Shield className="h-4 w-4" />
              {t('nav.scanNow')}
            </Link>
            <button
              type="button"
              onClick={toggleFamilyMode}
              className="cs-btn-secondary flex-1 text-xs"
            >
              <Accessibility className="h-4 w-4" />
              {t('nav.familyMode')}
            </button>
            <a href="tel:1930" className="cs-btn-danger flex-1 text-xs">
              <PhoneCall className="h-4 w-4" />
              1930
            </a>
          </div>
        </div>
      )}
    </header>
  );
};
