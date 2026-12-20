import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from 'chart.js';
import { Bar } from 'react-chartjs-2';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  Check,
  CheckCircle2,
  ClipboardCopy,
  ClipboardList,
  FileCheck2,
  HelpCircle,
  Lock,
  Play,
  RefreshCw,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
  XCircle,
} from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import { localizeQuizQuestion } from '../utils/i18nContent';
import { formatIstDateTime } from '../utils/datetime';
import { SpeakButton } from '../components/SpeakButton';
import { percentageToWords, scoreRatioToWords, type SpeechLang } from '../utils/numberToWords';
import type { IssuedCertState } from '../components/CertificateSection';
import type { CertLanguage } from '../utils/certificateRenderer';
const CertificateSection = lazy(() =>
  import('../components/CertificateSection').then((m) => ({ default: m.CertificateSection })),
);
import type { QuizComparison, QuizQuestion } from '../types';

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip, Legend);

type QuizMode = 'practice' | 'pre' | 'post';

const SESSION_STORAGE_KEY = 'cybershield_pre_session_code';
const COMPLETED_QUIZ_STORAGE_KEY = 'cybershield_completed_quiz_v1';

interface SavedCompletedQuiz {
  mode: QuizMode;
  difficulty: 'all' | 'beginner' | 'intermediate' | 'advanced';
  questions: QuizQuestion[];
  answers: Record<number, number>;
  completedAtIst: string;
  activeCode: string;
  comparison: QuizComparison | null;
  verifiedAttempt: boolean;
  verifiedScore: number | null;
  verifiedPct: number | null;
  certTab: 'private' | 'verifiable';
  certLang?: CertLanguage;
  issuedCert: IssuedCertState | null;
}

/**
 * Load previously completed quiz results from sessionStorage (if any).
 * Strictly contains NO attempt tokens, NO consent credentials, and NO private names.
 */
