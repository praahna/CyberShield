import React, { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
  type TooltipItem,
} from 'chart.js';
import { Bar, Doughnut, Line } from 'react-chartjs-2';
import { BarChart3, Download, FileSpreadsheet, Info, RefreshCw } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';
import type { StatisticsResponse } from '../types';

ChartJS.register(
  ArcElement,
  BarElement,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend,
  Filler,
);

const SCANNER_ORDER = ['message', 'url', 'digital_arrest', 'app', 'screenshot', 'qr', 'audio'] as const;

export const DashboardPage: React.FC = () => {
  const { t: tr } = useTranslation();
  const { theme, language, notify } = useApp();

  const [range, setRange] = useState('all');
  const [dataScope, setDataScope] = useState<'real' | 'demo' | 'all'>('real');
  const [campaign, setCampaign] = useState('all');
  const [stats, setStats] = useState<StatisticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState<'pdf' | 'csv' | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadStats = useCallback(async () => {
    try {
      const res = await api.getStatistics(range, dataScope, campaign);
      setStats(res);
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [range, dataScope, campaign]);

  useEffect(() => {
    setLoading(true);
    loadStats();
    const timer = window.setInterval(loadStats, 30000);
    return () => window.clearInterval(timer);
  }, [loadStats]);

  const handleExport = async (kind: 'pdf' | 'csv') => {
    setExporting(kind);
    try {
      if (kind === 'pdf') {
        await api.exportStatisticsPdf(range, dataScope, campaign, language);
      } else {
        await api.exportStatisticsCsv(range, dataScope, campaign);
      }
      notify(tr('dashboard.exportOk'), 'success');
    } catch (err) {
      notify(extractErrorMessage(err, tr('dashboard.exportErr')), 'error');
    } finally {
      setExporting(null);
    }
  };

  const textColor = theme === 'dark' ? '#CBD5E1' : '#334155';
  const gridColor = theme === 'dark' ? 'rgba(148,163,184,0.12)' : 'rgba(15,23,42,0.08)';

  const makeDailyOptions = <T extends 'bar' | 'line'>() => ({
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { labels: { color: textColor } },
      tooltip: {
        callbacks: {
          title: (items: TooltipItem<T>[]) =>
            items.length ? `${items[0].label} (IST)` : '',
        },
      },
    },
    scales: {
      x: { ticks: { color: textColor }, grid: { color: gridColor } },
      y: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
    },
  });

  const percentOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { labels: { color: textColor } },
      tooltip: {
        callbacks: {
          label: (ctx: TooltipItem<'bar'>) => `${ctx.dataset.label || ''}: ${Number(ctx.parsed.y ?? 0).toFixed(1)}%`,
        },
      },
    },
    scales: {
      x: { ticks: { color: textColor }, grid: { color: gridColor } },
      y: {
        min: 0,
        max: 100,
        ticks: { color: textColor, callback: (v: string | number) => `${v}%` },
        grid: { color: gridColor },
      },
    },
  };

  const RANGES = [
    { id: 'today', label: tr('dashboard.today') },
    { id: '7d', label: tr('dashboard.last7') },
    { id: '30d', label: tr('dashboard.last30') },
    { id: 'all', label: tr('dashboard.allTime') },
  ];

  const t = stats?.totals;
  const charts = stats?.charts;
  const totalScans = t?.total_scans ?? 0;
  const isEmpty = !t || (totalScans === 0 && t.completed_quizzes === 0);

  // Strict color coding: GREEN > 0, RED < 0, NEUTRAL GREY == 0
  const imp = t?.average_awareness_improvement ?? null;
  const impColor =
    imp === null
      ? 'text-cs-muted'
      : imp > 0
        ? 'text-emerald-700 dark:text-emerald-400'
        : imp < 0
          ? 'text-red-600 dark:text-red-400'
          : 'text-slate-500 dark:text-slate-400';
  const impText =
    imp === null ? '—' : `${imp > 0 ? `+${imp.toFixed(1)}` : imp.toFixed(1)} pp`;

  const scamCats = charts?.categories || [];
  const normalCats = charts?.normal_categories || [];
  const dailyData = charts?.daily_scans || [];
  const pp = charts?.pre_vs_post;

  const horizontalCatOptions = (denom: number) => ({
    indexAxis: 'y' as const,
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx: TooltipItem<'bar'>) => {
            const val = Number(ctx.parsed.x ?? 0);
            const pct = denom > 0 ? ((val * 100) / denom).toFixed(1) : '0.0';
            return `${val} (${pct}%)`;
          },
        },
      },
    },
    scales: {
      x: { beginAtZero: true, ticks: { color: textColor, precision: 0 }, grid: { color: gridColor } },
      y: { ticks: { color: textColor, autoSkip: false }, grid: { display: false } },
    },
  });

  const scannerLabels = SCANNER_ORDER.map((k) => tr(`dashboard.scanners.${k}`));
  const scannerCounts = SCANNER_ORDER.map((k) => charts?.scanner_usage?.[k] ?? 0);
  const scannerPcts = SCANNER_ORDER.map((k) => charts?.scanner_percentages?.[k] ?? 0);

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-10 sm:px-6">
      {/* Header & Actions */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <h1 className="flex items-center gap-2.5 font-heading text-3xl font-extrabold text-cs-text sm:text-4xl">
            <BarChart3 className="h-8 w-8 shrink-0 text-cs-cyan" /> {tr('dashboard.title')}
          </h1>
          <p className="text-sm text-cs-muted">{tr('dashboard.subtitle')}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => handleExport('pdf')}
            disabled={exporting !== null}
            className="cs-btn-primary py-2 text-xs"
          >
            <Download className="h-3.5 w-3.5" />
            {exporting === 'pdf' ? tr('common.loading') : tr('dashboard.exportPdf')}
          </button>
          <button
            type="button"
            onClick={() => handleExport('csv')}
            disabled={exporting !== null}
            className="cs-btn-secondary py-2 text-xs"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" />
            {exporting === 'csv' ? tr('common.loading') : tr('dashboard.exportCsv')}
          </button>
          <button type="button" onClick={loadStats} className="cs-btn-secondary py-2 text-xs" aria-label={tr('common.retry')}>
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Filters Row */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-cs-border bg-cs-bg-secondary p-3">
        <div className="flex flex-wrap items-center gap-2">
          {RANGES.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setRange(r.id)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                range === r.id
                  ? 'bg-cs-accent text-white'
                  : 'border border-cs-border bg-cs-card text-cs-muted hover:text-cs-text'
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Data scope"
            value={dataScope}
            onChange={(e) => setDataScope(e.target.value as 'real' | 'demo' | 'all')}
            className="rounded-xl border border-cs-border bg-cs-card px-3 py-1.5 text-xs font-semibold text-cs-text"
          >
            <option value="real">{tr('dashboard.scopeReal')}</option>
            {stats?.has_demo_data && <option value="demo">{tr('dashboard.scopeDemo')}</option>}
            {stats?.has_demo_data && <option value="all">{tr('dashboard.scopeAll')}</option>}
          </select>

          <select
            aria-label="Campaign filter"
            value={campaign}
            onChange={(e) => setCampaign(e.target.value)}
            className="rounded-xl border border-cs-border bg-cs-card px-3 py-1.5 text-xs font-semibold text-cs-text"
          >
            <option value="all">{tr('dashboard.campaignAll')}</option>
            <option value="general">{tr('dashboard.campaignGeneral')}</option>
            {(stats?.campaigns || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Honest distinction note */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-cs-border bg-cs-bg-secondary px-4 py-3 text-xs text-cs-muted">
        <span className="flex items-center gap-2">
          <Info className="h-4 w-4 shrink-0 text-cs-cyan" />
          {tr('dashboard.honestNote')}
        </span>
        {stats?.generated_at && (
          <span className="font-mono text-[11px]">{stats.generated_at}</span>
        )}
      </div>

      {error && (
        <p className="rounded-xl border border-cs-danger/40 bg-cs-danger/10 p-4 text-sm text-cs-danger">
          {error}
        </p>
      )}

      {loading && !stats ? (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="cs-card h-24 animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          {/* KPI Grid */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
            {[
              { label: tr('dashboard.kpis.total'), value: totalScans, color: 'text-cs-text' },
              { label: tr('dashboard.kpis.high'), value: `${t?.high_risk ?? 0} (${charts?.risk_percentages?.['High Risk'] ?? 0}%)`, color: 'text-cs-danger' },
              { label: tr('dashboard.kpis.medium'), value: `${t?.medium_risk ?? 0} (${charts?.risk_percentages?.['Medium Risk'] ?? 0}%)`, color: 'text-cs-warning' },
              { label: tr('dashboard.kpis.low'), value: `${t?.low_risk ?? 0} (${charts?.risk_percentages?.['Low Risk'] ?? 0}%)`, color: 'text-cs-success' },
              { label: tr('dashboard.kpis.scamFlags'), value: t?.suspected_scam_scans ?? 0, color: 'text-cs-danger' },
              { label: tr('dashboard.kpis.normalSafe'), value: t?.normal_or_educational_scans ?? 0, color: 'text-cs-success' },
              { label: tr('dashboard.scanners.message'), value: t?.message_scans ?? 0, color: 'text-cs-accent' },
              { label: tr('dashboard.scanners.url'), value: t?.url_scans ?? 0, color: 'text-cs-cyan' },
              { label: tr('dashboard.scanners.digital_arrest'), value: t?.digital_arrest_scans ?? 0, color: 'text-cs-danger' },
              { label: tr('dashboard.scanners.app'), value: t?.app_scans ?? 0, color: 'text-cs-warning' },
              { label: tr('dashboard.scanners.screenshot'), value: t?.screenshot_scans ?? 0, color: 'text-purple-400' },
              { label: tr('dashboard.scanners.qr'), value: t?.qr_scans ?? 0, color: 'text-cs-cyan' },
              { label: tr('dashboard.scanners.audio'), value: t?.audio_scans ?? 0, color: 'text-cs-cyan' },
              { label: tr('dashboard.kpis.quizzes'), value: t?.completed_quizzes ?? 0, color: 'text-cs-text' },
              {
                label: tr('dashboard.kpis.improvement'),
                value: impText,
                color: impColor,
                sub: (t?.paired_sessions_count ?? 0) > 0
                  ? tr('dashboard.matchedPairs', { count: t?.paired_sessions_count })
                  : tr('dashboard.noPairs'),
              },
            ].map((k) => (
              <div key={k.label} className="cs-card p-4">
                <p className="text-[11px] font-medium text-cs-muted leading-snug">{k.label}</p>
                <p className={`mt-1 font-heading text-xl font-extrabold ${k.color}`}>{k.value}</p>
                {'sub' in k && k.sub && <p className="mt-0.5 text-[10px] text-cs-muted">{k.sub}</p>}
              </div>
            ))}
          </div>

          {isEmpty ? (
            <div className="cs-card p-10 text-center text-sm text-cs-muted">{tr('dashboard.empty')}</div>
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              {/* 1. Risk Distribution Doughnut */}
              <div className="cs-card p-6">
                <h2 className="mb-4 font-heading text-base font-bold text-cs-text">
                  {tr('dashboard.charts.riskDist')}
                </h2>
                {totalScans === 0 ? (
                  <p className="py-16 text-center text-xs text-cs-muted">{tr('dashboard.empty')}</p>
                ) : (
                  <div className="h-64">
                    <Doughnut
                      data={{
                        labels: [
                          `${tr('risk.high')} (${t?.high_risk ?? 0} • ${charts?.risk_percentages?.['High Risk'] ?? 0}%)`,
                          `${tr('risk.medium')} (${t?.medium_risk ?? 0} • ${charts?.risk_percentages?.['Medium Risk'] ?? 0}%)`,
                          `${tr('risk.low')} (${t?.low_risk ?? 0} • ${charts?.risk_percentages?.['Low Risk'] ?? 0}%)`,
                        ],
                        datasets: [
                          {
                            data: [
                              charts?.risk_distribution['High Risk'] ?? 0,
                              charts?.risk_distribution['Medium Risk'] ?? 0,
                              charts?.risk_distribution['Low Risk'] ?? 0,
                            ],
                            backgroundColor: ['#EF4444', '#F59E0B', '#22C55E'],
                            borderWidth: 0,
                          },
                        ],
                      }}
                      options={{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                          legend: { position: 'bottom', labels: { color: textColor } },
                          tooltip: {
                            callbacks: {
                              label: (ctx: TooltipItem<'doughnut'>) => {
                                const val = Number(ctx.parsed ?? 0);
                                const pct = totalScans > 0 ? ((val * 100) / totalScans).toFixed(1) : '0.0';
                                return `${val} (${pct}%)`;
                              },
                            },
                          },
                        },
                      }}
                    />
                  </div>
                )}
              </div>

              {/* 2. Scanner Usage (All 7 Scanners, Horizontal with count + %) */}
              <div className="cs-card p-6">
                <h2 className="mb-4 font-heading text-base font-bold text-cs-text">
                  {tr('dashboard.charts.usage')}
                </h2>
                <div className="h-64">
                  <Bar
                    data={{
                      labels: scannerLabels.map((lbl, i) => `${lbl} (${scannerCounts[i]} • ${scannerPcts[i]}%)`),
                      datasets: [
                        {
                          label: tr('dashboard.charts.scans'),
                          data: scannerCounts,
                          backgroundColor: '#06B6D4',
                          borderRadius: 6,
                        },
                      ],
                    }}
                    options={horizontalCatOptions(totalScans)}
                  />
                </div>
              </div>

              {/* 3. Suspected Scam Categories ONLY (Horizontal — ZERO truncation!) */}
              <div className="cs-card p-6 lg:col-span-2">
                <h2 className="mb-4 font-heading text-base font-bold text-cs-text">
                  {tr('dashboard.charts.categories')} ({t?.suspected_scam_scans ?? 0})
                </h2>
                {scamCats.length === 0 ? (
                  <p className="py-8 text-center text-xs text-cs-muted">{tr('dashboard.noScamCats')}</p>
                ) : (
                  <div style={{ height: Math.max(200, scamCats.length * 46) }}>
                    <Bar
                      data={{
                        labels: scamCats.map((c) => `${c.label} (${c.count} • ${c.percentage ?? 0}%)`),
                        datasets: [
                          {
                            label: tr('dashboard.charts.assessments'),
                            data: scamCats.map((c) => c.count),
                            backgroundColor: '#EF4444',
                            borderRadius: 6,
                          },
                        ],
                      }}
                      options={horizontalCatOptions(totalScans)}
                    />
                  </div>
                )}
              </div>

              {/* 4. Normal & Educational Assessments (Separated!) */}
              <div className="cs-card p-6 lg:col-span-2">
                <h2 className="mb-4 font-heading text-base font-bold text-cs-text">
                  {tr('dashboard.normalCatsTitle')} ({t?.normal_or_educational_scans ?? 0})
                </h2>
                {normalCats.length === 0 ? (
                  <p className="py-8 text-center text-xs text-cs-muted">{tr('dashboard.noNormalCats')}</p>
                ) : (
                  <div style={{ height: Math.max(180, normalCats.length * 46) }}>
                    <Bar
                      data={{
                        labels: normalCats.map((c) => `${c.label} (${c.count} • ${c.percentage ?? 0}%)`),
                        datasets: [
                          {
                            label: tr('dashboard.charts.assessments'),
                            data: normalCats.map((c) => c.count),
                            backgroundColor: '#22C55E',
                            borderRadius: 6,
                          },
                        ],
                      }}
                      options={horizontalCatOptions(totalScans)}
                    />
                  </div>
                )}
              </div>

              {/* 5. Daily Scans Trend (Handles single-day data cleanly!) */}
              <div className="cs-card p-6">
                <div className="mb-4 flex items-center justify-between gap-2">
                  <h2 className="font-heading text-base font-bold text-cs-text">{tr('dashboard.charts.daily')}</h2>
                  {dailyData.length === 1 && (
                    <span className="text-[11px] text-cs-muted">{tr('dashboard.singleDayNote')}</span>
                  )}
                </div>
                {dailyData.length === 0 ? (
                  <p className="py-16 text-center text-xs text-cs-muted">{tr('dashboard.empty')}</p>
                ) : dailyData.length === 1 ? (
                  <div className="h-64">
                    <Bar
                      data={{
                        labels: dailyData.map((d) => d.date),
                        datasets: [
                          {
                            label: tr('dashboard.charts.scans'),
                            data: dailyData.map((d) => d.count),
                            backgroundColor: '#06B6D4',
                            borderRadius: 8,
                            maxBarThickness: 80,
                          },
                        ],
                      }}
                      options={makeDailyOptions<'bar'>()}
                    />
                  </div>
                ) : (
                  <div className="h-64">
                    <Line
                      data={{
                        labels: dailyData.map((d) => d.date),
                        datasets: [
                          {
                            label: tr('dashboard.charts.scans'),
                            data: dailyData.map((d) => d.count),
                            borderColor: '#06B6D4',
                            backgroundColor: 'rgba(6,182,212,0.18)',
                            fill: true,
                            tension: 0.3,
                            pointRadius: 4,
                          },
                        ],
                      }}
                      options={makeDailyOptions<'line'>()}
                    />
                  </div>
                )}
              </div>

              {/* 6. Quiz Performance by Difficulty (Fixed 0-100 scale!) */}
              <div className="cs-card p-6">
                <h2 className="mb-4 font-heading text-base font-bold text-cs-text">
                  {tr('dashboard.charts.quizDiff')}
                </h2>
                {(t?.completed_quizzes ?? 0) === 0 ? (
                  <p className="py-16 text-center text-xs text-cs-muted">{tr('dashboard.noQuizData')}</p>
                ) : (
                  <div className="h-64">
                    <Bar
                      data={{
                        labels: [
                          tr('quiz.diffBeginner'),
                          tr('quiz.diffIntermediate'),
                          tr('quiz.diffAdvanced'),
                          tr('dashboard.charts.mixed'),
                        ],
                        datasets: [
                          {
                            label: tr('dashboard.charts.avgPct'),
                            data: [
                              charts?.quiz_by_difficulty.beginner ?? 0,
                              charts?.quiz_by_difficulty.intermediate ?? 0,
                              charts?.quiz_by_difficulty.advanced ?? 0,
                              charts?.quiz_by_difficulty.all ?? 0,
                            ],
                            backgroundColor: '#22C55E',
                            borderRadius: 6,
                          },
                        ],
                      }}
                      options={percentOptions}
                    />
                  </div>
                )}
              </div>

              {/* 7. Pre vs Post Awareness Comparison — strictly uses the SAME MATCHED PAIRS! */}
              <div className="cs-card p-6 lg:col-span-2">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-heading text-base font-bold text-cs-text">
                      {tr('dashboard.charts.prePost')}
                    </h2>
                    <p className="text-xs text-cs-muted">
                      {(pp?.paired_count ?? 0) > 0
                        ? tr('dashboard.matchedPairsChartNote', { count: pp?.paired_count ?? 0 })
                        : tr('dashboard.noPairs')}
                    </p>
                  </div>
                  <span className={`text-sm font-extrabold tabular-nums ${impColor}`}>{impText}</span>
                </div>
                {(pp?.paired_count ?? 0) === 0 ? (
                  <p className="py-12 text-center text-xs text-cs-muted">
                    {tr('dashboard.noPairsChart')}
                  </p>
                ) : (
                  <div className="h-64">
                    <Bar
                      data={{
                        labels: [
                          `${tr('dashboard.charts.pre')} (${pp?.paired_count ?? 0})`,
                          `${tr('dashboard.charts.post')} (${pp?.paired_count ?? 0})`,
                        ],
                        datasets: [
                          {
                            label: tr('dashboard.charts.avgPct'),
                            data: [pp?.paired_pre_avg ?? 0, pp?.paired_post_avg ?? 0],
                            backgroundColor: [
                              '#F59E0B',
                              imp !== null && imp > 0
                                ? '#22C55E'
                                : imp !== null && imp < 0
                                  ? '#EF4444'
                                  : '#94A3B8',
                            ],
                            borderRadius: 8,
                            maxBarThickness: 96,
                          },
                        ],
                      }}
                      options={percentOptions}
                    />
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
