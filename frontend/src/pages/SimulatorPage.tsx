import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  CheckCircle2,
  Gamepad2,
  HelpCircle,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  UserRound,
  XCircle,
} from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { getBadgeKey, localizeScenario } from '../utils/i18nContent';
import type { ScamScenario } from '../types';

export const SimulatorPage: React.FC = () => {
  const { t } = useTranslation();
  const { language } = useApp();
  const [difficulty, setDifficulty] = useState('all');
  const [scenarios, setScenarios] = useState<ScamScenario[]>([]);
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const [correctCount, setCorrectCount] = useState(0);
  const [missedCategories, setMissedCategories] = useState<string[]>([]);
  const [finished, setFinished] = useState(false);
  const [badgeKey, setBadgeKey] = useState<'guardian' | 'spotter' | 'learner' | 'starter' | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const scenarioTopRef = useRef<HTMLDivElement>(null);

  const scrollToScenarioTop = () => {
    window.requestAnimationFrame(() => {
      if (scenarioTopRef.current) {
        scenarioTopRef.current.scrollIntoView({ behavior: 'instant' as ScrollBehavior, block: 'start' });
      } else {
        window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
      }
    });
  };

  const loadScenarios = (diff: string) => {
    setLoading(true);
    setError(null);
    api
      .getSimulator({ difficulty: diff })
      .then((res) => {
        setScenarios(res.scenarios);
        setIndex(0);
        setSelected(null);
        setCorrectCount(0);
        setMissedCategories([]);
        setFinished(false);
        setBadgeKey(null);
      })
      .catch((err) => setError(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadScenarios(difficulty);
  }, [difficulty]);

  const currentRaw = scenarios[index];
  const current = currentRaw ? localizeScenario(currentRaw, language) : undefined;

  const handleChoose = (optIdx: number) => {
    if (selected !== null || !currentRaw) return;
    setSelected(optIdx);
    if (optIdx === currentRaw.correct_answer) {
      setCorrectCount((c) => c + 1);
    } else if (currentRaw.category) {
      setMissedCategories((prev) =>
        prev.includes(currentRaw.category) ? prev : [...prev, currentRaw.category],
      );
    }
  };

  const handleNext = async () => {
    if (index + 1 < scenarios.length) {
      setIndex((i) => i + 1);
      setSelected(null);
      scrollToScenarioTop();
    } else {
      setFinished(true);
      scrollToScenarioTop();
      try {
        const res = await api.submitSimulatorResult(correctCount, scenarios.length);
        setBadgeKey(getBadgeKey(res.badge));
      } catch {
        setBadgeKey(correctCount / Math.max(1, scenarios.length) >= 0.7 ? 'spotter' : 'starter');
      }
    }
  };

  const difficultyLabel = (d: string) => {
    if (d === 'beginner') return t('simulator.beginner');
    if (d === 'intermediate') return t('simulator.intermediate');
    if (d === 'advanced') return t('simulator.advanced');
    return d;
  };

  const difficultyBadgeCls = (d: string) => {
    if (d === 'beginner') return 'bg-emerald-500/15 text-cs-success border-emerald-500/30';
    if (d === 'intermediate') return 'bg-amber-500/15 text-cs-warning border-amber-500/30';
    return 'bg-red-500/15 text-cs-danger border-red-500/30';
  };

  const badgeLabel = t(`simulator.badges.${badgeKey || 'learner'}`);
  const accuracyPct = Math.round((correctCount / Math.max(1, scenarios.length)) * 100);

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1.5">
          <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
            <Gamepad2 className="h-8 w-8 shrink-0 text-cs-cyan" /> {t('simulator.title')}
          </h1>
          <p className="max-w-2xl text-sm leading-relaxed text-cs-muted">{t('simulator.subtitle')}</p>
        </div>

        <select
          aria-label={t('simulator.allLevels')}
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value)}
          className="rounded-xl border border-cs-border bg-cs-card px-3.5 py-2 text-xs font-semibold text-cs-text shadow-sm focus:border-cs-accent focus:outline-none"
        >
          <option value="all">{t('simulator.allLevels')}</option>
          <option value="beginner">{t('simulator.beginner')}</option>
          <option value="intermediate">{t('simulator.intermediate')}</option>
          <option value="advanced">{t('simulator.advanced')}</option>
        </select>
      </div>

      {error && (
        <p className="rounded-xl border border-cs-danger/40 bg-cs-danger/10 p-4 text-sm text-cs-danger">
          {error}
        </p>
      )}

      {loading ? (
        <div className="cs-card h-80 animate-pulse p-8" />
      ) : finished ? (
        <div ref={scenarioTopRef} className="cs-card scroll-mt-24 space-y-6 p-6 text-center sm:p-10">
          <Award className="mx-auto h-14 w-14 text-cs-warning" />
          <div className="space-y-1">
            <h2 className="font-heading text-3xl font-extrabold text-cs-text">
              {t('simulator.completeTitle')}
            </h2>
            <p className="text-base font-semibold text-cs-cyan">
              {t('simulator.badgeEarned', { badge: badgeLabel })}
            </p>
          </div>

          {/* Score & Accuracy KPIs */}
          <div className="mx-auto grid max-w-lg grid-cols-3 gap-3">
            <div className="rounded-xl border border-cs-border bg-cs-bg-secondary p-4">
              <p className="text-[11px] font-medium text-cs-muted">{t('simulator.scoreLabel')}</p>
              <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-cs-text">
                {correctCount * 10}
              </p>
            </div>
            <div className="rounded-xl border border-cs-border bg-cs-bg-secondary p-4">
              <p className="text-[11px] font-medium text-cs-muted">{t('simulator.accuracyLabel')}</p>
              <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-cs-cyan">
                {accuracyPct}%
              </p>
            </div>
            <div className="rounded-xl border border-cs-border bg-cs-bg-secondary p-4">
              <p className="text-[11px] font-medium text-cs-muted">{t('simulator.correctLabel')}</p>
              <p className="mt-1 font-heading text-2xl font-extrabold tabular-nums text-cs-success">
                {correctCount}/{scenarios.length}
              </p>
            </div>
          </div>

          {/* Areas Requiring Improvement */}
          <div className="mx-auto max-w-xl rounded-2xl border border-cs-border bg-cs-bg-secondary p-5 text-left">
            <h3 className="flex items-center gap-2 font-heading text-sm font-bold text-cs-text">
              {missedCategories.length > 0 ? (
                <AlertTriangle className="h-4 w-4 text-cs-warning" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-cs-success" />
              )}
              {t('simulator.areasToReview')}
            </h3>
            {missedCategories.length === 0 ? (
              <p className="mt-1.5 text-xs text-cs-success">{t('simulator.noAreasMissed')}</p>
            ) : (
              <div className="mt-3 flex flex-wrap gap-2">
                {missedCategories.map((cat) => (
                  <span
                    key={cat}
                    className="rounded-full border border-amber-500/35 bg-amber-500/10 px-3 py-1 text-xs font-semibold text-cs-warning"
                  >
                    {cat}
                  </span>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap justify-center gap-2.5">
            <button type="button" onClick={() => loadScenarios(difficulty)} className="cs-btn-primary">
              <RefreshCw className="h-4 w-4" /> {t('simulator.retry')}
            </button>
            <Link to="/learn" className="cs-btn-secondary">
              <BookOpen className="h-4 w-4" /> {t('nav.awarenessGuides')}
            </Link>
            <Link to="/quiz" className="cs-btn-secondary">
              <HelpCircle className="h-4 w-4" /> {t('nav.cyberQuiz')} <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      ) : current ? (
        <div ref={scenarioTopRef} className="scroll-mt-24 space-y-4">
          {/* Progress */}
          <div className="flex items-center justify-between text-xs font-semibold text-cs-muted">
            <span>{t('simulator.scenarioOf', { current: index + 1, total: scenarios.length })}</span>
            <span className="tabular-nums text-cs-cyan">{t('simulator.score', { pts: correctCount * 10 })}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-cs-bg-secondary">
            <div
              className="h-full bg-gradient-to-r from-blue-500 to-cyan-500 transition-all duration-300"
              style={{ width: `${((index + 1) / scenarios.length) * 100}%` }}
            />
          </div>

          <div className="cs-card space-y-5 p-5 sm:p-6">
            {/* Simulation Tag + Category + Difficulty */}
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2 text-[11px] font-bold">
                  <span className="inline-flex items-center gap-1 rounded-full border border-cs-border bg-cs-bg-secondary px-2.5 py-0.5 uppercase tracking-wide text-cs-muted">
                    <ShieldAlert className="h-3 w-3 text-cs-cyan" />
                    {t('simulator.fictionalBadge')}
                  </span>
                  <span className="rounded-full bg-cs-accent/10 px-2.5 py-0.5 text-cs-cyan">
                    {current.category}
                  </span>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 uppercase ${difficultyBadgeCls(
                      current.difficulty,
                    )}`}
                  >
                    {difficultyLabel(current.difficulty)}
                  </span>
                </div>
                <h2 className="font-heading text-xl font-bold leading-snug text-cs-text">
                  {current.title}
                </h2>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-cs-border bg-cs-bg-secondary px-2.5 py-1 text-xs font-medium text-cs-muted">
                <MessageSquare className="h-3.5 w-3.5 text-cs-cyan" />
                {current.channel}
              </span>
            </div>

            <p className="text-sm leading-relaxed text-cs-muted">{current.situation}</p>

            {/* Realistic Fictional Chat Window */}
            <div className="overflow-hidden rounded-2xl border border-cs-border bg-cs-bg">
              <div className="flex items-center gap-2.5 border-b border-cs-border bg-cs-bg-secondary px-4 py-2.5">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-cs-accent/15 text-cs-accent">
                  <UserRound className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-bold text-cs-text">{current.sender}</p>
                  <p className="text-[10px] text-cs-muted">{t('simulator.sender')} • {t('simulator.fictionalBadge')}</p>
                </div>
              </div>
              <div className="space-y-2.5 p-4">
                {current.messages.map((msg, i) => (
                  <div
                    key={i}
                    className="max-w-xl rounded-2xl rounded-tl-sm border border-cs-border bg-cs-card px-4 py-3 text-sm leading-relaxed text-cs-text shadow-sm"
                  >
                    {msg.text}
                  </div>
                ))}
              </div>
            </div>

            {/* Response Choices */}
            <div className="space-y-2.5">
              <p className="text-xs font-bold uppercase tracking-wider text-cs-muted">
                {t('simulator.howRespond')}
              </p>
              {current.options.map((opt, idx) => {
                const isSelected = selected === idx;
                const isCorrect = idx === current.correct_answer;
                let cls = 'border-cs-border bg-cs-bg-secondary hover:border-cs-accent text-cs-text';
                if (selected !== null) {
                  if (isCorrect) cls = 'border-emerald-500/60 bg-emerald-500/10 text-cs-text';
                  else if (isSelected) cls = 'border-red-500/60 bg-red-500/10 text-cs-text';
                  else cls = 'border-cs-border bg-cs-bg-secondary/50 text-cs-muted';
                }
                return (
                  <button
                    key={idx}
                    type="button"
                    disabled={selected !== null}
                    onClick={() => handleChoose(idx)}
                    className={`flex w-full items-start gap-3 rounded-xl border p-4 text-left text-sm leading-relaxed transition ${cls}`}
                  >
                    <span className="mt-0.5 shrink-0">
                      {selected !== null && isCorrect && (
                        <CheckCircle2 className="h-4 w-4 text-cs-success" />
                      )}
                      {selected !== null && isSelected && !isCorrect && (
                        <XCircle className="h-4 w-4 text-cs-danger" />
                      )}
                      {(selected === null || (!isCorrect && !isSelected)) && (
                        <span className="inline-flex h-5 w-5 items-center justify-center rounded-full border border-cs-border text-[11px] font-bold">
                          {String.fromCharCode(65 + idx)}
                        </span>
                      )}
                    </span>
                    <span>{opt}</span>
                  </button>
                );
              })}
            </div>

            {selected !== null && (
              <div
                className={`space-y-3 rounded-xl border p-4 text-sm ${
                  selected === current.correct_answer
                    ? 'border-emerald-500/40 bg-emerald-500/10'
                    : 'border-amber-500/40 bg-amber-500/10'
                }`}
              >
                <p
                  className={`flex items-center gap-2 font-bold ${
                    selected === current.correct_answer ? 'text-cs-success' : 'text-cs-warning'
                  }`}
                >
                  {selected === current.correct_answer ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 shrink-0" />
                  )}
                  {selected === current.correct_answer
                    ? t('simulator.greatChoice')
                    : t('simulator.beCareful')}
                </p>
                <p className="leading-relaxed text-cs-text/90">{current.explanation}</p>
                <button type="button" onClick={handleNext} className="cs-btn-primary text-xs">
                  {index + 1 < scenarios.length
                    ? t('simulator.nextScenario')
                    : t('simulator.finishBadge')}
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
};
