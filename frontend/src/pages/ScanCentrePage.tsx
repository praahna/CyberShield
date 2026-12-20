import React, { Suspense, lazy } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  Image as ImageIcon,
  Link2,
  MessageSquareWarning,
  Mic,
  QrCode,
  ShieldAlert,
  Smartphone,
} from 'lucide-react';
import { MessageScannerPanel } from '../components/scanners/MessageScannerPanel';

const UrlScannerPanel = lazy(() =>
  import('../components/scanners/UrlScannerPanel').then((m) => ({ default: m.UrlScannerPanel })),
);
const DigitalArrestPanel = lazy(() =>
  import('../components/scanners/DigitalArrestPanel').then((m) => ({ default: m.DigitalArrestPanel })),
);
const AppCheckerPanel = lazy(() =>
  import('../components/scanners/AppCheckerPanel').then((m) => ({ default: m.AppCheckerPanel })),
);
const ScreenshotScannerPanel = lazy(() =>
  import('../components/scanners/ScreenshotScannerPanel').then((m) => ({ default: m.ScreenshotScannerPanel })),
);
const QrScannerPanel = lazy(() =>
  import('../components/scanners/QrScannerPanel').then((m) => ({ default: m.QrScannerPanel })),
);
const VoiceScannerPanel = lazy(() =>
  import('../components/scanners/VoiceScannerPanel').then((m) => ({ default: m.VoiceScannerPanel })),
);

const ScannerFallback: React.FC = () => (
  <div className="cs-card flex min-h-[220px] items-center justify-center p-8" role="status" aria-live="polite">
    <div className="h-7 w-7 animate-spin rounded-full border-2 border-cs-border border-t-cs-cyan" />
    <span className="sr-only">Loading scanner…</span>
  </div>
);

const TABS = [
  {
    id: 'message',
    labelKey: 'scanCentre.tabs.message',
    icon: MessageSquareWarning,
    iconColor: 'text-blue-600 dark:text-blue-400',
  },
  {
    id: 'url',
    labelKey: 'scanCentre.tabs.url',
    icon: Link2,
    iconColor: 'text-cyan-700 dark:text-cyan-400',
  },
  {
    id: 'digital-arrest',
    labelKey: 'scanCentre.tabs.digitalArrest',
    icon: ShieldAlert,
    iconColor: 'text-red-600 dark:text-red-400',
  },
  {
    id: 'app',
    labelKey: 'scanCentre.tabs.app',
    icon: Smartphone,
    iconColor: 'text-amber-700 dark:text-amber-400',
  },
  {
    id: 'screenshot',
    labelKey: 'scanCentre.tabs.screenshot',
    icon: ImageIcon,
    iconColor: 'text-violet-600 dark:text-violet-400',
  },
  {
    id: 'qr',
    labelKey: 'scanCentre.tabs.qr',
    icon: QrCode,
    iconColor: 'text-emerald-700 dark:text-emerald-400',
  },
  {
    id: 'voice',
    labelKey: 'scanCentre.tabs.voice',
    icon: Mic,
    iconColor: 'text-sky-700 dark:text-sky-400',
  },
] as const;

type TabId = (typeof TABS)[number]['id'];

export const ScanCentrePage: React.FC = () => {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const raw = params.get('tab') as TabId | null;
  const active: TabId = TABS.some((tab) => tab.id === raw) ? (raw as TabId) : 'message';

  const handleTabKeyDown = (e: React.KeyboardEvent, idx: number) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      setParams({ tab: TABS[(idx + 1) % TABS.length].id });
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      setParams({ tab: TABS[(idx - 1 + TABS.length) % TABS.length].id });
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6 sm:py-10">
      <div className="space-y-1.5">
        <h1 className="font-heading text-3xl font-extrabold tracking-tight text-cs-text sm:text-4xl">
          {t('scanCentre.title')}
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-cs-muted">
          {t('scanCentre.subtitle')}
        </p>
      </div>

      {/* Responsive non-clipping 7-scanner selector */}
      <div
        role="tablist"
        aria-label={t('scanCentre.title')}
        className="grid grid-cols-2 gap-2 rounded-2xl border border-cs-border bg-cs-bg-secondary p-2 sm:grid-cols-4 lg:grid-cols-7"
      >
        {TABS.map((tab, idx) => {
          const isActive = active === tab.id;
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              id={`scan-tab-${tab.id}`}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-controls={`scan-panel-${tab.id}`}
              onClick={() => setParams({ tab: tab.id })}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
              className={`relative flex min-h-[64px] flex-col items-center justify-center gap-1.5 rounded-xl border px-2.5 py-2.5 text-center text-xs font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70 ${
                isActive
                  ? 'border-cs-cyan/40 bg-cs-card text-cs-text shadow-sm after:absolute after:bottom-1 after:left-4 after:right-4 after:h-0.5 after:rounded-full after:bg-cs-cyan'
                  : 'border-transparent text-cs-muted hover:bg-cs-card/70 hover:text-cs-text'
              }`}
            >
              <Icon className={`h-4 w-4 shrink-0 ${isActive ? tab.iconColor : 'opacity-80'}`} />
              <span className="leading-tight break-words">{t(tab.labelKey)}</span>
            </button>
          );
        })}
      </div>

      {/* Active Scanner Panel */}
      <div
        id={`scan-panel-${active}`}
        role="tabpanel"
        aria-labelledby={`scan-tab-${active}`}
      >
        <Suspense fallback={<ScannerFallback />}>
          {active === 'message' && <MessageScannerPanel />}
          {active === 'url' && <UrlScannerPanel />}
          {active === 'digital-arrest' && <DigitalArrestPanel />}
          {active === 'app' && <AppCheckerPanel />}
          {active === 'screenshot' && <ScreenshotScannerPanel />}
          {active === 'qr' && <QrScannerPanel />}
          {active === 'voice' && <VoiceScannerPanel />}
        </Suspense>
      </div>
    </div>
  );
};
