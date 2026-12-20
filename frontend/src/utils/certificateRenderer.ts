/**
 * High-resolution A4 landscape certificate renderer (3508 × 2480 px = 300 DPI).
 *
 * Uses native browser Canvas text shaping so English serif, Kannada conjuncts,
 * and Hindi Devanagari matras render crisply with zero missing glyphs or boxes.
 * Single source of truth for:
 *  - Live Preview
 *  - High-Resolution PNG Download (3508 × 2480 px)
 *  - Zero-dependency A4 Landscape PDF Download (841.89 × 595.28 pt)
 *
 * Always renders in the timeless Ivory-White / Navy Blue / Gold design
 * regardless of the website's light or dark mode.
 */

export type CertLanguage = 'en' | 'kn' | 'hi';

export interface CertificateRenderData {
  recipientName: string;
  assessmentType: 'practice' | 'pre' | 'post';
  score: number;
  totalQuestions: number;
  percentage: number;
  issuedDateIst: string; // DD/MM/YYYY
  certificateId?: string | null; // ONLY on verifiable certificates
  qrDataUrl?: string | null; // ONLY on verifiable certificates
  language: CertLanguage;
}

const CERT_W = 3508; // A4 landscape @ 300 DPI
const CERT_H = 2480;

const COPY: Record<
  CertLanguage,
  {
    brand: string;
    tagline: string;
    heading: string;
    presentedTo: string;
    defaultName: string;
    bodyLines: string[];
    assessmentLabel: string;
    scoreLabel: string;
    issuedLabel: string;
    idLabel: string;
    scanVerify: string;
    badgeTop: string;
    badgeBottom: string;
    footerBrand: string;
    assessments: Record<'practice' | 'pre' | 'post', string>;
  }
