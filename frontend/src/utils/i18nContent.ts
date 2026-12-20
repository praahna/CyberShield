import type { Article, QuizQuestion, ScamScenario } from '../types';

export type AppLang = 'en' | 'kn' | 'hi';

export function localizeScenario(s: ScamScenario, lang: AppLang) {
  if (lang === 'en') return s;
  const tr = s.translations?.[lang];
  if (!tr) return s;
  return {
    ...s,
    category: tr.category || s.category,
    title: tr.title || s.title,
    channel: tr.channel || s.channel,
    sender: tr.sender || s.sender,
    situation: tr.situation || s.situation,
    messages: s.messages.map((m, i) => ({
      ...m,
      text: tr.messages?.[i] || m.text,
    })),
    options: tr.options && tr.options.length === s.options.length ? tr.options : s.options,
    explanation: tr.explanation || s.explanation,
  };
}

export function localizeQuizQuestion(q: QuizQuestion, lang: AppLang) {
  if (lang === 'en') return q;
  const tr = q.translations?.[lang];
  if (!tr) return q;
  return {
    ...q,
    category: tr.category || q.category,
    question: tr.question || q.question,
    options: tr.options && tr.options.length === q.options.length ? tr.options : q.options,
    explanation: tr.explanation || q.explanation,
  };
}

export function localizeArticle(a: Article, lang: AppLang) {
  if (lang === 'en') return a;
  const tr = a.translations?.[lang];
  if (!tr) return a;
  return {
    ...a,
    category: tr.category || a.category,
    title: tr.title || a.title,
    summary: tr.summary || a.summary,
    example: tr.example || a.example,
    warning_signs: tr.warning_signs?.length ? tr.warning_signs : a.warning_signs,
    prevention: tr.prevention?.length ? tr.prevention : a.prevention,
    if_affected: tr.if_affected?.length ? tr.if_affected : a.if_affected,
  };
}

export function getBadgeKey(badge: string | null): 'guardian' | 'spotter' | 'learner' | 'starter' {
  const low = (badge || '').toLowerCase();
  if (low.includes('guardian')) return 'guardian';
  if (low.includes('spotter')) return 'spotter';
  if (low.includes('learner')) return 'learner';
  return 'starter';
}

export function translateRiskLevel(
  level: string,
  t: (k: string) => string,
): string {
  if (level === 'Low Risk') return t('risk.low');
  if (level === 'Medium Risk') return t('risk.medium');
  if (level === 'High Risk') return t('risk.high');
  return t('risk.unable');
}
