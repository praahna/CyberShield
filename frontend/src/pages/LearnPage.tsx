import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  Gamepad2,
  Globe,
  HelpCircle,
  KeyRound,
  Lock,
  MessageSquareWarning,
  QrCode,
  Search,
  Shield,
  ShieldAlert,
  ShoppingBag,
  Smartphone,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { localizeArticle } from '../utils/i18nContent';
import type { Article } from '../types';
import { SpeakButton } from '../components/SpeakButton';

function getCategoryIcon(cat: string): React.ComponentType<{ className?: string }> {
  const k = cat.toLowerCase();
  if (k.includes('digital arrest')) return ShieldAlert;
  if (k.includes('phish')) return MessageSquareWarning;
  if (k.includes('app') || k.includes('apk')) return Smartphone;
  if (k.includes('password')) return KeyRound;
  if (k.includes('otp')) return Lock;
  if (k.includes('social')) return Users;
  if (k.includes('shopping')) return ShoppingBag;
  if (k.includes('upi') || k.includes('qr')) return QrCode;
  if (k.includes('identity')) return UserCheck;
  if (k.includes('job')) return Briefcase;
  if (k.includes('browsing')) return Globe;
  if (k.includes('privacy')) return Shield;
  return BookOpen;
}

function getRelatedScannerTab(cat: string): string {
  const k = cat.toLowerCase();
  if (k.includes('digital arrest')) return 'digital-arrest';
  if (k.includes('app') || k.includes('apk')) return 'app';
  if (k.includes('upi') || k.includes('qr')) return 'qr';
  if (k.includes('browsing') || k.includes('shopping')) return 'url';
  return 'message';
}

function estimateReadingMinutes(art: Article): number {
  const chunks = [
    art.title,
    art.summary,
    art.example,
    ...(art.warning_signs || []),
    ...(art.prevention || []),
    ...(art.if_affected || []),
  ];
  const words = chunks.join(' ').trim().split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 160));
}