> = {
  en: {
    brand: 'CYBERSHIELD',
    tagline: 'Think Before You Click.',
    heading: 'CERTIFICATE OF COMPLETION',
    presentedTo: 'This certificate is proudly presented to',
    defaultName: 'CyberShield Participant',
    bodyLines: [
      'For completing the Cybersecurity Awareness Assessment',
      'covering phishing prevention, digital arrest scams,',
      'online fraud awareness and digital safety practices.',
    ],
    assessmentLabel: 'Assessment',
    scoreLabel: 'Score',
    issuedLabel: 'Issued on',
    idLabel: 'Certificate ID',
    scanVerify: 'Scan to Verify',
    badgeTop: 'COMPLETED',
    badgeBottom: 'ASSESSMENT',
    footerBrand: 'CyberShield  •  Digital Safety & Scam Awareness',
    assessments: {
      practice: 'Cybersecurity Awareness Practice Quiz',
      pre: 'Pre-Awareness Cybersecurity Assessment',
      post: 'Post-Awareness Cybersecurity Assessment',
    },
  },
  kn: {
    brand: 'CYBERSHIELD',
    tagline: 'ಕ್ಲಿಕ್ ಮಾಡುವ ಮೊದಲು ಯೋಚಿಸಿ.',
    heading: 'ಪೂರ್ಣಗೊಳಿಸುವಿಕೆ ಪ್ರಮಾಣಪತ್ರ',
    presentedTo: 'ಈ ಪ್ರಮಾಣಪತ್ರವನ್ನು ಗೌರವಪೂರ್ವಕವಾಗಿ ನೀಡಲಾಗುತ್ತಿದೆ',
    defaultName: 'CyberShield ಭಾಗವಹಿಸುವವರು',
    bodyLines: [
      'ಫಿಶಿಂಗ್ ತಡೆಗಟ್ಟುವಿಕೆ, ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ವಂಚನೆಗಳು,',
      'ಆನ್‌ಲೈನ್ ವಂಚನೆ ಜಾಗೃತಿ ಮತ್ತು ಡಿಜಿಟಲ್ ಸುರಕ್ಷತೆ ಅಭ್ಯಾಸಗಳನ್ನು',
      'ಒಳಗೊಂಡ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಜಾಗೃತಿ ಮೌಲ್ಯಮಾಪನವನ್ನು ಪೂರ್ಣಗೊಳಿಸಿದಕ್ಕಾಗಿ.',
    ],
    assessmentLabel: 'ಮೌಲ್ಯಮಾಪನ',
    scoreLabel: 'ಅಂಕ',
    issuedLabel: 'ನೀಡಿದ ದಿನಾಂಕ',
    idLabel: 'ಪ್ರಮಾಣಪತ್ರ ID',
    scanVerify: 'ಪರಿಶೀಲಿಸಲು ಸ್ಕ್ಯಾನ್ ಮಾಡಿ',
    badgeTop: 'ಪೂರ್ಣ',
    badgeBottom: 'ಮೌಲ್ಯಮಾಪನ',
    footerBrand: 'CyberShield  •  ಡಿಜಿಟಲ್ ಸುರಕ್ಷತೆ ಮತ್ತು ವಂಚನೆ ಜಾಗೃತಿ',
    assessments: {
      practice: 'ಸೈಬರ್ ಸುರಕ್ಷತೆ ಅಭ್ಯಾಸ ಕ್ವಿಜ್',
      pre: 'ಪೂರ್ವ-ಜಾಗೃತಿ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಮೌಲ್ಯಮಾಪನ',
      post: 'ನಂತರದ-ಜಾಗೃತಿ ಸೈಬರ್ ಸುರಕ್ಷತೆ ಮೌಲ್ಯಮಾಪನ',
    },
  },
  hi: {
    brand: 'CYBERSHIELD',
    tagline: 'क्लिक करने से पहले सोचें।',
    heading: 'पूर्णता प्रमाणपत्र',
    presentedTo: 'यह प्रमाणपत्र सादर प्रदान किया जाता है',
    defaultName: 'CyberShield प्रतिभागी',
    bodyLines: [
      'फ़िशिंग रोकथाम, डिजिटल अरेस्ट स्कैम,',
      'ऑनलाइन धोखाधड़ी जागरूकता और डिजिटल सुरक्षा अभ्यासों पर आधारित',
      'साइबर सुरक्षा जागरूकता मूल्यांकन पूरा करने के लिए।',
    ],
    assessmentLabel: 'मूल्यांकन',
    scoreLabel: 'स्कोर',
    issuedLabel: 'जारी तिथि',
    idLabel: 'प्रमाणपत्र ID',
    scanVerify: 'सत्यापित करने हेतु स्कैन करें',
    badgeTop: 'पूर्ण',
    badgeBottom: 'मूल्यांकन',
    footerBrand: 'CyberShield  •  डिजिटल सुरक्षा और स्कैम जागरूकता',
    assessments: {
      practice: 'साइबर सुरक्षा अभ्यास क्विज़',
      pre: 'पूर्व-जागरूकता साइबर सुरक्षा मूल्यांकन',
      post: 'उत्तर-जागरूकता साइबर सुरक्षा मूल्यांकन',
    },
  },
};

function blendHex(fgHex: string, bgHex = '#FCFBF7', alpha = 0.045): string {
  const fg = fgHex.replace('#', '');
  const bg = bgHex.replace('#', '');
  const fr = parseInt(fg.slice(0, 2), 16);
  const fgc = parseInt(fg.slice(2, 4), 16);
  const fb = parseInt(fg.slice(4, 6), 16);
  const br = parseInt(bg.slice(0, 2), 16);
  const bgc = parseInt(bg.slice(2, 4), 16);
  const bb = parseInt(bg.slice(4, 6), 16);
  const r = Math.round(br * (1 - alpha) + fr * alpha);
  const g = Math.round(bgc * (1 - alpha) + fgc * alpha);
  const b = Math.round(bb * (1 - alpha) + fb * alpha);
  return `rgb(${r}, ${g}, ${b})`;
}

