import axios from 'axios';
import type {
  Article,
  HealthStatus,
  QuizQuestion,
  RiskAssessment,
  ScamScenario,
  StatisticsResponse,
} from '../types';

/**
 * Base URL comes strictly from environment configuration.
 * In local dev, leaving VITE_API_BASE_URL empty uses the Vite `/api` proxy.
 */
const baseURL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export const apiClient = axios.create({
  baseURL: baseURL ? `${baseURL}/api` : '/api',
  timeout: 30000,
  withCredentials: true,
});

apiClient.interceptors.request.use(async config => {
  if (!['/audio', '/translate', '/chatbot'].includes(config.url || '')) return config;
  const { data } = await apiClient.get('/health');
  if (!data?.cloudflare_configured) return config;
  const chat = config.url === '/chatbot';
  const content = chat ? 'this message' : config.url === '/audio' ? 'this audio and its transcript' : 'this text';
  if (window.confirm('Send ' + content + ' to Cloudflare Workers AI? Remove private details first. ' +
      (chat ? 'Cancel to use the local FAQ.' : 'Cancel to stop.'))) {
    config.headers.set('X-Cloud-Consent', 'yes');
    config.timeout = 90000;
  } else if (!chat) {
    throw new Error('Cloud processing cancelled.');
  }
  return config;
});

// Reject SPA HTML fallbacks (e.g. misconfigured static-host rewrites) instead of treating them as API JSON.
apiClient.interceptors.response.use((response) => {
  const ct = String(response.headers?.['content-type'] || '').toLowerCase();
  const isHtmlString =
    typeof response.data === 'string' &&
    /^\s*(<!doctype\s+html|<html[\s>])/i.test(response.data);
  if (ct.includes('text/html') || isHtmlString) {
    return Promise.reject(
      new Error('API endpoint returned an HTML page instead of JSON. Check backend routing and proxy configuration.'),
    );
  }
  return response;
});

export function extractErrorMessage(err: unknown, fallback = 'Request failed. Please check that the backend is running.'): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as { error?: string; limitations?: string; message?: string } | undefined;
    if (data?.error) return data.error;
    if (data?.limitations) return data.limitations;
    if (data?.message) return data.message;
    if (err.code === 'ECONNABORTED') return 'Request timed out. Please try again.';
    if (!err.response) return 'Could not reach the CyberShield server. Please ensure the backend API is running.';
  }
  return fallback;
}

