import React, { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Bell,
  Camera,
  HardDrive,
  Info,
  Loader2,
  MapPin,
  MessageSquare,
  Mic,
  Monitor,
  ShieldAlert,
  Smartphone,
  Trash2,
  Users,
  Accessibility,
  Lock,
} from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

const HIGH_SENSITIVITY_PERMS = [
  { id: 'accessibility', icon: Accessibility, level: 'high' as const },
  { id: 'device_admin', icon: Lock, level: 'high' as const },
  { id: 'sms', icon: MessageSquare, level: 'high' as const },
  { id: 'notification_access', icon: Bell, level: 'medium' as const },
  { id: 'screen_recording', icon: Monitor, level: 'high' as const },
];

const GENERAL_PERMS = [
  { id: 'camera', icon: Camera, level: 'low' as const },
  { id: 'microphone', icon: Mic, level: 'low' as const },
  { id: 'contacts', icon: Users, level: 'medium' as const },
  { id: 'location', icon: MapPin, level: 'medium' as const },
  { id: 'storage', icon: HardDrive, level: 'low' as const },
];

export const AppCheckerPanel: React.FC = () => {
  const { t } = useTranslation();
  const [appName, setAppName] = useState('');
  const [downloadUrl, setDownloadUrl] = useState('');
  const [source, setSource] = useState('whatsapp');
  const [permissions, setPermissions] = useState<string[]>([]);
  const [description, setDescription] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const togglePerm = (id: string) => {
    setPermissions((prev) =>
      prev.includes(id) ? prev.filter((p) => p !== id) : [...prev, id],
    );
  };

  // Purely informational UI alert for classic risky combinations (backend scoring unchanged)
  const riskyComboDetected = useMemo(() => {
    const has = (id: string) => permissions.includes(id);
    const combos: string[] = [];
    if (has('sms') && (has('accessibility') || has('notification_access'))) {
      combos.push(t('scanUi.appComboOtp'));
    }
    if (has('device_admin') && (has('accessibility') || has('sms'))) {
      combos.push(t('scanUi.appComboLock'));
    }
    if (
      source !== 'play_store' &&
      (has('accessibility') || has('device_admin') || has('screen_recording'))
    ) {
      combos.push(t('scanUi.appComboSideload'));
    }
    return combos;
  }, [permissions, source, t]);

  const loadSuspiciousDemo = () => {
    setAppName('Wedding Invite Card Viewer');
    setSource('whatsapp');
    setDownloadUrl('http://example-invite.xyz/Wedding_2026.apk');
    setPermissions(['sms', 'accessibility', 'notification_access']);
    setDescription(
      'Caller asked me to disable Play Protect and install from unknown sources to view photos.',
    );
    setResult(null);
    setError(null);
  };

  const resetForm = () => {
    setAppName('');
    setDownloadUrl('');
    setSource('whatsapp');
    setPermissions([]);
    setDescription('');
    setResult(null);
    setError(null);
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await api.checkApp({
        app_name: appName,
        download_url: downloadUrl,
        source,
        permissions,
        description,
      });
      setResult(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const renderPermItem = (
    p: { id: string; icon: React.ComponentType<{ className?: string }>; level: 'high' | 'medium' | 'low' },
  ) => {
    const checked = permissions.includes(p.id);
    const Icon = p.icon;
    const badgeCls =
      p.level === 'high'
        ? 'bg-red-500/15 text-red-600 dark:text-red-400'
        : p.level === 'medium'
          ? 'bg-amber-500/15 text-amber-700 dark:text-amber-400'
          : 'bg-slate-500/15 text-cs-muted';

    return (
      <label
        key={p.id}
        className={`flex cursor-pointer items-start gap-2.5 rounded-xl border p-3 text-xs transition ${
          checked
            ? p.level === 'high'
              ? 'border-red-500/50 bg-red-500/10'
              : 'border-cs-accent bg-cs-accent/10'
            : 'border-cs-border bg-cs-bg-secondary hover:border-cs-accent/40'
        }`}
      >
        <input
          type="checkbox"
          checked={checked}
          onChange={() => togglePerm(p.id)}
          className="mt-0.5 h-4 w-4 shrink-0 rounded accent-blue-500"
        />
        <Icon className="mt-0.5 h-4 w-4 shrink-0 text-cs-muted" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-1.5">
            <span className="font-semibold text-cs-text">{t(`scanUi.perms.${p.id}.label`)}</span>
            <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${badgeCls}`}>
              {t(`scanUi.sensitivity.${p.level}`)}
            </span>
          </div>
          <span className="mt-0.5 block text-cs-muted">{t(`scanUi.perms.${p.id}.hint`)}</span>
        </div>
      </label>
    );
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleAnalyze} className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-500/10 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400">
              <Smartphone className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-heading text-xl font-bold text-cs-text">
                {t('scanners.app.title')}
              </h2>
              <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
                {t('scanners.app.desc')}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={loadSuspiciousDemo} className="cs-btn-secondary py-1.5 text-xs">
              {t('scanUi.loadApkExample')}
            </button>
            <button type="button" onClick={resetForm} className="cs-btn-secondary py-1.5 text-xs">
              <Trash2 className="h-3.5 w-3.5" /> {t('common.clear')}
            </button>
          </div>
        </div>

        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-xs leading-relaxed text-cs-text">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" />
          <span>{t('scannerUi.appNote')}</span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-cs-text">{t('scanUi.appNameLabel')}</label>
            <input
              type="text"
              value={appName}
              onChange={(e) => setAppName(e.target.value)}
              placeholder={t('scanUi.appNamePlaceholder')}
              className="cs-input text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-cs-text">{t('scanUi.appSourceLabel')}</label>
            <select value={source} onChange={(e) => setSource(e.target.value)} className="cs-input text-sm">
              <option value="play_store">{t('scanUi.sources.play_store')}</option>
              <option value="whatsapp">{t('scanUi.sources.whatsapp')}</option>
              <option value="telegram">{t('scanUi.sources.telegram')}</option>
              <option value="sms">{t('scanUi.sources.sms')}</option>
              <option value="email">{t('scanUi.sources.email')}</option>
              <option value="browser_apk">{t('scanUi.sources.browser_apk')}</option>
              <option value="third_party_store">{t('scanUi.sources.third_party_store')}</option>
              <option value="unknown">{t('scanUi.sources.unknown')}</option>
            </select>
          </div>
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-cs-text">{t('scanUi.appUrlLabel')}</label>
          <input
            type="text"
            value={downloadUrl}
            onChange={(e) => setDownloadUrl(e.target.value)}
            placeholder="https://example.com/app.apk"
            className="cs-input font-mono text-sm"
            autoComplete="off"
            spellCheck={false}
          />
        </div>

        {/* Grouped Permissions */}
        <div className="space-y-4 border-t border-cs-border pt-4">
          <div className="space-y-2">
            <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-red-600 dark:text-red-400">
              <ShieldAlert className="h-3.5 w-3.5" />
              {t('scanUi.permGroupSensitive')}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {HIGH_SENSITIVITY_PERMS.map(renderPermItem)}
            </div>
          </div>

          <div className="space-y-2">
            <p className="text-xs font-bold uppercase tracking-wider text-cs-muted">
              {t('scanUi.permGroupGeneral')}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {GENERAL_PERMS.map(renderPermItem)}
            </div>
          </div>

          {riskyComboDetected.length > 0 && (
            <div className="space-y-1.5 rounded-xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs text-cs-text">
              <p className="flex items-center gap-1.5 font-bold text-red-600 dark:text-red-400">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                {t('scanUi.appComboTitle')}
              </p>
              <ul className="list-disc space-y-1 pl-5 text-cs-muted">
                {riskyComboDetected.map((msg, i) => (
                  <li key={i}>{msg}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-cs-text">{t('scanUi.appDescLabel')}</label>
          <textarea
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder={t('scanUi.appDescPlaceholder')}
            className="cs-input text-sm leading-relaxed"
          />
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-400"
          >
            {error}
          </p>
        )}

        <button type="submit" disabled={loading} className="cs-btn-primary w-full py-3 sm:w-auto">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Smartphone className="h-4 w-4" />}
          {loading ? t('scannerUi.scanning') : t('scannerUi.checkAppBtn')}
        </button>
      </form>

      {result && <RiskResultCard assessment={result} onReset={() => setResult(null)} />}
    </div>
  );
};