function drawShield(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  scale: number,
  alpha = 1,
) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(scale, scale);

  // Pre-blend watermark colors onto ivory background (#FCFBF7) so every browser & PDF
  // exporter guarantees subtle 3–5% opacity with zero transparency-flattening bugs.
  const isWatermark = alpha < 1;
  ctx.globalAlpha = 1;
  const outerFill = isWatermark ? blendHex('#0F1B2D', '#FCFBF7', alpha) : '#0F1B2D';
  const outerStroke = isWatermark ? blendHex('#C59B38', '#FCFBF7', alpha) : '#C59B38';
  const innerFill = isWatermark ? blendHex('#162844', '#FCFBF7', alpha) : '#162844';
  const innerStroke = isWatermark ? blendHex('#D4AF37', '#FCFBF7', alpha) : '#D4AF37';
  const checkStroke = isWatermark ? blendHex('#1E8449', '#FCFBF7', alpha) : '#34D399';

  // Outer shield
  ctx.beginPath();
  ctx.moveTo(0, -116);
  ctx.lineTo(100, -76);
  ctx.lineTo(88, 22);
  ctx.bezierCurveTo(80, 78, 42, 114, 0, 134);
  ctx.bezierCurveTo(-42, 114, -80, 78, -88, 22);
  ctx.lineTo(-100, -76);
  ctx.closePath();
  ctx.fillStyle = outerFill;
  ctx.fill();
  ctx.lineWidth = 7;
  ctx.strokeStyle = outerStroke;
  ctx.stroke();

  // Inner shield bevel
  ctx.beginPath();
  ctx.moveTo(0, -90);
  ctx.lineTo(75, -58);
  ctx.lineTo(66, 18);
  ctx.bezierCurveTo(58, 62, 30, 89, 0, 106);
  ctx.bezierCurveTo(-30, 89, -58, 62, -66, 18);
  ctx.lineTo(-75, -58);
  ctx.closePath();
  ctx.fillStyle = innerFill;
  ctx.fill();
  ctx.lineWidth = 3;
  ctx.strokeStyle = innerStroke;
  ctx.stroke();

  // Checkmark
  ctx.beginPath();
  ctx.moveTo(-34, 4);
  ctx.lineTo(-8, 32);
  ctx.lineTo(40, -28);
  ctx.strokeStyle = checkStroke;
  ctx.lineWidth = 14;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.stroke();

  ctx.restore();
}

