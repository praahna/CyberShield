import jsQR from 'jsqr';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  Camera,
  CameraOff,
  Loader2,
  QrCode,
  RefreshCcw,
  Shield,
  Trash2,
  Upload,
} from 'lucide-react';
import { api, extractErrorMessage } from '../../services/api';
import type { RiskAssessment } from '../../types';
import { RiskResultCard } from '../RiskResultCard';

interface DecodedQr {
  ok: boolean;
  payload: string;
  qr_type: string;
  qr_type_label: string;
  upi_details?: {
    payee_address: string;
    payee_name: string;
    amount: string;
    currency: string;
    transaction_note: string;
  };
  warning?: string;
}

export const QrScannerPanel: React.FC = () => {
  const { t } = useTranslation();
  const fileRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const intervalRef = useRef<number | null>(null);

  const [cameraActive, setCameraActive] = useState(false);
  const [facingMode, setFacingMode] = useState<'environment' | 'user'>('environment');
  const [decoding, setDecoding] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [decoded, setDecoded] = useState<DecodedQr | null>(null);
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);

  const generation = useRef(0);
  const stopCamera = useCallback(() => {
    generation.current++;
    if (intervalRef.current) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setCameraActive(false);
  }, []);

  // Guarantee camera stops when leaving the scanner
  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  const scanFrame = useCallback(() => {
    const video = videoRef.current;
    if (!video || video.readyState < 2 || !video.videoWidth || !video.videoHeight) return;
    const canvas = document.createElement('canvas');
    const scale = Math.min(1, 960 / Math.max(video.videoWidth, video.videoHeight));
    const width = canvas.width = Math.round(video.videoWidth * scale);
    const height = canvas.height = Math.round(video.videoHeight * scale);
    try {
      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('Canvas unavailable');
      ctx.drawImage(video, 0, 0, width, height);
      const code = jsQR(ctx.getImageData(0, 0, width, height).data, width, height);
      const payload = code?.data.trim();
      if (!payload) return;
      const payment = /^upi:\/\/pay[?]/i.test(payload);
      const url = /^https?:\/\//i.test(payload);
      const fields = new URLSearchParams(payload.slice(payload.indexOf('?') + 1));
      setDecoded({
        ok: true, payload,
        qr_type: payment ? 'upi' : url ? 'url' : 'text',
        qr_type_label: url ? 'Website URL' : 'Text',
        upi_details: payment ? {
          payee_address: fields.get('pa') || '',
          payee_name: fields.get('pn') || '',
          amount: fields.get('am') || '',
          currency: fields.get('cu') || 'INR',
          transaction_note: fields.get('tn') || '',
        } : undefined,
      });
      stopCamera();
      setError(null);
    } catch {
      stopCamera();
      setError(t('scanUi.qrDecodeErr'));
    }
  }, [stopCamera, t]);

  const startCamera = async (mode: 'environment' | 'user' = facingMode) => {
    setError(null);
    setDecoded(null);
    setResult(null);
    stopCamera();

    if (!navigator.mediaDevices?.getUserMedia) {
      setError(t('scanUi.qrCamUnavailable'));
      return;
    }

    const id = generation.current;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: mode }, width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      if (generation.current !== id || !videoRef.current) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      if (generation.current !== id) return;
      setCameraActive(true);
      intervalRef.current = window.setInterval(scanFrame, 400);
    } catch {
      if (generation.current !== id) return;
      setError(t('scanUi.qrCamDenied'));
      stopCamera();
    }
  };

  const switchCamera = () => {
    const next = facingMode === 'environment' ? 'user' : 'environment';
    setFacingMode(next);
    if (cameraActive) startCamera(next);
  };

  const handleUpload = async (file: File | null) => {
    if (!file) return;
    stopCamera();
    setError(null);
    setDecoded(null);
    setResult(null);
    setDecoding(true);
    try {
      const res = await api.decodeQr(file, file.name);
      setDecoded(res);
    } catch (err) {
      setError(extractErrorMessage(err, t('scanUi.qrDecodeErr')));
    } finally {
      setDecoding(false);
    }
  };

  const clearDecoded = () => {
    setDecoded(null);
    setResult(null);
    setError(null);
  };

  const analyzeDecoded = async () => {
    if (!decoded) return;
    setAnalyzing(true);
    setError(null);
    try {
      // Tag input_type='qr' so single scan is recorded without double-counting
      if (decoded.qr_type === 'url') {
        const res = await api.scanUrl(decoded.payload, 'qr');
        setResult(res);
      } else {
        const textToScan =
          decoded.qr_type === 'upi'
            ? `UPI Payment Request to ${decoded.upi_details?.payee_name || ''} (${decoded.upi_details?.payee_address || ''}) amount ${decoded.upi_details?.amount || 'unspecified'} note ${decoded.upi_details?.transaction_note || ''}`
            : decoded.payload;
        const res = await api.scanMessage(textToScan, 'qr');
        setResult(res);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const isPaymentQr = decoded?.qr_type === 'upi';

  return (
    <div className="space-y-6">
      <div className="cs-card space-y-5 p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400">
            <QrCode className="h-5 w-5" />
          </div>
          <div>
            <h2 className="font-heading text-xl font-bold text-cs-text">
              {t('scanners.qr.title')}
            </h2>
            <p className="mt-0.5 text-xs leading-relaxed text-cs-muted">
              {t('scanUi.qrSubtitle')}
            </p>
          </div>
        </div>

        {/* Camera & Upload Controls */}
        <div className="flex flex-wrap gap-2.5">
          {!cameraActive ? (
            <button
              type="button"
              onClick={() => startCamera(facingMode)}
              className="cs-btn-primary text-xs"
            >
              <Camera className="h-4 w-4" /> {t('scanUi.qrStartCam')}
            </button>
          ) : (
            <>
              <button type="button" onClick={stopCamera} className="cs-btn-danger text-xs">
                <CameraOff className="h-4 w-4" /> {t('scanUi.qrStopCam')}
              </button>
              <button type="button" onClick={switchCamera} className="cs-btn-secondary text-xs">
                <RefreshCcw className="h-4 w-4" /> {t('scanUi.qrSwitchCam')}
              </button>
            </>
          )}
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={decoding}
            className="cs-btn-secondary text-xs"
          >
            {decoding ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            {t('scanUi.qrUploadBtn')}
          </button>
          <input
            ref={fileRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            onChange={(e) => {
              handleUpload(e.target.files?.[0] ?? null);
              e.target.value = '';
            }}
          />
        </div>

        {/* Live camera preview */}
        <div
          className={`${
            cameraActive ? 'block' : 'hidden'
          } relative overflow-hidden rounded-2xl border border-cs-cyan/40 bg-black`}
        >
          <video ref={videoRef} playsInline muted className="mx-auto max-h-80 w-full object-contain" />
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <div className="h-44 w-44 rounded-2xl border-2 border-cyan-400/70 shadow-[0_0_0_9999px_rgba(0,0,0,0.3)]" />
          </div>
          <div className="absolute bottom-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-black/75 px-4 py-1 text-xs font-medium text-white">
            {t('scanUi.qrScanningHint')}
          </div>
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-400"
          >
            {error}
          </p>
        )}

        {/* Decoded preview — inspect BEFORE analyzing (never auto-opens URLs) */}
        {decoded && (
          <div className="space-y-4 rounded-2xl border border-cs-cyan/35 bg-cs-bg-secondary p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-2 font-heading text-base font-bold text-cs-text">
                <QrCode className="h-5 w-5 text-cs-cyan" />
                {isPaymentQr ? t('scanUi.qrPaymentBannerTitle') : decoded.qr_type_label}
              </span>
              <div className="flex items-center gap-2">
                <span className="rounded-full bg-cs-accent/15 px-3 py-0.5 text-[11px] font-bold uppercase text-cs-accent">
                  {decoded.qr_type}
                </span>
                <button
                  type="button"
                  onClick={clearDecoded}
                  className="inline-flex items-center gap-1 rounded-lg border border-cs-border bg-cs-card px-2 py-1 text-[11px] font-semibold text-cs-muted hover:text-cs-text"
                >
                  <Trash2 className="h-3 w-3" /> {t('common.clear')}
                </button>
              </div>
            </div>

            {/* Explicit warning for Payment QR Codes — never imply recipient is verified or safe */}
            {isPaymentQr && (
              <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/45 bg-amber-500/15 p-3.5 text-xs text-cs-text">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400" />
                <div className="space-y-0.5">
                  <p className="font-bold text-amber-700 dark:text-amber-400">
                    {t('scanUi.qrPaymentBannerTitle')}
                  </p>
                  <p className="leading-relaxed text-cs-text/90">
                    {t('scanUi.qrPaymentBannerDesc')}
                  </p>
                </div>
              </div>
            )}

            {decoded.warning && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-cs-text">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                <span>{decoded.warning}</span>
              </div>
            )}

            {isPaymentQr && decoded.upi_details && (
              <div className="grid grid-cols-1 gap-3 rounded-xl border border-cs-border bg-cs-card p-4 text-xs sm:grid-cols-3">
                <div>
                  <span className="text-cs-muted">{t('scanUi.qrPayeeName')}</span>
                  <p className="mt-0.5 font-semibold text-cs-text">
                    {decoded.upi_details.payee_name || t('scanUi.notSpecified')}
                  </p>
                </div>
                <div>
                  <span className="text-cs-muted">UPI ID</span>
                  <p className="mt-0.5 break-all font-mono font-semibold text-cs-text">
                    {decoded.upi_details.payee_address || '—'}
                  </p>
                </div>
                <div>
                  <span className="text-cs-muted">{t('scanUi.qrAmount')}</span>
                  <p className="mt-0.5 font-semibold text-amber-700 dark:text-amber-400">
                    {decoded.upi_details.amount
                      ? `${decoded.upi_details.currency} ${decoded.upi_details.amount}`
                      : t('scanUi.qrOpenAmount')}
                  </p>
                </div>
              </div>
            )}

            <div>
              <p className="mb-1 text-xs font-semibold text-cs-muted">{t('scanUi.qrRawLabel')}</p>
              <pre className="overflow-x-auto whitespace-pre-wrap break-all rounded-xl border border-cs-border bg-cs-card p-3 font-mono text-xs text-cs-cyan">
                {decoded.payload}
              </pre>
            </div>

            {!isPaymentQr && (
              <button
                type="button"
                onClick={analyzeDecoded}
                disabled={analyzing}
                className="cs-btn-primary text-xs"
              >
                {analyzing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Shield className="h-4 w-4" />
                )}
                {analyzing ? t('scannerUi.scanning') : t('scanUi.qrAnalyzeBtn')}
              </button>
            )}

            {/* For Payment QR codes, still allow checking indicators WITHOUT labeling it safe */}
            {isPaymentQr && (
              <button
                type="button"
                onClick={analyzeDecoded}
                disabled={analyzing}
                className="cs-btn-warning text-xs"
              >
                {analyzing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Shield className="h-4 w-4" />
                )}
                {analyzing ? t('scannerUi.scanning') : t('scanUi.qrCheckPaymentBtn')}
              </button>
            )}
          </div>
        )}
      </div>

      {result && <RiskResultCard assessment={result} onReset={clearDecoded} />}
    </div>
  );
};
