export interface RiskIndicator {
  rule_id: string;
  title: string;
  weight: number;
  severity: 'low' | 'medium' | 'high';
  explanation: string;
  evidence?: string;
}

export interface RiskAssessment {
  risk_score: number | null;
  risk_level: 'Low Risk' | 'Medium Risk' | 'High Risk' | 'Unable to Assess';
  suspected_category: string;
  indicators: RiskIndicator[];
  recommendations: string[];
  limitations: string;
  input_type: string;
  metadata?: Record<string, any>;
  disclaimer?: string;
}

export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  database_connected: boolean;
  capabilities: {
    ocr: {
      available: boolean;
      installed_languages: string[];
      missing_cybershield_langs?: string[];
      reason?: string;
    };
    audio_transcription: {
      available: boolean;
      ffmpeg_installed: boolean;
      configured_model: string;
      multilingual?: boolean;
      reason?: string;
    };
    translation?: {
      available: boolean;
      repo_id?: string;
      supported_pairs?: string[];
      offline?: boolean;
      reason?: string;
    };
    qr_opencv: { available: boolean };
    gemini_ai_chatbot: {
      enabled: boolean;
      configured?: boolean;
      connected?: boolean;
      mode?: 'gemini_ai' | 'local_faq';
      model?: string | null;
      adult_testing_only?: boolean;
      faq_count?: number;
      fallback: string;
    };
  };
}

export interface ArticleTranslation {
  category?: string;
  title?: string;
  summary?: string;
  example?: string;
  warning_signs?: string[];
  prevention?: string[];
  if_affected?: string[];
}

export interface Article {
  id: number;
  slug: string;
  title: string;
  category: string;
  language: string;
  source_url?: string;
  summary: string;
  example: string;
  warning_signs: string[];
  prevention: string[];
  if_affected: string[];
  translations?: Record<string, ArticleTranslation>;
}

export interface QuizQuestionTranslation {
  category?: string;
  question?: string;
  options?: string[];
  explanation?: string;
}

export interface QuizQuestion {
  id: number;
  question_key: string;
  question_bank?: 'practice' | 'pre' | 'post';
  question: string;
  options: string[];
  correct_answer: number;
  explanation: string;
  difficulty: 'beginner' | 'intermediate' | 'advanced';
  category: string;
  translations?: Record<string, QuizQuestionTranslation>;
}

export interface QuizComparison {
  session_code: string;
  pre_score: number;
  pre_total: number;
  pre_percentage: number;
  post_score: number;
  post_total: number;
  post_percentage: number;
  improvement: number;
  trend: 'positive' | 'negative' | 'zero';
  pre_weak_topics: string[];
  post_weak_topics: string[];
}

export interface ScamScenarioTranslation {
  category?: string;
  title?: string;
  channel?: string;
  sender?: string;
  situation?: string;
  messages?: string[];
  options?: string[];
  explanation?: string;
}

export interface ScamScenario {
  id: number;
  scenario_key: string;
  category: string;
  difficulty: 'beginner' | 'intermediate' | 'advanced';
  title: string;
  channel: string;
  sender: string;
  situation: string;
  messages: { from: 'scammer' | 'user'; text: string }[];
  options: string[];
  correct_answer: number;
  explanation: string;
  translations?: Record<string, ScamScenarioTranslation>;
}

export interface StatisticsResponse {
  range: string;
  data_scope?: 'real' | 'demo' | 'all';
  campaign?: string;
  campaigns?: string[];
  include_demo: boolean;
  has_demo_data: boolean;
  demo_scan_count?: number;
  demo_quiz_count?: number;
  generated_at?: string;
  totals: {
    total_scans: number;
    high_risk: number;
    medium_risk: number;
    low_risk: number;
    suspected_scam_scans?: number;
    normal_or_educational_scans?: number;
    suspected_phishing: number;
    suspected_digital_arrest: number;
    suspicious_apps: number;
    message_scans?: number;
    url_scans?: number;
    digital_arrest_scans?: number;
    app_scans?: number;
    qr_scans: number;
    screenshot_scans: number;
    audio_scans: number;
    completed_quizzes: number;
    average_quiz_score: number | null;
    paired_sessions_count?: number;
    average_awareness_improvement: number | null;
  };
  charts: {
    risk_distribution: Record<string, number>;
    risk_percentages?: Record<string, number>;
    categories: { label: string; count: number; percentage?: number }[];
    normal_categories?: { label: string; count: number; percentage?: number }[];
    daily_scans: { date: string; iso_date?: string; count: number }[];
    scanner_usage: Record<string, number>;
    scanner_percentages?: Record<string, number>;
    quiz_by_difficulty: Record<string, number>;
    pre_vs_post: {
      pre_avg: number | null;
      post_avg: number | null;
      pre_count: number;
      post_count: number;
      paired_count?: number;
      paired_pre_avg?: number | null;
      paired_post_avg?: number | null;
      improvement_pp?: number | null;
    };
  };
  note: string;
}