function drawGoldBadge(
  ctx: CanvasRenderingContext2D,
  cx: number,
  cy: number,
  topText: string,
  bottomText: string,
  fontFamily: string,
) {
  ctx.save();

  // Twin ribbons
  for (const side of [-1, 1]) {
    ctx.beginPath();
    ctx.moveTo(cx + side * 34, cy + 72);
    ctx.lineTo(cx + side * 80, cy + 178);
    ctx.lineTo(cx + side * 42, cy + 150);
    ctx.lineTo(cx + side * 8, cy + 186);
    ctx.lineTo(cx - side * 8, cy + 78);
    ctx.closePath();
    ctx.fillStyle = '#0F1B2D';
    ctx.fill();
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = '#C9A23F';
    ctx.stroke();
  }

  // Outer gold ring
  ctx.beginPath();
  ctx.arc(cx, cy, 104, 0, Math.PI * 2);
  const grad = ctx.createLinearGradient(cx - 90, cy - 90, cx + 90, cy + 90);
  grad.addColorStop(0, '#E8C96D');
  grad.addColorStop(0.5, '#C59B38');
  grad.addColorStop(1, '#9E7320');
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.lineWidth = 6;
  ctx.strokeStyle = '#8F671B';
  ctx.stroke();

  // Inner navy seal
  ctx.beginPath();
  ctx.arc(cx, cy, 82, 0, Math.PI * 2);
  ctx.fillStyle = '#0F1B2D';
  ctx.fill();
  ctx.lineWidth = 4;
  ctx.strokeStyle = '#F2DE9B';
  ctx.stroke();

  ctx.fillStyle = '#F2DE9B';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = `700 22px ${fontFamily}`;
  ctx.fillText(topText, cx, cy - 15);
  ctx.font = `600 19px ${fontFamily}`;
  ctx.fillText(bottomText, cx, cy + 17);

  ctx.restore();
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

function fitTextSize(
  ctx: CanvasRenderingContext2D,
  text: string,
  fontTemplate: (px: number) => string,
  maxWidth: number,
  startPx: number,
  minPx = 56,
): number {
  let px = startPx;
  while (px > minPx) {
    ctx.font = fontTemplate(px);
    if (ctx.measureText(text).width <= maxWidth) return px;
    px -= 4;
  }
  return minPx;
}

export async function renderCertificateCanvas(
  data: CertificateRenderData,
): Promise<HTMLCanvasElement> {
  // Ensure web fonts (Playfair Display, Noto Serif Kannada/Devanagari) are ready
  if (typeof document !== 'undefined' && document.fonts?.ready) {
    try {
      await document.fonts.ready;
    } catch {
      /* continue with local fallback serif fonts */
    }
  }

  const canvas = document.createElement('canvas');
  canvas.width = CERT_W;
  canvas.height = CERT_H;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D context unavailable');

  const L = COPY[data.language] || COPY.en;
  const isIndic = data.language === 'kn' || data.language === 'hi';
  const headingSerif =
    data.language === 'kn'
      ? `'Noto Serif Kannada', 'Noto Sans Kannada', Georgia, serif`
      : data.language === 'hi'
        ? `'Noto Serif Devanagari', 'Noto Sans Devanagari', Georgia, serif`
        : `'Playfair Display', Georgia, 'Times New Roman', serif`;
  const bodyFont =
    data.language === 'kn'
      ? `'Noto Sans Kannada', 'Inter', sans-serif`
      : data.language === 'hi'
        ? `'Noto Sans Devanagari', 'Inter', sans-serif`
        : `'Georgia', 'Inter', serif`;
  const latinSerif = `'Playfair Display', Georgia, 'Times New Roman', serif`;

  // 1. Timeless Ivory-White Background (identical in light & dark site themes)
  ctx.fillStyle = '#FCFBF7';
  ctx.fillRect(0, 0, CERT_W, CERT_H);

  // Very subtle warm vignette along edges
  const vig = ctx.createRadialGradient(
    CERT_W / 2,
    CERT_H / 2,
    CERT_W * 0.28,
    CERT_W / 2,
    CERT_H / 2,
    CERT_W * 0.65,
  );
  vig.addColorStop(0, 'rgba(255,255,255,0)');
  vig.addColorStop(1, 'rgba(184,138,59,0.06)');
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, CERT_W, CERT_H);

  // 2. Double-line Navy & Gold Borders
  const m1 = 136;
  const m2 = 190;
  ctx.strokeStyle = '#0F1B2D';
  ctx.lineWidth = 22;
  ctx.strokeRect(m1, m1, CERT_W - m1 * 2, CERT_H - m1 * 2);

  ctx.strokeStyle = '#B88A3B';
  ctx.lineWidth = 7;
  ctx.strokeRect(m2, m2, CERT_W - m2 * 2, CERT_H - m2 * 2);

  // 3. Decorative Corner Ornaments
  const orn = 150;
  ctx.strokeStyle = '#D4AF37';
  ctx.lineWidth = 10;
  for (const [cx, sx] of [
    [m2 + 24, 1],
    [CERT_W - m2 - 24, -1],
  ] as const) {
    for (const [cy, sy] of [
      [m2 + 24, 1],
      [CERT_H - m2 - 24, -1],
    ] as const) {
      ctx.beginPath();
      ctx.moveTo(cx, cy + sy * orn);
      ctx.lineTo(cx, cy);
      ctx.lineTo(cx + sx * orn, cy);
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(cx + sx * 42, cy + sy * 42, 12, 0, Math.PI * 2);
      ctx.fillStyle = '#B88A3B';
      ctx.fill();
    }
  }

  // 4. Subtle Low-Opacity Watermark
  drawShield(ctx, CERT_W / 2, CERT_H / 2 + 40, 4.9, 0.045);

  // 5. Top-Center Logo & Branding
  drawShield(ctx, CERT_W / 2, 390, 0.92, 1);

  ctx.textAlign = 'center';
  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = '#0F1B2D';
  ctx.font = `700 62px ${latinSerif}`;
  ctx.fillText(L.brand, CERT_W / 2, 592);

  ctx.fillStyle = '#B88A3B';
  ctx.font = `italic 500 40px ${isIndic ? headingSerif : latinSerif}`;
  ctx.fillText(L.tagline, CERT_W / 2, 656);

  // 6. Main Heading
  ctx.fillStyle = '#0F1B2D';
  const headingPx = isIndic ? 104 : 124;
  ctx.font = `700 ${headingPx}px ${headingSerif}`;
  ctx.fillText(L.heading, CERT_W / 2, 855);

  // Ornamental Divider
  ctx.strokeStyle = '#B88A3B';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(CERT_W / 2 - 420, 916);
  ctx.lineTo(CERT_W / 2 + 420, 916);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(CERT_W / 2, 916, 13, 0, Math.PI * 2);
  ctx.fillStyle = '#B88A3B';
  ctx.fill();

  // 7. Presented To & Auto-Scaled Recipient Name
  ctx.fillStyle = '#334155';
  ctx.font = `500 50px ${bodyFont}`;
  ctx.fillText(L.presentedTo, CERT_W / 2, 1055);

  const displayName = (data.recipientName || '').trim() || L.defaultName;
  const hasIndicName = /[\u0900-\u0DFF]/.test(displayName);
  const nameFont = hasIndicName
    ? `'Noto Serif Kannada', 'Noto Serif Devanagari', 'Noto Sans Kannada', 'Noto Sans Devanagari', serif`
    : latinSerif;
  const namePx = fitTextSize(
    ctx,
    displayName,
    (px) => `700 ${px}px ${nameFont}`,
    CERT_W - 920,
    144,
    60,
  );
  ctx.fillStyle = '#0F1B2D';
  ctx.font = `700 ${namePx}px ${nameFont}`;
  ctx.fillText(displayName, CERT_W / 2, 1245);

  // Gold underline beneath recipient name
  ctx.strokeStyle = '#D4AF37';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(CERT_W / 2 - 580, 1295);
  ctx.lineTo(CERT_W / 2 + 580, 1295);
  ctx.stroke();

  // 8. Completion Statement
  ctx.fillStyle = '#334155';
  ctx.font = `400 46px ${bodyFont}`;
  L.bodyLines.forEach((line, idx) => {
    ctx.fillText(line, CERT_W / 2, 1418 + idx * 72);
  });

  // 9. Assessment Details
  const assessmentName = L.assessments[data.assessmentType] || L.assessments.practice;
  ctx.fillStyle = '#0F1B2D';
  ctx.font = `700 48px ${headingSerif}`;
  ctx.fillText(`${L.assessmentLabel}: ${assessmentName}`, CERT_W / 2, 1745);

  ctx.fillStyle = '#334155';
  ctx.font = `600 45px ${bodyFont}`;
  ctx.fillText(
    `${L.scoreLabel}: ${data.score} / ${data.totalQuestions} (${data.percentage}%)    •    ${L.issuedLabel}: ${data.issuedDateIst}`,
    CERT_W / 2,
    1835,
  );

  if (data.certificateId) {
    ctx.fillStyle = '#0F1B2D';
    ctx.font = `600 38px 'Courier New', monospace`;
    ctx.fillText(`${L.idLabel}: ${data.certificateId}`, CERT_W / 2, 1922);
  }

  // 10. Bottom Left: Gold Completion Badge
  drawGoldBadge(ctx, 560, 1970, L.badgeTop, L.badgeBottom, isIndic ? headingSerif : latinSerif);

  // 11. Bottom Right: High-Contrast B&W QR Code + "Scan to Verify" (Verifiable ONLY)
  if (data.certificateId && data.qrDataUrl) {
    try {
      const qrImg = await loadImage(data.qrDataUrl);
      const qrSize = 310;
      const qrX = CERT_W - m2 - qrSize - 135;
      const qrY = CERT_H - m2 - qrSize - 165;
      // Crisp pure white quiet margin
      ctx.fillStyle = '#FFFFFF';
      ctx.fillRect(qrX - 24, qrY - 24, qrSize + 48, qrSize + 48);
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(qrImg, qrX, qrY, qrSize, qrSize);
      ctx.imageSmoothingEnabled = true;

      ctx.fillStyle = '#0F1B2D';
      ctx.font = `600 32px ${bodyFont}`;
      ctx.fillText(L.scanVerify, qrX + qrSize / 2, qrY + qrSize + 62);
    } catch {
      /* skip QR if image failed to load */
    }
  }

  // 12. Bottom-Center CyberShield Branding
  ctx.fillStyle = '#475569';
  ctx.font = `500 36px ${bodyFont}`;
  ctx.fillText(L.footerBrand, CERT_W / 2, CERT_H - m2 - 80);

  return canvas;
}