export const LearnPage: React.FC = () => {
  const { t } = useTranslation();
  const { language } = useApp();
  const [searchParams] = useSearchParams();
  const [articles, setArticles] = useState<Article[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [activeCat, setActiveCat] = useState(() => searchParams.get('category') || 'all');
  const [search, setSearch] = useState('');
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    api
      .getAwareness({ category: activeCat, q: search.trim() || undefined })
      .then((res) => {
        if (!mounted) return;
        setArticles(res.articles);
        setCategories(res.categories);
        setError(null);
      })
      .catch((err) => mounted && setError(extractErrorMessage(err)))
      .finally(() => mounted && setLoading(false));
    return () => {
      mounted = false;
    };
  }, [activeCat, search]);

  const getCatLabel = (cat: string) => {
    const match = articles.find((a) => a.category === cat);
    if (!match) return cat;
    return localizeArticle(match, language).category;
  };

  const resetFilters = () => {
    setActiveCat('all');
    setSearch('');
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
      {/* Page Header */}
      <div className="space-y-1.5">
        <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
          <BookOpen className="h-8 w-8 shrink-0 text-cs-cyan" /> {t('learn.title')}
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-cs-muted">{t('learn.subtitle')}</p>
      </div>

      {/* Search + Icon Category Filters */}
      <div className="cs-card space-y-4 p-4 sm:p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-cs-muted" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('learn.searchPlaceholder')}
              aria-label={t('learn.searchPlaceholder')}
              className="cs-input py-2.5 pl-10 pr-10 text-sm"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch('')}
                aria-label={t('common.clear')}
                className="absolute right-3 top-3 rounded text-cs-muted hover:text-cs-text"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>
          {(activeCat !== 'all' || search.trim()) && (
            <button
              type="button"
              onClick={resetFilters}
              className="cs-btn-secondary py-2.5 text-xs sm:shrink-0"
            >
              {t('learn.resetFilters')}
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setActiveCat('all')}
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
              activeCat === 'all'
                ? 'bg-cs-accent text-white shadow-sm'
                : 'border border-cs-border bg-cs-bg-secondary text-cs-muted hover:border-cs-cyan/40 hover:text-cs-text'
            }`}
          >
            <BookOpen className="h-3.5 w-3.5 shrink-0" />
            <span>{t('learn.all', { count: articles.length })}</span>
          </button>
          {categories.map((cat) => {
            const CatIcon = getCategoryIcon(cat);
            const active = activeCat === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCat(cat)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  active
                    ? 'bg-cs-accent text-white shadow-sm'
                    : 'border border-cs-border bg-cs-bg-secondary text-cs-muted hover:border-cs-cyan/40 hover:text-cs-text'
                }`}
              >
                <CatIcon className="h-3.5 w-3.5 shrink-0" />
                <span>{getCatLabel(cat)}</span>
              </button>
            );
          })}
        </div>

        {!loading && (
          <p className="text-xs font-medium text-cs-muted">
            {t('learn.resultsCount', { count: articles.length })}
          </p>
        )}
      </div>

      {error && (
        <p className="rounded-xl border border-cs-danger/40 bg-cs-danger/10 p-4 text-sm text-cs-danger">
          {error}
        </p>
      )}

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="cs-card h-36 animate-pulse p-6" />
          ))}
        </div>
      ) : articles.length === 0 ? (
        <div className="cs-card space-y-3 p-10 text-center">
          <BookOpen className="mx-auto h-10 w-10 text-cs-muted" />
          <p className="text-sm text-cs-muted">{t('learn.empty')}</p>
          <button type="button" onClick={resetFilters} className="cs-btn-secondary mx-auto text-xs">
            {t('learn.resetFilters')}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {articles.map((rawArt) => {
            const art = localizeArticle(rawArt, language);
            const open = expandedId === art.id;
            const CatIcon = getCategoryIcon(rawArt.category);
            const mins = estimateReadingMinutes(art);
            const scannerTab = getRelatedScannerTab(rawArt.category);
            const spokenText = [
              art.title,
              art.summary,
              art.warning_signs?.length ? `${t('learn.spokenWarningIntro')} ${art.warning_signs.slice(0, 3).join('. ')}.` : '',
              art.prevention?.length ? `${t('learn.spokenPreventionIntro')} ${art.prevention.join('. ')}.` : '',
            ]
              .filter(Boolean)
              .join(' ');

            return (
              <article key={art.id} className="cs-card overflow-hidden">
                <button
                  type="button"
                  aria-expanded={open}
                  onClick={() => setExpandedId(open ? null : art.id)}
                  className="flex w-full items-start justify-between gap-4 p-5 text-left transition hover:bg-cs-card-hover sm:p-6"
                >
                  <div className="flex min-w-0 flex-1 items-start gap-3.5">
                    <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-cs-accent/10 text-cs-cyan">
                      <CatIcon className="h-5 w-5" />
                    </div>
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1 rounded-full bg-cs-accent/10 px-2.5 py-0.5 text-[11px] font-bold text-cs-cyan">
                          {art.category}
                        </span>
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-cs-muted">
                          <Clock className="h-3 w-3" />
                          {t('learn.readTime', { mins })}
                        </span>
                      </div>
                      <h2 className="font-heading text-lg font-bold leading-snug text-cs-text">
                        {art.title}
                      </h2>
                      <p className="text-sm leading-relaxed text-cs-muted">{art.summary}</p>
                    </div>
                  </div>
                  <div className="shrink-0 pt-1 text-cs-muted">
                    {open ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
                  </div>
                </button>

                {open && (
                  <div className="space-y-5 border-t border-cs-border bg-cs-bg-secondary/50 p-5 text-sm sm:p-6">
                    <SpeakButton text={spokenText} label={t('learn.listenSummary')} />

                    <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-4">
                      <h3 className="flex items-center gap-1.5 font-heading text-xs font-bold uppercase tracking-wider text-cs-warning">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        {t('learn.fictionalExample')}
                      </h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-cs-text">{art.example}</p>
                    </div>

                    <div className="grid gap-4 md:grid-cols-3">
                      <div className="rounded-xl border border-cs-border bg-cs-card p-4">
                        <h3 className="mb-2.5 flex items-center gap-1.5 font-heading text-sm font-bold text-cs-danger">
                          <ShieldAlert className="h-4 w-4 shrink-0" />
                          {t('learn.warningSigns')}
                        </h3>
                        <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-cs-muted">
                          {(art.warning_signs || []).map((w, i) => (
                            <li key={i}>{w}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="rounded-xl border border-cs-border bg-cs-card p-4">
                        <h3 className="mb-2.5 flex items-center gap-1.5 font-heading text-sm font-bold text-cs-success">
                          <CheckCircle2 className="h-4 w-4 shrink-0" />
                          {t('learn.prevention')}
                        </h3>
                        <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-cs-muted">
                          {(art.prevention || []).map((p, i) => (
                            <li key={i}>{p}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="rounded-xl border border-cs-border bg-cs-card p-4">
                        <h3 className="mb-2.5 flex items-center gap-1.5 font-heading text-sm font-bold text-cs-cyan">
                          <Shield className="h-4 w-4 shrink-0" />
                          {t('learn.ifAffected')}
                        </h3>
                        <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-cs-muted">
                          {(art.if_affected || []).map((a, i) => (
                            <li key={i}>{a}</li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {/* Related Scanners & Learning Activities */}
                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-cs-border pt-4">
                      <div className="flex flex-wrap gap-2">
                        <Link to={`/scan?tab=${scannerTab}`} className="cs-btn-primary py-1.5 text-xs">
                          <Shield className="h-3.5 w-3.5" /> {t('learn.tryRelatedScanner')}
                        </Link>
                        <Link to="/simulator" className="cs-btn-secondary py-1.5 text-xs">
                          <Gamepad2 className="h-3.5 w-3.5" /> {t('nav.simulator')}
                        </Link>
                        <Link to="/quiz" className="cs-btn-secondary py-1.5 text-xs">
                          <HelpCircle className="h-3.5 w-3.5" /> {t('nav.cyberQuiz')}
                        </Link>
                      </div>
                      {art.source_url && (
                        <a
                          href={art.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs font-semibold text-cs-cyan hover:underline"
                        >
                          {t('learn.officialResource')} <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      )}
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}

      {/* Bottom Learning CTA */}
      <div className="cs-card flex flex-col justify-between gap-4 bg-gradient-to-r from-blue-500/10 via-cs-card to-emerald-500/10 p-6 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <h2 className="font-heading text-lg font-bold text-cs-text">{t('learn.nextStepTitle')}</h2>
          <p className="text-xs text-cs-muted">{t('learn.nextStepDesc')}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/simulator" className="cs-btn-primary py-2 text-xs">
            {t('home.simCtaBtn')} <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link to="/quiz" className="cs-btn-secondary py-2 text-xs">
            {t('home.quizCtaBtn')} <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
};