function loadSavedCompletedQuiz(): SavedCompletedQuiz | null {
  try {
    const raw = sessionStorage.getItem(COMPLETED_QUIZ_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SavedCompletedQuiz>;
    if (!parsed || !Array.isArray(parsed.questions) || parsed.questions.length === 0) {
      return null;
    }
    if (parsed.mode !== 'practice' && parsed.mode !== 'pre' && parsed.mode !== 'post') {
      return null;
    }
    return {
      mode: parsed.mode,
      difficulty:
        parsed.difficulty === 'beginner' ||
        parsed.difficulty === 'intermediate' ||
        parsed.difficulty === 'advanced'
          ? parsed.difficulty
          : 'all',
      questions: parsed.questions,
      answers: parsed.answers && typeof parsed.answers === 'object' ? parsed.answers : {},
      completedAtIst: typeof parsed.completedAtIst === 'string' ? parsed.completedAtIst : '',
      activeCode: typeof parsed.activeCode === 'string' ? parsed.activeCode : '',
      comparison: parsed.comparison || null,
      verifiedAttempt: Boolean(parsed.verifiedAttempt),
      verifiedScore: typeof parsed.verifiedScore === 'number' ? parsed.verifiedScore : null,
      verifiedPct: typeof parsed.verifiedPct === 'number' ? parsed.verifiedPct : null,
      certTab: parsed.certTab === 'verifiable' ? 'verifiable' : 'private',
      certLang:
        parsed.certLang === 'en' || parsed.certLang === 'kn' || parsed.certLang === 'hi'
          ? parsed.certLang
          : undefined,
      issuedCert: parsed.issuedCert || null,
    };
  } catch {
    return null;
  }
}

function clearSavedCompletedQuiz(): void {
  try {
    sessionStorage.removeItem(COMPLETED_QUIZ_STORAGE_KEY);
  } catch {
    /* ignore storage errors */
  }
}

function sanitizeIssuedCertForStorage(cert: IssuedCertState | null): IssuedCertState | null {
  if (!cert) return null;
  // Never store recipient_name unless the user explicitly consented to public display
  return {
    certificate_id: cert.certificate_id,
    issued_date_ist: cert.issued_date_ist,
    score: cert.score,
    total_questions: cert.total_questions,
    percentage: cert.percentage,
    recipient_name: cert.consent_public_display ? cert.recipient_name : null,
    consent_public_display: cert.consent_public_display,
    verification_url: cert.verification_url,
    is_local_verification: cert.is_local_verification,
    qr_data_url: cert.qr_data_url,
  };
}

export const QuizPage: React.FC = () => {
  const { t } = useTranslation();
  const { language, theme, notify } = useApp();

  const initialSaved = useMemo(() => loadSavedCompletedQuiz(), []);

  const [mode, setMode] = useState<QuizMode>(initialSaved?.mode || 'practice');
  const [difficulty, setDifficulty] = useState<'all' | 'beginner' | 'intermediate' | 'advanced'>(
    initialSaved?.difficulty || 'all',
  );
  const [sessionCode, setSessionCode] = useState<string>(() => {
    try {
      return sessionStorage.getItem(SESSION_STORAGE_KEY) || '';
    } catch {
      return '';
    }
  });
  const [activeCode, setActiveCode] = useState<string>(initialSaved?.activeCode || '');
  const [copied, setCopied] = useState(false);

  const [started, setStarted] = useState<boolean>(Boolean(initialSaved));
  const [questions, setQuestions] = useState<QuizQuestion[]>(initialSaved?.questions || []);
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>(initialSaved?.answers || {});
  const [finished, setFinished] = useState<boolean>(Boolean(initialSaved));
  const [comparison, setComparison] = useState<QuizComparison | null>(
    initialSaved?.comparison || null,
  );
  const [completedAtIst, setCompletedAtIst] = useState<string>(
    initialSaved?.completedAtIst || '',
  );
  // Attempt ownership token stays strictly in React memory — NEVER written to browser storage!
  const [attemptToken, setAttemptToken] = useState<string | null>(null);
  const [verifiedAttempt, setVerifiedAttempt] = useState<boolean>(
    Boolean(initialSaved?.verifiedAttempt),
  );
  const [verifiedScore, setVerifiedScore] = useState<number | null>(
    initialSaved?.verifiedScore ?? null,
  );
  const [verifiedPct, setVerifiedPct] = useState<number | null>(
    initialSaved?.verifiedPct ?? null,
  );
  // Recovered securely from the HttpOnly signed Flask session cookie after page refresh
  const [serverEligible, setServerEligible] = useState<boolean>(false);
  const [checkingEligibility, setCheckingEligibility] = useState<boolean>(
    Boolean(initialSaved),
  );
  const [certTab, setCertTab] = useState<'private' | 'verifiable'>(
    initialSaved?.certTab || 'private',
  );
  const [certLang, setCertLang] = useState<CertLanguage | undefined>(initialSaved?.certLang);
  const [issuedCert, setIssuedCert] = useState<IssuedCertState | null>(
    initialSaved?.issuedCert || null,
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const questionTopRef = useRef<HTMLDivElement>(null);

  // Recover verified certificate eligibility securely from HttpOnly server session on refresh
  useEffect(() => {
    if (!finished) {
      setCheckingEligibility(false);
      return;
    }
    if (attemptToken && verifiedAttempt) {
      setServerEligible(true);
      setCheckingEligibility(false);
      return;
    }
    let active = true;
    setCheckingEligibility(true);
    api
      .getCertificateEligibility()
      .then((res) => {
        if (!active) return;
        if (res.eligible) {
          setServerEligible(true);
          setVerifiedAttempt(true);
          if (typeof res.score === 'number') setVerifiedScore(res.score);
          if (typeof res.percentage === 'number') setVerifiedPct(res.percentage);
          if (res.already_issued && res.certificate && res.verification_url && res.qr_data_url) {
            setIssuedCert({
              certificate_id: res.certificate.certificate_id,
              issued_date_ist: res.certificate.issued_date_ist,
              score: res.certificate.score,
              total_questions: res.certificate.total_questions,
              percentage: res.certificate.percentage,
              recipient_name: res.certificate.recipient_name,
              consent_public_display: res.certificate.consent_public_display,
              verification_url: res.verification_url,
              is_local_verification: Boolean(res.is_local_verification),
              qr_data_url: res.qr_data_url,
            });
          }
        } else {
          setServerEligible(false);
        }
      })
      .catch(() => {
        if (active) setServerEligible(false);
      })
      .finally(() => {
        if (active) setCheckingEligibility(false);
      });
    return () => {
      active = false;
    };
  }, [finished, attemptToken, verifiedAttempt]);

  // Save completed quiz state safely to sessionStorage (ZERO duplicate API submissions on restore)
  useEffect(() => {
    if (!finished || questions.length === 0) return;
    try {
      const payload: SavedCompletedQuiz = {
        mode,
        difficulty,
        questions,
        answers,
        completedAtIst,
        activeCode,
        comparison,
        verifiedAttempt,
        verifiedScore,
        verifiedPct,
        certTab,
        certLang,
        issuedCert: sanitizeIssuedCertForStorage(issuedCert),
      };
      sessionStorage.setItem(COMPLETED_QUIZ_STORAGE_KEY, JSON.stringify(payload));
    } catch {
      /* ignore storage quota errors gracefully */
    }
  }, [
    finished,
    mode,
    difficulty,
    questions,
    answers,
    completedAtIst,
    activeCode,
    comparison,
    verifiedAttempt,
    verifiedScore,
    verifiedPct,
    certTab,
    certLang,
    issuedCert,
  ]);

  const handleCertStateChange = useCallback(
    (patch: {
      certTab?: 'private' | 'verifiable';
      certLang?: CertLanguage;
      issuedCert?: IssuedCertState | null;
    }) => {
      if (patch.certTab) setCertTab(patch.certTab);
      if (patch.certLang) setCertLang(patch.certLang);
      if (patch.issuedCert !== undefined) setIssuedCert(patch.issuedCert);
    },
    [],
  );

  const scrollToQuestionTop = () => {
    window.requestAnimationFrame(() => {
      if (questionTopRef.current) {
        questionTopRef.current.scrollIntoView({ behavior: 'instant' as ScrollBehavior, block: 'start' });
      } else {
        window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
      }
    });
  };

  const startQuiz = async (overrideMode?: QuizMode) => {
    const chosenMode = overrideMode || mode;
    if (overrideMode) setMode(overrideMode);
    setLoading(true);
    setError(null);
    setComparison(null);
    try {
      const codeParam = chosenMode === 'post' ? sessionCode.trim().toUpperCase() || undefined : undefined;
      const limitParam = chosenMode === 'practice' ? 10 : 15;
      const res = await api.getQuiz({
        difficulty: chosenMode === 'practice' ? difficulty : 'all',
        mode: chosenMode,
        limit: limitParam,
        session_code: codeParam,
      });
      setQuestions(res.questions);
      setIndex(0);
      setAnswers({});
      setFinished(false);
      setCompletedAtIst('');
      setAttemptToken(res.attempt_token || null);
      setVerifiedAttempt(false);
      setVerifiedScore(null);
      setVerifiedPct(null);
      setServerEligible(false);
      setCheckingEligibility(false);
      setCertTab('private');
      setCertLang(undefined);
      setIssuedCert(null);
      // Clear any previous completed result strictly when explicitly starting a new quiz
      clearSavedCompletedQuiz();
      const returnedCode = res.session_code || codeParam || '';
      setActiveCode(returnedCode);
      if (chosenMode === 'pre' && returnedCode) {
        setSessionCode(returnedCode);
        try {
          sessionStorage.setItem(SESSION_STORAGE_KEY, returnedCode);
        } catch {
          /* ignore storage errors */
        }
      }
      setStarted(true);
      window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  // Compute live score & weak topics strictly from recorded answers
  const score = useMemo(
    () => questions.reduce((acc, q, idx) => acc + (answers[idx] === q.correct_answer ? 1 : 0), 0),
    [questions, answers],
  );

  const weakTopics = useMemo(() => {
    const missed = new Set<string>();
    questions.forEach((q, idx) => {
      if (answers[idx] !== q.correct_answer && q.category) {
        missed.add(q.category);
      }
    });
    return Array.from(missed);
  }, [questions, answers]);

  const currentRaw = questions[index];
  const current = currentRaw ? localizeQuizQuestion(currentRaw, language) : undefined;
  const selected = answers[index] !== undefined ? answers[index] : null;
  const isPractice = mode === 'practice';

  const difficultyLabel = (d: string) => {
    if (d === 'beginner') return t('quiz.diffBeginner');
    if (d === 'intermediate') return t('quiz.diffIntermediate');
    if (d === 'advanced') return t('quiz.diffAdvanced');
    return t('quiz.diffAll');
  };

  const handleChoose = (optIdx: number) => {
    if (!currentRaw) return;
    // In Practice mode lock answer once selected so immediate feedback stays honest
    if (isPractice && selected !== null) return;
    setAnswers((prev) => ({ ...prev, [index]: optIdx }));
  };

  const handleNext = async () => {
    if (index + 1 < questions.length) {
      setIndex((i) => i + 1);
      scrollToQuestionTop();
      return;
    }
    setFinished(true);
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior });
    setCompletedAtIst(formatIstDateTime(new Date()));
    try {
      const codeToSend =
        mode === 'pre'
          ? activeCode || sessionCode.trim().toUpperCase() || undefined
          : mode === 'post'
            ? sessionCode.trim().toUpperCase() || activeCode || undefined
            : undefined;
      const answerPayload: Record<string, number> = {};
      questions.forEach((q, idx) => {
        if (answers[idx] !== undefined) {
          answerPayload[q.question_key] = answers[idx];
        }
      });
      const res = await api.submitQuizResult({
        anonymous_session_code: codeToSend,
        attempt_token: attemptToken || undefined,
        answers: attemptToken ? answerPayload : undefined,
        assessment_type: mode,
        difficulty: mode === 'practice' ? difficulty : 'all',
        score,
        total_questions: questions.length,
        weak_topics: weakTopics,
      });
      if (res.verified_attempt) {
        setVerifiedAttempt(true);
        setServerEligible(true);
        if (typeof res.result?.score === 'number') setVerifiedScore(res.result.score);
        if (typeof res.result?.percentage === 'number') setVerifiedPct(res.result.percentage);
      }
      if (res.session_code && mode === 'pre') {
        setActiveCode(res.session_code);
        setSessionCode(res.session_code);
        try {
          sessionStorage.setItem(SESSION_STORAGE_KEY, res.session_code);
        } catch {
          /* ignore */
        }
      }
      if (res.result?.completed_date_ist) setCompletedAtIst(res.result.completed_date_ist);
      if (res.comparison) setComparison(res.comparison);
    } catch {
      /* keep local score summary visible even if network drops */
    }
  };

  const copySessionCode = async () => {
    const code = activeCode || sessionCode;
    if (!code) return;
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      notify(t('quiz.copiedCode'), 'success');
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      notify(code, 'info');
    }
  };

  const getLocalizedTopic = (topic: string) => {
    const found = questions.find((q) => q.category === topic);
    if (!found) return topic;
    return localizeQuizQuestion(found, language).category;
  };

  const getTopicRec = (topic: string) => t(`quiz.topicRecs.${topic}`, { defaultValue: '' });

  // ==================== START SCREEN ====================
  if (!started) {
    const modeCards: Array<{
      id: QuizMode;
      title: string;
      countLabel: string;
      icon: React.ComponentType<{ className?: string }>;
      iconColor: string;
      accent: string;
    }> = [
      {
        id: 'practice',
        title: t('quiz.bankPracticeTitle'),
        countLabel: t('quiz.qCount10'),
        icon: ClipboardList,
        iconColor: 'text-cs-accent',
        accent: 'border-cs-accent/50 bg-cs-accent/10',
      },
      {
        id: 'pre',
        title: t('quiz.bankPreTitle'),
        countLabel: t('quiz.qCount15'),
        icon: FileCheck2,
        iconColor: 'text-cs-warning',
        accent: 'border-cs-warning/50 bg-cs-warning/10',
      },
      {
        id: 'post',
        title: t('quiz.bankPostTitle'),
        countLabel: t('quiz.qCount15'),
        icon: TrendingUp,
        iconColor: 'text-cs-success',
        accent: 'border-cs-success/50 bg-cs-success/10',
      },
    ];

    return (
      <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
        <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold text-cs-text sm:text-4xl">
          <HelpCircle className="h-8 w-8 shrink-0 text-cs-success" /> {t('quiz.title')}
        </h1>

        {/* 3 Clean, Compact Assessment Selector Cards */}
        <div className="grid gap-4 sm:grid-cols-3">
          {modeCards.map((card) => {
            const active = mode === card.id;
            const CardIcon = card.icon;
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => setMode(card.id)}
                className={`cs-card flex flex-col items-center justify-center gap-2 px-4 py-5 text-center transition ${
                  active ? `${card.accent} ring-2 ring-cs-cyan/50` : 'hover:border-cs-accent/40'
                }`}
              >
                <CardIcon className={`h-7 w-7 ${card.iconColor}`} />
                <h2 className="font-heading text-base font-bold text-cs-text">{card.title}</h2>
                <span className="text-xs font-medium text-cs-muted">{card.countLabel}</span>
              </button>
            );
          })}
        </div>

        <div className="cs-card space-y-5 p-6">
          {mode === 'practice' && (
            <div className="space-y-1.5 sm:max-w-xs">
              <label className="text-xs font-semibold text-cs-text">{t('quiz.difficultyLabel')}</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}
                className="cs-input text-sm"
              >
                <option value="all">{t('quiz.diffAll')}</option>
                <option value="beginner">{t('quiz.diffBeginner')}</option>
                <option value="intermediate">{t('quiz.diffIntermediate')}</option>
                <option value="advanced">{t('quiz.diffAdvanced')}</option>
              </select>
            </div>
          )}

          {mode === 'pre' && (
            <div className="flex items-start gap-2.5 rounded-xl border border-cs-warning/30 bg-cs-warning/10 p-4 text-xs leading-relaxed text-cs-text">
              <Lock className="mt-0.5 h-4 w-4 shrink-0 text-cs-warning" />
              <span>{t('quiz.sessionCodeAuto')} {t('quiz.noRevealNote')}</span>
            </div>
          )}

          {mode === 'post' && (
            <div className="space-y-2 rounded-xl border border-cs-cyan/30 bg-cs-cyan/10 p-4">
              <label className="text-xs font-bold text-cs-cyan">{t('quiz.postCodeLabel')}</label>
              <input
                type="text"
                maxLength={24}
                value={sessionCode}
                onChange={(e) => setSessionCode(e.target.value.toUpperCase())}
                placeholder={t('quiz.sessionCodePlaceholder')}
                className="cs-input text-sm font-mono uppercase"
              />
            </div>
          )}

          {error && (
            <p className="rounded-xl border border-cs-danger/40 bg-cs-danger/10 p-3 text-sm text-cs-danger">
              {error}
            </p>
          )}

          <button type="button" onClick={() => startQuiz()} disabled={loading} className="cs-btn-primary px-6 py-3">
            <Play className="h-4 w-4" />
            {loading
              ? t('quiz.loadingBtn')
              : mode === 'pre'
                ? t('quiz.startPre')
                : mode === 'post'
                  ? t('quiz.startPost')
                  : t('quiz.startPractice')}
          </button>
        </div>
      </div>
    );
  }

  // ==================== RESULTS SCREEN ====================
  if (finished) {
    const pct = Math.round((score / Math.max(1, questions.length)) * 1000) / 10;
    const textColor = theme === 'dark' ? '#CBD5E1' : '#334155';
    const gridColor = theme === 'dark' ? 'rgba(148,163,184,0.14)' : 'rgba(15,23,42,0.08)';
    const modeTitle =
      mode === 'pre'
        ? t('quiz.bankPreTitle')
        : mode === 'post'
          ? t('quiz.bankPostTitle')
          : t('quiz.bankPracticeTitle');

    return (
      <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
        <div className="cs-card space-y-6 p-6 sm:p-8 text-center">
          <Award className="mx-auto h-14 w-14 text-cs-warning" />
          <div className="space-y-1">
            <h2 className="font-heading text-3xl font-extrabold text-cs-text">{t('quiz.completedTitle')}</h2>
            <p className="text-xs font-semibold text-cs-muted">{modeTitle}</p>
          </div>
          <p className="font-heading text-5xl font-extrabold text-cs-cyan">{pct}%</p>
          <p className="text-sm text-cs-muted">
            {t('quiz.scoredSummary', { score, total: questions.length, mode: modeTitle })}
          </p>
          {completedAtIst && (
            <p className="font-mono text-xs text-cs-muted">{completedAtIst}</p>
          )}
          <div className="pt-1">
            <SpeakButton
              label={t('quiz.listenResult')}
              text={(() => {
                const sLang: SpeechLang = language === 'kn' || language === 'hi' ? language : 'en';
                const ratioWords = scoreRatioToWords(verifiedScore ?? score, questions.length, sLang);
                const pctWords = percentageToWords(verifiedPct ?? pct, sLang);
                const base = t('quiz.spokenResult', { mode: modeTitle, ratio: ratioWords, pct: pctWords });
                if (mode === 'post' && comparison) {
                  const preP = percentageToWords(comparison.pre_percentage, sLang);
                  const postP = percentageToWords(comparison.post_percentage, sLang);
                  return `${base} ${t('quiz.spokenComparison', { prePct: preP, postPct: postP })}`;
                }
                return base;
              })()}
            />
          </div>

          {/* Pre-Awareness Anonymous Session Code Card */}
          {mode === 'pre' && activeCode && (
            <div className="mx-auto max-w-lg space-y-3 rounded-2xl border border-cs-cyan/40 bg-cs-cyan/10 p-5 text-center">
              <p className="text-xs font-bold uppercase tracking-wide text-cs-cyan">
                {t('quiz.generatedCodeTitle')}
              </p>
              <div className="flex items-center justify-center gap-3">
                <span className="rounded-xl border border-cs-cyan/40 bg-cs-card px-4 py-2 font-mono text-2xl font-extrabold tracking-widest text-cs-text">
                  {activeCode}
                </span>
                <button type="button" onClick={copySessionCode} className="cs-btn-secondary py-2 text-xs">
                  {copied ? <Check className="h-4 w-4 text-cs-success" /> : <ClipboardCopy className="h-4 w-4" />}
                  {copied ? t('quiz.copiedCode') : t('quiz.copyCode')}
                </button>
              </div>
              <p className="text-xs leading-relaxed text-cs-muted">{t('quiz.generatedCodeHint')}</p>
              <button
                type="button"
                onClick={() => startQuiz('post')}
                className="cs-btn-primary text-xs"
              >
                {t('quiz.takePostNow')} <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}

          {/* Post vs Pre Comparison + Bar Graph */}
          {mode === 'post' && comparison && (
            <div className="mx-auto max-w-2xl space-y-4 rounded-2xl border border-cs-border bg-cs-bg-secondary p-5 text-left">
              <h3 className="flex items-center gap-2 font-heading text-lg font-bold text-cs-text">
                {comparison.trend === 'negative' ? (
                  <TrendingDown className="h-5 w-5 text-cs-warning" />
                ) : (
                  <TrendingUp className="h-5 w-5 text-cs-success" />
                )}
                {t('quiz.comparisonTitle')}
              </h3>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="rounded-xl border border-cs-border bg-cs-card p-3">
                  <p className="text-[11px] text-cs-muted">{t('quiz.preScoreLabel')}</p>
                  <p className="mt-1 font-heading text-2xl font-extrabold text-cs-warning">
                    {comparison.pre_percentage}%
                  </p>
                  <p className="text-[10px] text-cs-muted">
                    {comparison.pre_score}/{comparison.pre_total}
                  </p>
                </div>
                <div className="rounded-xl border border-cs-border bg-cs-card p-3">
                  <p className="text-[11px] text-cs-muted">{t('quiz.postScoreLabel')}</p>
                  <p className="mt-1 font-heading text-2xl font-extrabold text-cs-success">
                    {comparison.post_percentage}%
                  </p>
                  <p className="text-[10px] text-cs-muted">
                    {comparison.post_score}/{comparison.post_total}
                  </p>
                </div>
                <div className="rounded-xl border border-cs-border bg-cs-card p-3">
                  <p className="text-[11px] text-cs-muted">{t('quiz.deltaLabel')}</p>
                  <p
                    className={`mt-1 font-heading text-2xl font-extrabold ${
                      comparison.improvement > 0
                        ? 'text-cs-success'
                        : comparison.improvement < 0
                          ? 'text-cs-warning'
                          : 'text-cs-cyan'
                    }`}
                  >
                    {comparison.improvement > 0 ? `+${comparison.improvement}` : comparison.improvement}
                  </p>
                  <p className="text-[10px] text-cs-muted">pp</p>
                </div>
              </div>

              <p className="text-xs font-medium text-cs-text">
                {comparison.trend === 'positive'
                  ? t('quiz.positiveImp', { val: comparison.improvement })
                  : comparison.trend === 'negative'
                    ? t('quiz.negativeImp', { val: comparison.improvement })
                    : t('quiz.zeroImp')}
              </p>

              <div className="h-52">
                <Bar
                  data={{
                    labels: [t('quiz.preScoreLabel'), t('quiz.postScoreLabel')],
                    datasets: [
                      {
                        label: '%',
                        data: [comparison.pre_percentage, comparison.post_percentage],
                        backgroundColor: ['#F59E0B', '#22C55E'],
                        borderRadius: 8,
                        maxBarThickness: 72,
                      },
                    ],
                  }}
                  options={{
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                      x: { ticks: { color: textColor }, grid: { color: gridColor } },
                      y: { min: 0, max: 100, ticks: { color: textColor }, grid: { color: gridColor } },
                    },
                  }}
                />
              </div>
            </div>
          )}

          {mode === 'post' && !comparison && (
            <p className="mx-auto max-w-lg rounded-xl border border-cs-border bg-cs-bg-secondary p-3 text-xs text-cs-muted">
              {t('quiz.noMatchPre')}
            </p>
          )}

          {/* Areas Requiring Improvement + Personalised Safety Recommendations */}
          <div className="mx-auto max-w-2xl space-y-3 rounded-2xl border border-cs-border bg-cs-bg-secondary p-5 text-left">
            <h3 className="flex items-center gap-2 font-heading text-base font-bold text-cs-text">
              {weakTopics.length === 0 ? (
                <ShieldCheck className="h-5 w-5 text-cs-success" />
              ) : (
                <AlertTriangle className="h-5 w-5 text-cs-warning" />
              )}
              {t('quiz.weakAreasTitle')}
            </h3>

            {weakTopics.length === 0 ? (
              <p className="text-sm text-cs-success">{t('quiz.noWeakAreas')}</p>
            ) : (
              <>
                <div className="flex flex-wrap gap-2">
                  {weakTopics.map((topic) => (
                    <span
                      key={topic}
                      className="rounded-full border border-cs-warning/40 bg-cs-warning/15 px-3 py-1 text-xs font-semibold text-cs-warning"
                    >
                      {getLocalizedTopic(topic)}
                    </span>
                  ))}
                </div>
                <div className="space-y-2 pt-2">
                  <p className="text-xs font-bold uppercase tracking-wide text-cs-muted">
                    {t('quiz.recsTitle')}
                  </p>
                  {weakTopics.map((topic) => {
                    const rec = getTopicRec(topic);
                    if (!rec) return null;
                    return (
                      <div key={`rec-${topic}`} className="rounded-xl border border-cs-border bg-cs-card p-3 text-xs leading-relaxed text-cs-text">
                        <strong className="text-cs-cyan">{getLocalizedTopic(topic)}: </strong>
                        {rec}
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </div>

          {/* Upgraded Certificate Section (Private local OR Verifiable QR-backed) */}
          <Suspense
            fallback={
              <div className="cs-card flex min-h-[140px] items-center justify-center p-6" role="status">
                <div className="h-6 w-6 animate-spin rounded-full border-2 border-cs-border border-t-cs-cyan" />
              </div>
            }
          >
            <CertificateSection
              assessmentType={mode}
              score={verifiedScore ?? score}
              totalQuestions={questions.length}
              percentage={verifiedPct ?? pct}
              attemptToken={attemptToken}
              verifiedAttempt={verifiedAttempt}
              serverEligible={serverEligible}
              checkingEligibility={checkingEligibility}
              initialCertTab={certTab}
              initialCertLang={certLang}
              initialIssuedCert={issuedCert}
              onCertStateChange={handleCertStateChange}
            />
          </Suspense>

          <button
            type="button"
            onClick={() => {
              clearSavedCompletedQuiz();
              setIssuedCert(null);
              setServerEligible(false);
              setAttemptToken(null);
              setVerifiedAttempt(false);
              setCertTab('private');
              setCertLang(undefined);
              setFinished(false);
              setStarted(false);
            }}
            className="cs-btn-primary"
          >
            <RefreshCw className="h-4 w-4" /> {t('quiz.takeAnother')}
          </button>
        </div>

        {/* Full Post-Assessment Answer Review (for Post & Practice; kept hidden for Pre to avoid biasing Post!) */}
        {mode !== 'pre' && (
          <div className="cs-card space-y-4 p-6">
            <h3 className="font-heading text-lg font-bold text-cs-text">{t('quiz.reviewTitle')}</h3>
            <div className="space-y-3">
              {questions.map((rawQ, idx) => {
                const q = localizeQuizQuestion(rawQ, language);
                const userAns = answers[idx];
                const ok = userAns === q.correct_answer;
                return (
                  <div
                    key={rawQ.question_key}
                    className={`space-y-2 rounded-xl border p-4 text-sm ${
                      ok ? 'border-cs-success/40 bg-cs-success/5' : 'border-cs-danger/40 bg-cs-danger/5'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-cs-text">
                        {idx + 1}. {q.question}
                      </span>
                      {ok ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cs-success" />
                      ) : (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-cs-danger" />
                      )}
                    </div>
                    <p className="text-xs text-cs-muted">
                      <strong>{t('quiz.yourAnswer')}: </strong>
                      {userAns !== undefined ? q.options[userAns] : '—'}
                    </p>
                    {!ok && (
                      <p className="text-xs text-cs-success">
                        <strong>{t('quiz.correctAnswer')}: </strong>
                        {q.options[q.correct_answer]}
                      </p>
                    )}
                    <p className="text-xs leading-relaxed text-cs-muted">{q.explanation}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    );
  }

  // ==================== ACTIVE QUIZ SCREEN ====================
  return (
    <div ref={questionTopRef} className="mx-auto max-w-3xl scroll-mt-24 space-y-5 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-cs-muted">
        <span>{t('quiz.questionOf', { current: index + 1, total: questions.length })}</span>
        <div className="flex items-center gap-3">
          {activeCode && (mode === 'pre' || mode === 'post') && (
            <span className="rounded-md border border-cs-cyan/30 bg-cs-cyan/10 px-2 py-0.5 font-mono text-[11px] text-cs-cyan">
              {activeCode}
            </span>
          )}
          {isPractice && <span>{t('quiz.scoreLabel', { score })}</span>}
        </div>
      </div>

      <div className="h-2 overflow-hidden rounded-full bg-cs-bg-secondary">
        <div
          className="h-full bg-gradient-to-r from-cs-success to-cs-cyan transition-all"
          style={{ width: `${((index + 1) / Math.max(1, questions.length)) * 100}%` }}
        />
      </div>

      {!isPractice && (
        <div className="flex items-center gap-2 rounded-xl border border-cs-border bg-cs-bg-secondary px-3.5 py-2 text-xs text-cs-muted">
          <Lock className="h-3.5 w-3.5 shrink-0 text-cs-warning" />
          <span>{t('quiz.noRevealNote')}</span>
        </div>
      )}

      {current && (
        <div className="cs-card space-y-5 p-6">
          <div className="flex flex-wrap gap-2 text-[11px] font-bold">
            <span className="rounded-full bg-cs-accent/15 px-3 py-0.5 text-cs-cyan">{current.category}</span>
            <span className="rounded-full bg-cs-bg-secondary px-3 py-0.5 uppercase text-cs-muted">
              {difficultyLabel(current.difficulty)}
            </span>
          </div>

          <h2 className="font-heading text-lg font-bold leading-relaxed text-cs-text sm:text-xl">
            {current.question}
          </h2>

          <div className="space-y-2.5">
            {current.options.map((opt, idx) => {
              const isSelected = selected === idx;
              const isCorrect = idx === current.correct_answer;
              let cls = 'border-cs-border bg-cs-bg-secondary hover:border-cs-accent text-cs-text';

              if (isPractice && selected !== null) {
                if (isCorrect) cls = 'border-cs-success bg-cs-success/15 text-cs-text';
                else if (isSelected) cls = 'border-cs-danger bg-cs-danger/15 text-cs-text';
                else cls = 'border-cs-border bg-cs-bg-secondary/50 text-cs-muted';
              } else if (!isPractice && isSelected) {
                cls = 'border-cs-cyan bg-cs-cyan/15 text-cs-text ring-1 ring-cs-cyan/40';
              }

              return (
                <button
                  key={idx}
                  type="button"
                  disabled={isPractice && selected !== null}
                  onClick={() => handleChoose(idx)}
                  className={`flex w-full items-start gap-3 rounded-xl border p-4 text-left text-sm leading-relaxed transition ${cls}`}
                >
                  <span className="mt-0.5 shrink-0">
                    {isPractice && selected !== null && isCorrect && <CheckCircle2 className="h-4 w-4 text-cs-success" />}
                    {isPractice && selected !== null && isSelected && !isCorrect && <XCircle className="h-4 w-4 text-cs-danger" />}
                    {(!isPractice || selected === null || (!isCorrect && !isSelected)) && (
                      <span
                        className={`inline-flex h-5 w-5 items-center justify-center rounded-full border text-[11px] font-bold ${
                          !isPractice && isSelected
                            ? 'border-cs-cyan bg-cs-cyan text-cs-bg'
                            : 'border-cs-border'
                        }`}
                      >
                        {String.fromCharCode(65 + idx)}
                      </span>
                    )}
                  </span>
                  <span>{opt}</span>
                </button>
              );
            })}
          </div>

          {/* Immediate feedback ONLY in Practice Quiz mode! */}
          {isPractice && selected !== null && (
            <div className="space-y-3 rounded-xl border border-cs-border bg-cs-bg-secondary p-4 text-sm">
              <p className={`font-bold ${selected === current.correct_answer ? 'text-cs-success' : 'text-cs-danger'}`}>
                {selected === current.correct_answer ? t('quiz.correct') : t('quiz.incorrect')}
              </p>
              <p className="leading-relaxed text-cs-muted">{current.explanation}</p>
              <button type="button" onClick={handleNext} className="cs-btn-primary text-xs">
                {index + 1 < questions.length ? t('quiz.nextQuestion') : t('quiz.seeFinalScore')}
              </button>
            </div>
          )}

          {/* Neutral navigation (NO answer reveal) in Pre & Post assessments! */}
          {!isPractice && selected !== null && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-cs-border bg-cs-bg-secondary px-4 py-3 text-xs text-cs-muted">
              <span>{t('quiz.recordedNext')}</span>
              <button type="button" onClick={handleNext} className="cs-btn-primary text-xs">
                {index + 1 < questions.length ? t('quiz.nextQuestion') : t('quiz.finishBtn')}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