export function isIosBrowser(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  if (/iPad|iPhone|iPod/i.test(ua)) return true;
  return navigator.platform === 'MacIntel' && (navigator.maxTouchPoints || 0) > 1;
}

export function canShareFiles(sampleFile?: File): boolean {
  if (typeof navigator === 'undefined' || typeof navigator.share !== 'function') {
    return false;
  }
  if (typeof navigator.canShare !== 'function') return false;
  try {
    const file =
      sampleFile ||
      new File([new Uint8Array([37, 80, 68, 70])], 'probe.pdf', { type: 'application/pdf' });
    return navigator.canShare({ files: [file] });
  } catch {
    return false;
  }
}

export function createCertificateFile(blob: Blob, filename: string): File {
  return new File([blob], filename, { type: blob.type || 'application/octet-stream' });
}

export type SaveOutcome =
  | { status: 'downloaded' }
  | { status: 'shared' }
  | { status: 'cancelled' }
  | { status: 'fallback_required'; url: string; filename: string; kind: 'pdf' | 'png' };

/**
 * Trigger a safe file download with generous 60s revocation delay so iOS Chrome,
 * Safari, Android Chrome, and Samsung Internet never cancel the Blob mid-stream.
 */
export function triggerDownload(blob: Blob, filename: string): string {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.rel = 'noopener';
  a.style.display = 'none';
  document.body.appendChild(a);
  a.click();
  window.setTimeout(() => a.remove(), 1000);
  // Keep Blob URL alive long enough for mobile browsers to complete saving
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
  return url;
}