export const api = {
  health: () => apiClient.get<HealthStatus>('/health').then((r) => r.data),

  scanMessage: (text: string, input_type: string = 'message', translated_text?: string) =>
    apiClient.post<RiskAssessment>('/scan', { text, input_type, translated_text }).then((r) => r.data),

  scanUrl: (url: string, input_type: string = 'url') =>
    apiClient.post<RiskAssessment>('/url', { url, input_type }).then((r) => r.data),

  scanDigitalArrest: (text: string) =>
    apiClient.post<RiskAssessment>('/digital-arrest', { text }).then((r) => r.data),

  checkApp: (payload: {
    app_name: string;
    download_url: string;
    source: string;
    permissions: string[];
    description: string;
  }) => apiClient.post<RiskAssessment>('/app-check', payload).then((r) => r.data),

  extractScreenshot: (file: File, languages: string[]) => {
    const form = new FormData();
    form.append('file', file);
    form.append('languages', languages.join(','));
    form.append('analyze', 'false');
    return apiClient.post('/screenshot', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then((r) => r.data);
  },

  decodeQr: (file: Blob | File, filename = 'qr.png') => {
    const form = new FormData();
    form.append('file', file, filename);
    return apiClient.post('/qr', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then((r) => r.data);
  },

  transcribeAudio: (
    file: Blob | File,
    language = 'auto',
    target_language = 'en',
    filename = 'recording.webm',
  ) => {
    const form = new FormData();
    form.append('file', file, filename);
    form.append('language', language);
    if (target_language) form.append('target_language', target_language);
    form.append('analyze', 'false');
    return apiClient.post('/audio', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120000,
    }).then((r) => r.data);
  },

  translateText: (text: string, source_lang: string, target_lang: string) =>
    apiClient.post<{
      ok: boolean;
      translated_text: string;
      source_lang?: string;
      target_lang?: string;
      skipped_same_language?: boolean;
      offline?: boolean;
      error?: string;
    }>('/translate', { text, source_lang, target_lang }).then((r) => r.data),

  chatbot: (
    message: string,
    language: string,
    history: Array<{ role: 'user' | 'model'; text: string }> = [],
  ) =>
    apiClient.post<{
      reply: string;
      source: string;
      external_ai_used: boolean;
      model_used?: string | null;
      mode?: 'gemini_ai' | 'local_faq';
      detected_language?: string;
      response_language?: string;
      fallback_reason?: string;
      gemini_unavailable?: boolean;
      adult_testing_only?: boolean;
      notice?: string;
      category?: string;
    }>('/chatbot', { message, language, history }).then((r) => r.data),

  getQuiz: (params: { difficulty?: string; mode?: string; limit?: number; session_code?: string }) =>
    apiClient.get<{
      mode: string;
      difficulty: string;
      total: number;
      session_code?: string | null;
      attempt_token?: string;
      bank_counts?: { practice: number; pre: number; post: number };
      questions: QuizQuestion[];
    }>('/quiz', { params }).then((r) => r.data),

  submitQuizResult: (payload: {
    anonymous_session_code?: string;
    attempt_token?: string;
    answers?: Record<string, number>;
    assessment_type: 'practice' | 'pre' | 'post';
    difficulty: string;
    score: number;
    total_questions: number;
    weak_topics?: string[];
  }) =>
    apiClient.post<{
      saved: boolean;
      verified_attempt?: boolean;
      session_code?: string | null;
      result?: { completed_date?: string; completed_date_ist?: string; score?: number; total_questions?: number; percentage?: number };
      comparison?: import('../types').QuizComparison | null;
    }>('/quiz/result', payload).then((r) => r.data),

  getCertificateEligibility: () =>
    apiClient.get<{
      eligible: boolean;
      already_issued: boolean;
      reason?: 'no_session' | 'incomplete';
      assessment_type?: 'practice' | 'pre' | 'post';
      score?: number;
      total_questions?: number;
      percentage?: number;
      certificate?: {
        certificate_id: string;
        status: 'valid' | 'revoked';
        assessment_type: 'practice' | 'pre' | 'post';
        assessment_name: string;
        score: number;
        total_questions: number;
        percentage: number;
        issued_date_ist: string;
        recipient_name: string | null;
        consent_public_display: boolean;
        certificate_language: 'en' | 'kn' | 'hi';
        identity_note: string;
      };
      verification_url?: string;
      is_local_verification?: boolean;
      qr_data_url?: string;
    }>('/certificates/eligibility').then((r) => r.data),

  issueCertificate: (payload: {
    attempt_token?: string;
    recipient_name?: string;
    consent_acknowledged: boolean;
    consent_public_display: boolean;
    language: 'en' | 'kn' | 'hi';
  }) =>
    apiClient.post<{
      issued: boolean;
      duplicate_prevented: boolean;
      certificate: {
        certificate_id: string;
        status: 'valid' | 'revoked';
        assessment_type: 'practice' | 'pre' | 'post';
        assessment_name: string;
        score: number;
        total_questions: number;
        percentage: number;
        issued_date_ist: string;
        recipient_name: string | null;
        consent_public_display: boolean;
        certificate_language: 'en' | 'kn' | 'hi';
        identity_note: string;
      };
      verification_url: string;
      is_local_verification: boolean;
      qr_data_url: string;
    }>('/certificates/issue', payload).then((r) => r.data),

  verifyCertificate: (certificateId: string, lang: 'en' | 'kn' | 'hi' = 'en') =>
    apiClient.get<{
      status: 'valid' | 'revoked' | 'not_found' | 'unavailable';
      certificate?: {
        certificate_id: string;
        status: 'valid' | 'revoked';
        assessment_type?: 'practice' | 'pre' | 'post';
        assessment_name: string;
        score?: number;
        total_questions?: number;
        percentage?: number;
        issued_date_ist: string;
        recipient_name?: string | null;
        consent_public_display?: boolean;
        certificate_language?: string;
        identity_note?: string;
      };
      error?: string;
    }>(`/certificates/${encodeURIComponent(certificateId)}`, { params: { lang } }).then((r) => r.data),

  updateCertificateConsent: (
    certificateId: string,
    payload: { attempt_token?: string; consent_public_display: boolean; recipient_name?: string },
  ) =>
    apiClient.post(`/certificates/${encodeURIComponent(certificateId)}/consent`, payload).then((r) => r.data),

  getSimulator: (params: { difficulty?: string; category?: string } = {}) =>
    apiClient.get<{
      total: number;
      categories: string[];
      scenarios: ScamScenario[];
    }>('/simulator', { params }).then((r) => r.data),

  submitSimulatorResult: (correct_count: number, total_scenarios: number) =>
    apiClient.post<{
      recorded: boolean;
      percentage: number;
      badge: string;
    }>('/simulator/result', { correct_count, total_scenarios }).then((r) => r.data),

  getAwareness: (params: { category?: string; q?: string } = {}) =>
    apiClient.get<{
      total: number;
      categories: string[];
      articles: Article[];
    }>('/awareness', { params }).then((r) => r.data),

  getStatistics: (range: string = 'all', data_scope: 'real' | 'demo' | 'all' = 'real', campaign: string = 'all') =>
    apiClient.get<StatisticsResponse>('/statistics', {
      params: { range, data_scope, campaign },
    }).then((r) => r.data),

  exportStatisticsCsv: async (range: string, data_scope: 'real' | 'demo' | 'all', campaign: string) => {
    const res = await apiClient.get('/statistics/export/csv', {
      params: { range, data_scope, campaign },
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'text/csv;charset=utf-8;' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `cybershield-statistics-${range}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  exportStatisticsPdf: async (range: string, data_scope: 'real' | 'demo' | 'all', campaign: string, lang: string) => {
    const res = await apiClient.get('/statistics/export/pdf', {
      params: { range, data_scope, campaign, lang },
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `cybershield-statistics-${range}-${lang}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },

  downloadPdfReport: async (assessment: RiskAssessment) => {
    const res = await apiClient.post('/report/pdf', assessment, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = 'cybershield-risk-report.pdf';
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  },
};
