import React, { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  CheckCircle2,
  Languages,
  Loader2,
  Mic,
  RefreshCw,
  Shield,
  Square,
  Trash2,
  Upload,
  XCircle,
} from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import { useApp } from '../../contexts/AppContext';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';
import { SpeakButton } from '../SpeakButton';

interface ReliabilityMeta {
  status: 'success' | 'review_required' | 'unreliable' | 'no_speech';
  reliability_score: number;
  warnings: string[];
  repetition_detected?: boolean;
  script_consistent?: boolean;
}

const LANG_LABEL: Record<string, string> = {
  auto: 'Auto Detect',
  en: 'English',
  kn: 'ಕನ್ನಡ',
  hi: 'हिंदी',
};

function formatTimer(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export const VoiceScannerPanel: React.FC = () => {
  const { t } = useTranslation();
  const { health, language: siteLanguage } = useApp();
  const fileRef = useRef<HTMLInputElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const timerRef = useRef<number | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [audioName, setAudioName] = useState('recording.webm');
  const [audioUrl, setAudioUrl] = useState<string | null>(null);

  // Language selection: Auto Detect (default), English, Kannada, Hindi
  const [spokenLang, setSpokenLang] = useState<'auto' | 'en' | 'kn' | 'hi'>('auto');
  // Separate translation target selector (defaults to website language)
  const [targetLang, setTargetLang] = useState<'en' | 'kn' | 'hi'>(siteLanguage);

  const [detectedLang, setDetectedLang] = useState<string | null>(null);
  const [detectedProb, setDetectedProb] = useState<number | null>(null);
  const [autoDetectedFlag, setAutoDetectedFlag] = useState(false);
  const [modelUsed, setModelUsed] = useState<string | null>(null);

  const [transcript, setTranscript] = useState('');
  const [translatedText, setTranslatedText] = useState('');
  const [translationError, setTranslationError] = useState<string | null>(null);
  const [reliability, setReliability] = useState<ReliabilityMeta | null>(null);
  const [unreliableMsg, setUnreliableMsg] = useState<string | null>(null);

  const [transcribing, setTranscribing] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const whisperAvailable = health?.capabilities.audio_transcription.available;
  const translationAvailable = health?.capabilities.translation?.available;

  useEffect(() => {
    setTargetLang(siteLanguage);
  }, [siteLanguage]);

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      if (recorderRef.current?.state === 'recording') recorderRef.current.stop();
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  const stopRecording = () => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state === 'recording') {
      recorderRef.current.stop();
    }
    setRecording(false);
  };

  const resetTranscriptState = () => {
    setTranscript('');
    setTranslatedText('');
    setTranslationError(null);
    setDetectedLang(null);
    setDetectedProb(null);
    setReliability(null);
    setUnreliableMsg(null);
    setResult(null);
    setError(null);
  };

  const startRecording = async () => {
    resetTranscriptState();
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setError(t('scanUi.voiceMicUnsupported'));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunksRef.current = [];
      const rec = new MediaRecorder(stream);
      recorderRef.current = rec;
      rec.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      rec.onstop = () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        if (audioUrl) URL.revokeObjectURL(audioUrl);
        setAudioBlob(blob);
        setAudioName('voice-note.webm');
        setAudioUrl(URL.createObjectURL(blob));
      };
      rec.start();
      setRecording(true);
      setSeconds(0);
      timerRef.current = window.setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= 60) {
            stopRecording();
            return 60;
          }
          return s + 1;
        });
      }, 1000);
    } catch {
      setError(t('scanUi.voiceMicDenied'));
    }
  };

  const pickAudio = (file: File | null) => {
    if (!file) return;
    resetTranscriptState();
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioBlob(file);
    setAudioName(file.name);
    setAudioUrl(URL.createObjectURL(file));
  };

  const deleteAudio = () => {
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioBlob(null);
    setAudioUrl(null);
    setSeconds(0);
    if (fileRef.current) fileRef.current.value = '';
  };

  const handleTranscribe = async (overrideLang?: 'auto' | 'en' | 'kn' | 'hi') => {
    if (!audioBlob) return;
    const langToUse = overrideLang ?? spokenLang;
    if (overrideLang) setSpokenLang(overrideLang);
    setTranscribing(true);
    setError(null);
    setUnreliableMsg(null);
    setTranslationError(null);
    setResult(null);
    setReliability(null);
    setTranslatedText('');

    try {
      const data = await api.transcribeAudio(audioBlob, langToUse, targetLang, audioName);
      setTranscript(data.transcript || '');
      setDetectedLang(data.detected_language || null);
      setDetectedProb(data.language_probability ?? null);
      setAutoDetectedFlag(Boolean(data.auto_detected));
      setModelUsed(data.model_used || null);

      const rel = data.reliability || {};
      setReliability({
        status: data.transcription_status || rel.status || 'success',
        reliability_score: rel.reliability_score ?? 0,
        warnings: rel.warnings || [],
        repetition_detected: rel.repetition_detected,
        script_consistent: rel.script_consistent,
      });

      if (data.unreliable_message) {
        setUnreliableMsg(data.unreliable_message);
      }

      if (data.translation) {
        if (data.translation.ok) {
          setTranslatedText(data.translation.translated_text || '');
        } else {
          setTranslationError(data.translation.error || t('scanUi.voiceTransErr'));
        }
      }
    } catch (err: any) {
      const resp = err?.response?.data;
      if (resp?.no_speech) {
        setTranscript('');
        setTranslatedText('');
        setResult(null);
        setReliability({ status: 'no_speech', reliability_score: 0, warnings: [] });
        setError(resp.error || t('scanUi.voiceNoSpeech'));
      } else if (resp?.unreliable || resp?.transcription_status === 'unreliable') {
        // NEVER classify uncertain/unreliable transcription as safe or show a score
        setTranscript('');
        setTranslatedText('');
        setResult(null);
        setDetectedLang(resp.detected_language || null);
        setDetectedProb(resp.language_probability ?? null);
        setModelUsed(resp.model_used || null);
        setUnreliableMsg(resp.error || t('scanUi.voiceUnreliableDefault'));
        setReliability({
          status: 'unreliable',
          reliability_score: resp.reliability?.reliability_score ?? 0,
          warnings: resp.reliability?.warnings || [],
          repetition_detected: resp.reliability?.repetition_detected,
          script_consistent: resp.reliability?.script_consistent,
        });
      } else {
        setError(extractErrorMessage(err, t('scanUi.voiceFailDefault')));
      }
    } finally {
      setTranscribing(false);
    }
  };

  const handleManualTranslate = async () => {
    if (!transcript.trim()) return;
    const src =
      detectedLang && ['en', 'kn', 'hi'].includes(detectedLang)
        ? detectedLang
        : spokenLang !== 'auto'
          ? spokenLang
          : 'en';
    setTranslating(true);
    setTranslationError(null);
    try {
      const res = await api.translateText(transcript, src, targetLang);
      if (res.ok) {
        setTranslatedText(res.translated_text);
      } else {
        setTranslationError(res.error || t('scanUi.voiceTransErr'));
      }
    } catch (err) {
      setTranslationError(extractErrorMessage(err, t('scanUi.voiceTransErr')));
    } finally {
      setTranslating(false);
    }
  };

  const handleAnalyze = async () => {
    if (!transcript.trim()) {
      setError(t('scanUi.voiceTranscriptRequired'));
      return;
    }
    setAnalyzing(true);
    setError(null);
    try {
      // Analyses BOTH original and translated transcripts without double-counting rule_ids
      const res = await api.scanMessage(
        transcript,
        'audio',
        translatedText.trim() || undefined,
      );
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const relBarColor =
    (reliability?.reliability_score ?? 0) >= 70
      ? 'bg-emerald-500'
      : (reliability?.reliability_score ?? 0) >= 45
        ? 'bg-amber-500'
        : 'bg-red-500';

  return (
    <div className="space-y-6">
      <div className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-500/10 text-sky-700 dark:bg-sky-500/15 dark:text-sky-400">
            <Mic className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-heading text-xl font-bold text-cs-text">
              {t('scanners.voice.title')}
            </h2>
            <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
              {t('scanners.voice.desc')}
            </p>
          </div>
        </div>

        {whisperAvailable === false && (
          <div className="space-y-1 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-cs-text">
            <p className="flex items-center gap-2 font-bold text-amber-700 dark:text-amber-400">
              <AlertTriangle className="h-4 w-4 shrink-0" /> {t('scanUi.voiceUnavailableTitle')}
            </p>
            <p className="text-cs-muted">{t('scanUi.voiceUnavailableDesc')}</p>
          </div>
        )}

        {/* Language Selectors */}
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <label className="text-xs font-semibold text-cs-muted">
              {t('scanUi.voiceSpokenLabel')}
            </label>
            <select
              aria-label={t('scanUi.voiceSpokenLabel')}
              value={spokenLang}
              onChange={(e) => setSpokenLang(e.target.value as 'auto' | 'en' | 'kn' | 'hi')}
              className="cs-input py-2.5 text-xs font-semibold"
            >
              <option value="auto">{t('scanUi.autoDetect')}</option>
              <option value="en">English (en)</option>
              <option value="kn">Kannada (kn)</option>
              <option value="hi">Hindi (hi)</option>
            </select>
          </div>

          <div className="space-y-1">
            <label className="flex items-center gap-1.5 text-xs font-semibold text-cs-muted">
              <Languages className="h-3.5 w-3.5 text-cs-cyan" /> {t('scanUi.voiceTargetLabel')}
            </label>
            <select
              aria-label={t('scanUi.voiceTargetLabel')}
              value={targetLang}
              onChange={(e) => setTargetLang(e.target.value as 'en' | 'kn' | 'hi')}
              className="cs-input py-2.5 text-xs font-semibold"
            >
              <option value="en">English</option>
              <option value="kn">Kannada (ಕನ್ನಡ)</option>
              <option value="hi">Hindi (हिंदी)</option>
            </select>
          </div>
        </div>

        {/* Recording & Upload Surface */}
        <div className="flex flex-col gap-3 rounded-2xl border border-cs-border bg-cs-bg-secondary p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-2.5">
            {!recording ? (
              <button type="button" onClick={startRecording} className="cs-btn-primary text-xs">
                <Mic className="h-4 w-4" />
                {audioUrl ? t('scanUi.voiceRecordAgain') : t('scanUi.voiceRecordBtn')}
              </button>
            ) : (
              <button type="button" onClick={stopRecording} className="cs-btn-danger text-xs">
                <Square className="h-4 w-4" /> {t('scanUi.voiceStopBtn')}
              </button>
            )}
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="cs-btn-secondary text-xs"
            >
              <Upload className="h-4 w-4" /> {t('scanUi.voiceUploadBtn')}
            </button>
            <input
              ref={fileRef}
              type="file"
              accept=".mp3,.wav,.m4a,.ogg,.webm,audio/*"
              className="hidden"
              onChange={(e) => pickAudio(e.target.files?.[0] ?? null)}
            />
          </div>

          <div className="inline-flex items-center gap-2 rounded-lg border border-cs-border bg-cs-card px-3 py-1.5 font-mono text-xs font-semibold tabular-nums text-cs-text">
            {recording && (
              <span className="h-2.5 w-2.5 rounded-full bg-red-500 motion-safe:animate-pulse" />
            )}
            <span>{formatTimer(seconds)} / 01:00</span>
            <span className="font-sans text-[10px] font-bold uppercase tracking-wider text-cs-muted">
              {recording
                ? t('scanUi.voiceStateRecording')
                : transcribing
                  ? t('scanUi.voiceStateProcessing')
                  : reliability
                    ? t('scanUi.voiceStateDone')
                    : t('scanUi.voiceStateReady')}
            </span>
          </div>
        </div>

        {/* Audio Preview & Transcription Trigger */}
        {audioUrl && (
          <div className="space-y-3 rounded-2xl border border-cs-border bg-cs-bg-secondary/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-cs-muted">
              <span className="truncate font-semibold text-cs-text">{audioName}</span>
            </div>
            <audio controls src={audioUrl} className="w-full" />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleTranscribe()}
                disabled={transcribing}
                className="cs-btn-primary text-xs"
              >
                {transcribing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : reliability ? (
                  <RefreshCw className="h-4 w-4" />
                ) : (
                  <Mic className="h-4 w-4" />
                )}
                {transcribing
                  ? t('scanUi.voiceProcessingBtn')
                  : reliability
                    ? t('scanUi.voiceRetryBtn')
                    : t('scanUi.voiceGenerateBtn')}
              </button>
              <button
                type="button"
                onClick={startRecording}
                disabled={transcribing}
                className="cs-btn-secondary text-xs"
              >
                <Mic className="h-4 w-4" /> {t('scanUi.voiceRecordAgain')}
              </button>
              <button type="button" onClick={deleteAudio} className="cs-btn-secondary text-xs">
                <Trash2 className="h-4 w-4" /> {t('scanUi.voiceDeleteBtn')}
              </button>
            </div>
            {transcribing && (
              <p className="text-[11px] text-cs-cyan">
                {t('scanUi.voiceProcessingHint', {
                  model: health?.capabilities.audio_transcription.configured_model || 'medium',
                })}
              </p>
            )}
          </div>
        )}

        {/* Clearly Separated Metrics: 1) Language Detection Confidence  2) Transcription Reliability */}
        {reliability && reliability.status !== 'no_speech' && (
          <div
            className={`space-y-3 rounded-2xl border p-4 text-xs ${
              reliability.status === 'success'
                ? 'border-emerald-500/40 bg-emerald-500/10'
                : reliability.status === 'review_required'
                  ? 'border-amber-500/40 bg-amber-500/10'
                  : 'border-red-500/40 bg-red-500/10'
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-bold text-cs-text">
                {reliability.status === 'success' && (
                  <>
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                    {t('scanUi.voiceRelSuccess')}
                  </>
                )}
                {reliability.status === 'review_required' && (
                  <>
                    <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                    {t('scanUi.voiceRelReview')}
                  </>
                )}
                {reliability.status === 'unreliable' && (
                  <>
                    <XCircle className="h-4 w-4 text-red-600 dark:text-red-400" />
                    {t('scanUi.voiceRelUnreliable')}
                  </>
                )}
              </span>
              {modelUsed && (
                <span className="rounded-full border border-cs-border bg-cs-card px-2.5 py-0.5 font-mono text-[10px] text-cs-muted">
                  {modelUsed}
                </span>
              )}
            </div>

            {unreliableMsg && (
              <p className="text-sm font-medium text-cs-text">{unreliableMsg}</p>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              {/* Metric 1: Language Detection Confidence */}
              <div className="rounded-xl border border-cs-border bg-cs-card p-3">
                <p className="text-[11px] font-medium text-cs-muted">
                  {t('scanUi.voiceLangConfTitle')}
                </p>
                <p className="mt-1 font-heading text-sm font-bold text-cs-cyan">
                  {detectedLang ? LANG_LABEL[detectedLang] || detectedLang : LANG_LABEL[spokenLang]}
                  {autoDetectedFlag && detectedProb
                    ? ` · ${detectedProb.toFixed(0)}%`
                    : ''}
                </p>
              </div>

              {/* Metric 2: Transcription Reliability (distinct from scam risk score) */}
              <div className="rounded-xl border border-cs-border bg-cs-card p-3">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-cs-muted">
                    {t('scanUi.voiceRelMetricTitle')}
                  </span>
                  <span className="font-bold tabular-nums text-cs-text">
                    {reliability.reliability_score.toFixed(1)}%
                  </span>
                </div>
                <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-cs-bg-secondary">
                  <div
                    className={`h-full transition-all ${relBarColor}`}
                    style={{
                      width: `${Math.min(100, Math.max(0, reliability.reliability_score))}%`,
                    }}
                  />
                </div>
              </div>
            </div>

            {reliability.warnings.length > 0 && (
              <ul className="list-disc space-y-1 pl-5 text-cs-muted">
                {reliability.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            )}

            {/* Quick language override buttons */}
            {audioBlob && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
                <span className="text-cs-muted">{t('scanUi.voiceRetryAs')}</span>
                {(['en', 'kn', 'hi'] as const).map((code) => (
                  <button
                    key={code}
                    type="button"
                    disabled={transcribing}
                    onClick={() => handleTranscribe(code)}
                    className="rounded-md border border-cs-border bg-cs-card px-2.5 py-0.5 font-semibold text-cs-text transition hover:border-cs-cyan hover:text-cs-cyan"
                  >
                    {LANG_LABEL[code]}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-400"
          >
            {error}
          </p>
        )}

        {/* Dual Transcript Layout: Original + Translated */}
        <div className="grid gap-4 border-t border-cs-border pt-4 lg:grid-cols-2">
          <div className="space-y-2 rounded-2xl border border-cs-border bg-cs-bg-secondary/50 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-semibold text-cs-text">
                {t('scanUi.voiceOrigTitle')}{' '}
                {detectedLang ? `(${LANG_LABEL[detectedLang] || detectedLang})` : ''}
              </label>
              {transcript.trim() && (
                <SpeakButton
                  text={transcript}
                  lang={
                    detectedLang === 'en' || detectedLang === 'kn' || detectedLang === 'hi'
                      ? detectedLang
                      : undefined
                  }
                  label={t('home.listen')}
                  compact
                />
              )}
            </div>
            <textarea
              rows={5}
              value={transcript}
              onChange={(e) => {
                setTranscript(e.target.value);
                if (error) setError(null);
              }}
              placeholder={t('scanUi.voiceOrigPlaceholder')}
              className="cs-input bg-cs-card text-sm leading-relaxed"
            />
          </div>

          <div className="space-y-2 rounded-2xl border border-cs-border bg-cs-bg-secondary/50 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="text-xs font-semibold text-cs-text">
                {t('scanUi.voiceTransTitle', { lang: LANG_LABEL[targetLang] })}
              </label>
              <div className="flex items-center gap-1.5">
                {translatedText.trim() && (
                  <SpeakButton
                    text={translatedText}
                    lang={targetLang}
                    label={t('home.listen')}
                    compact
                  />
                )}
                <button
                  type="button"
                  disabled={!transcript.trim() || translating}
                  onClick={handleManualTranslate}
                  className="inline-flex items-center gap-1 rounded-lg border border-cs-border bg-cs-card px-2.5 py-1 text-[11px] font-semibold text-cs-text transition hover:border-cs-cyan disabled:opacity-50"
                >
                  {translating ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    <Languages className="h-3 w-3" />
                  )}
                  {t('scanUi.voiceTranslateBtn')}
                </button>
              </div>
            </div>
            <textarea
              rows={5}
              value={translatedText}
              onChange={(e) => setTranslatedText(e.target.value)}
              placeholder={
                translationAvailable === false
                  ? t('scanUi.voiceTransUnavailable')
                  : t('scanUi.voiceTransPlaceholder')
              }
              className="cs-input bg-cs-card text-sm leading-relaxed"
            />
            {translationError && (
              <p className="text-[11px] text-amber-700 dark:text-amber-400">{translationError}</p>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={handleAnalyze}
          disabled={
            analyzing ||
            !transcript.trim() ||
            reliability?.status === 'no_speech' ||
            reliability?.status === 'unreliable'
          }
          className="cs-btn-primary w-full py-3 sm:w-auto"
        >
          {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Shield className="h-4 w-4" />}
          {translatedText.trim()
            ? t('scanUi.voiceAnalyzeBothBtn')
            : t('scanUi.voiceAnalyzeBtn')}
        </button>
      </div>

      {result && (
        <RiskResultCard
          assessment={result}
          onReset={() => {
            resetTranscriptState();
            deleteAudio();
          }}
        />
      )}
    </div>
  );
};