/**
 * Native Web Share API handler (Save to Files / Save Image on iOS & Android).
 * Must be invoked directly inside a user click gesture whenever possible.
 */
export async function shareCertificateFile(file: File, title = 'CyberShield Certificate'): Promise<SaveOutcome> {
  if (!canShareFiles(file)) {
    const kind: 'pdf' | 'png' = file.type === 'application/pdf' ? 'pdf' : 'png';
    return {
      status: 'fallback_required',
      url: URL.createObjectURL(file),
      filename: file.name,
      kind,
    };
  }
  try {
    await navigator.share({ files: [file], title });
    return { status: 'shared' };
  } catch (err) {
    if (err && typeof err === 'object' && 'name' in err && (err as { name: string }).name === 'AbortError') {
      return { status: 'cancelled' };
    }
    const kind: 'pdf' | 'png' = file.type === 'application/pdf' ? 'pdf' : 'png';
    return {
      status: 'fallback_required',
      url: URL.createObjectURL(file),
      filename: file.name,
      kind,
    };
  }
}

/** Build high-resolution 3508 × 2480 px PNG Blob directly from the canvas. */
export async function buildCertificatePngBlob(data: CertificateRenderData): Promise<Blob> {
  const canvas = await renderCertificateCanvas(data);
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('Could not generate PNG image.');
  return blob;
}

/** Export high-resolution 3508 × 2480 px PNG directly from the canvas. */
export async function downloadCertificatePng(
  data: CertificateRenderData,
  filename: string,
): Promise<void> {
  const blob = await buildCertificatePngBlob(data);
  triggerDownload(blob, filename);
}

/**
 * Zero-dependency client-side A4 landscape PDF Blob generator (%PDF-1.4, 841.89 × 595.28 pt).
 * Embeds the 3508×2480 shaped JPEG cleanly inside a single full-bleed A4 landscape page.
 * Guarantees PRIVATE certificates NEVER transmit recipient names to any server, and
 * ensures Kannada & Hindi text shapes match the live preview pixel-for-pixel.
 */
export async function buildCertificatePdfBlob(data: CertificateRenderData): Promise<Blob> {
  const canvas = await renderCertificateCanvas(data);
  const jpegBlob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/jpeg', 0.95),
  );
  if (!jpegBlob) throw new Error('Could not generate PDF image buffer.');
  const jpegBytes = new Uint8Array(await jpegBlob.arrayBuffer());

  const enc = new TextEncoder();
  const pageW = 841.89;
  const pageH = 595.28;
  const contentStream = `q\n${pageW} 0 0 ${pageH} 0 0 cm\n/Im0 Do\nQ\n`;
  const contentBytes = enc.encode(contentStream);

  const chunks: Uint8Array[] = [];
  const offsets: number[] = [0];
  let cursor = 0;

  const push = (bytes: Uint8Array) => {
    chunks.push(bytes);
    cursor += bytes.length;
  };
  const pushStr = (s: string) => push(enc.encode(s));

  pushStr('%PDF-1.4\n%\xFF\xFF\xFF\xFF\n');

  offsets.push(cursor);
  pushStr('1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n');

  offsets.push(cursor);
  pushStr('2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n');

  offsets.push(cursor);
  pushStr(
    `3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pageW} ${pageH}] ` +
      `/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>\nendobj\n`,
  );

  offsets.push(cursor);
  pushStr(
    `4 0 obj\n<< /Type /XObject /Subtype /Image /Width ${CERT_W} /Height ${CERT_H} ` +
      `/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpegBytes.length} >>\nstream\n`,
  );
  push(jpegBytes);
  pushStr('\nendstream\nendobj\n');

  offsets.push(cursor);
  pushStr(`5 0 obj\n<< /Length ${contentBytes.length} >>\nstream\n`);
  push(contentBytes);
  pushStr('endstream\nendobj\n');

  const xrefPos = cursor;
  pushStr(`xref\n0 ${offsets.length}\n0000000000 65535 f \n`);
  for (let i = 1; i < offsets.length; i++) {
    pushStr(`${String(offsets[i]).padStart(10, '0')} 00000 n \n`);
  }
  pushStr(
    `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${xrefPos}\n%%EOF`,
  );

  return new Blob(chunks as BlobPart[], { type: 'application/pdf' });
}

export async function downloadCertificatePdfLocal(
  data: CertificateRenderData,
  filename: string,
): Promise<void> {
  const pdfBlob = await buildCertificatePdfBlob(data);
  triggerDownload(pdfBlob, filename);
}
