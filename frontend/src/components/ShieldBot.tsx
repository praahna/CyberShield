import React, { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Bot, Send, Trash2, X, Info, AlertTriangle } from 'lucide-react';
import { api, extractErrorMessage } from '../services/api';
import { useApp } from '../contexts/AppContext';

const preference = 'shieldbot.live.tab.v1';
const notices: Record<string, string[]> = {
  en: ['Enable Live AI for this tab? Cloudflare receives your question and up to 6 recent Live messages. Leave out private details.', 'Use Live AI', 'Use FAQ', 'Live is unavailable. FAQ answered. Your next message will retry Live.', 'Live chat uses Cloudflare. Keep private details out.'],
  kn: ['ಈ ಟ್ಯಾಬ್‌ನಲ್ಲಿ ಲೈವ್ AI ಬಳಸಬೇಕೇ? ನಿಮ್ಮ ಪ್ರಶ್ನೆ ಮತ್ತು ಹಿಂದಿನ 6 ಲೈವ್ ಸಂದೇಶಗಳು Cloudflare ಗೆ ಹೋಗುತ್ತವೆ. ಖಾಸಗಿ ಮಾಹಿತಿ ಹಂಚಬೇಡಿ.', 'ಲೈವ್ AI ಬಳಸಿ', 'FAQ ಬಳಸಿ', 'ಲೈವ್ ಲಭ್ಯವಿಲ್ಲ. FAQ ಉತ್ತರ ನೀಡಿದೆ. ಮುಂದಿನ ಪ್ರಶ್ನೆಗೆ ಮತ್ತೆ ಪ್ರಯತ್ನಿಸುತ್ತೇವೆ.', 'ಲೈವ್ ಚಾಟ್ Cloudflare ಬಳಸುತ್ತದೆ. ಖಾಸಗಿ ಮಾಹಿತಿ ಹಂಚಬೇಡಿ.'],
  hi: ['इस टैब में लाइव AI चालू करें? आपका सवाल और पिछले 6 लाइव संदेश Cloudflare को भेजे जाएंगे। निजी जानकारी साझा न करें।', 'लाइव AI चुनें', 'FAQ चुनें', 'लाइव उपलब्ध नहीं है। जवाब FAQ से है। अगले सवाल पर फिर कोशिश करेंगे।', 'लाइव चैट Cloudflare का उपयोग करती है। निजी जानकारी न दें।'],
};

interface ChatMsg {
  id: number;
  sender: 'user' | 'bot';
  text: string;
  source?: string;
  modelUsed?: string | null;
  notice?: string;
  geminiUnavailable?: boolean;
  includeInHistory?: boolean;
}

const INITIAL_GREETING: Record<string, string> = {
  en: 'Hello! I am ShieldBot. Ask me in **English, Kannada, or Hindi** about phishing, digital arrest scams, UPI/QR safety, suspicious apps, or reporting cyber fraud in India.',
  kn: 'ನಮಸ್ಕಾರ! ನಾನು ShieldBot. ಫಿಶಿಂಗ್, ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ವಂಚನೆ, UPI/QR ಸುರಕ್ಷತೆ, ಅನುಮಾನಾಸ್ಪದ ಆ್ಯಪ್‌ಗಳು ಅಥವಾ ಸೈಬರ್ ವಂಚನೆ ವರದಿ ಬಗ್ಗೆ **ಕನ್ನಡ, ಹಿಂದಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ** ಕೇಳಿ.',
  hi: 'नमस्ते! मैं ShieldBot हूँ। फ़िशिंग, डिजिटल अरेस्ट स्कैम, UPI/QR सुरक्षा, संदिग्ध ऐप या साइबर धोखाधड़ी की रिपोर्ट के बारे में **हिंदी, कन्नड़ या अंग्रेज़ी में** पूछें।',
};

const SUGGESTED: Record<string, string[]> = {
  en: [
    'What is a digital arrest scam?',
    'What is phishing?',
    'What should I do after clicking a suspicious link?',
    'How do I report online fraud?',
  ],
  kn: [
    'ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್ ಎಂದರೇನು?',
    'ಫಿಶಿಂಗ್ ಎಂದರೇನು?',
    'ಅನುಮಾನಾಸ್ಪದ ಲಿಂಕ್ ಕ್ಲಿಕ್ ಮಾಡಿದರೆ ಏನು ಮಾಡಬೇಕು?',
    'ಆನ್‌ಲೈನ್ ವಂಚನೆಯನ್ನು ಹೇಗೆ ವರದಿ ಮಾಡುವುದು?',
  ],
  hi: [
    'डिजिटल गिरफ्तारी क्या है और इससे कैसे बचें?',
    'फ़िशिंग क्या है?',
    'संदिग्ध लिंक पर क्लिक करने के बाद क्या करें?',
    'ऑनलाइन धोखाधड़ी की रिपोर्ट कैसे करें?',
  ],
};

/**
 * XSS-safe lightweight Markdown renderer for ShieldBot replies.
 * Renders **bold**, *italic*, bullet lists, numbered lists, and clickable https links
 * without ever using dangerouslySetInnerHTML or showing raw ** symbols.
 */
function renderInline(line: string, keyPrefix: string): React.ReactNode[] {
  // Handle **bold**, markdown links [label](url), *italic*, and bare URLs
  const tokenRegex = /(\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\*[^*\n]+\*|https?:\/\/[^\s)]+)/g;
  const parts = line.split(tokenRegex);
  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-cs-text">
          {renderInline(part.slice(2, -2), `${key}-b`)}
        </strong>
      );
    }
    const mdLink = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/);
    if (mdLink) {
      return (
        <a
          key={key}
          href={mdLink[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-cs-cyan underline underline-offset-2 hover:text-blue-300 break-all"
        >
          {mdLink[1]}
        </a>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (/^https?:\/\/[^\s)]+$/.test(part)) {
      const cleanUrl = part.replace(/[.,;।]+$/, '');
      const trailing = part.slice(cleanUrl.length);
      return (
        <React.Fragment key={key}>
          <a
            href={cleanUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-cs-cyan underline underline-offset-2 hover:text-blue-300 break-all"
          >
            {cleanUrl}
          </a>
          {trailing}
        </React.Fragment>
      );
    }
    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

function FormattedChatText({ text }: { text: string }) {
  const lines = text.split(/\r?\n/);
  const blocks: React.ReactNode[] = [];
  let listItems: string[] = [];
  let listType: 'ul' | 'ol' | null = null;

  const flushList = (idx: number) => {
    if (!listItems.length || !listType) return;
    if (listType === 'ul') {
      blocks.push(
        <ul key={`ul-${idx}`} className="my-1.5 list-disc space-y-1 pl-4">
          {listItems.map((item, i) => (
            <li key={`li-${idx}-${i}`} className="leading-relaxed">
              {renderInline(item, `ul-${idx}-${i}`)}
            </li>
          ))}
        </ul>,
      );
    } else {
      blocks.push(
        <ol key={`ol-${idx}`} className="my-1.5 list-decimal space-y-1 pl-4">
          {listItems.map((item, i) => (
            <li key={`oli-${idx}-${i}`} className="leading-relaxed">
              {renderInline(item, `ol-${idx}-${i}`)}
            </li>
          ))}
        </ol>,
      );
    }
    listItems = [];
    listType = null;
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      flushList(idx);
      return;
    }
    const bulletMatch = trimmed.match(/^(?:[•\-*]|\u2022)\s+(.*)$/);
    const numMatch = trimmed.match(/^(?:\d+|[०-९]+|[೦-೯]+)[.)]\s+(.*)$/);
    if (bulletMatch) {
      if (listType && listType !== 'ul') flushList(idx);
      listType = 'ul';
      listItems.push(bulletMatch[1]);
    } else if (numMatch) {
      if (listType && listType !== 'ol') flushList(idx);
      listType = 'ol';
      listItems.push(numMatch[1]);
    } else {
      flushList(idx);
      blocks.push(
        <p key={`p-${idx}`} className="my-1 leading-relaxed">
          {renderInline(trimmed, `p-${idx}`)}
        </p>,
      );
    }
  });
  flushList(lines.length);

  return <div className="space-y-0.5 break-words">{blocks}</div>;
}

export const ShieldBot: React.FC = () => {
  const { t } = useTranslation();
  const { language, health } = useApp();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [lastMode, setLastMode] = useState<'cloudflare' | 'gemini_ai' | 'local_faq' | null>(null);
  const [lastFallbackNotice, setLastFallbackNotice] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      id: 1,
      sender: 'bot',
      text: INITIAL_GREETING[language] || INITIAL_GREETING.en,
      includeInHistory: false,
    },
  ]);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [keyboardBox, setKeyboardBox] = useState<{ bottom: number; maxHeight: number } | null>(null);

  const scrollMessagesToBottom = useCallback((smooth = false) => {
    const container = messagesContainerRef.current;
    if (!container) return;
    if (smooth) {
      container.scrollTo({ top: container.scrollHeight, behavior: 'smooth' });
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, []);

  // Track Visual Viewport API when ShieldBot is open so the COMPACT floating card
  // shifts cleanly above the mobile virtual keyboard and returns to its exact original
  // bottom-right size & position the moment the keyboard closes.
  useEffect(() => {
    if (!open || typeof window === 'undefined' || !window.visualViewport) {
      setKeyboardBox(null);
      return;
    }

    const vv = window.visualViewport;
    const update = () => {
      const keyboardOffset = Math.max(0, Math.round(window.innerHeight - (vv.offsetTop + vv.height)));
      if (keyboardOffset > 60) {
        setKeyboardBox({
          bottom: keyboardOffset + 12,
          maxHeight: Math.max(240, Math.round(vv.height - 24)),
        });
        window.requestAnimationFrame(() => scrollMessagesToBottom(false));
      } else {
        // Keyboard closed -> restore exact original CSS position & dimensions
        setKeyboardBox(null);
      }
    };

    update();
    vv.addEventListener('resize', update);
    vv.addEventListener('scroll', update);
    window.addEventListener('orientationchange', update);
    return () => {
      vv.removeEventListener('resize', update);
      vv.removeEventListener('scroll', update);
      window.removeEventListener('orientationchange', update);
    };
  }, [open, scrollMessagesToBottom]);

  // Scroll conversation internally when messages change while open
  useEffect(() => {
    if (!open) return;
    window.requestAnimationFrame(() => scrollMessagesToBottom(true));
  }, [open, messages.length, loading, scrollMessagesToBottom]);

  // Escape closes ShieldBot cleanly on tablets / keyboards
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  const cloudReady = Boolean((health as { cloudflare_configured?: boolean } | undefined)?.cloudflare_configured);
  const [consented, setConsented] = useState(() => {
    try { return sessionStorage.getItem(preference) === 'yes'; } catch { return false; }
  });
  const live = cloudReady && consented;
  const copy = notices[language] || notices.en;
  const changeMode = () => {
    if (loading || (!live && !window.confirm(copy[0]))) return;
    try {
      if (live) sessionStorage.removeItem(preference);
      else sessionStorage.setItem(preference, 'yes');
    } catch { /* Only keep the setting in memory if storage is blocked. */ }
    setConsented(!live);
    setLastMode(null);
    setLastFallbackNotice(null);
    setMessages(prev => prev.map(m => ({ ...m, includeInHistory: false })));
  };
  const geminiCap = health?.capabilities?.gemini_ai_chatbot;
  const healthGeminiConnected = Boolean(geminiCap?.enabled && geminiCap?.connected);
  const isLiveMode = live || lastMode === 'gemini_ai' || (lastMode === null && healthGeminiConnected);

  const sendMessage = async (textToSend?: string) => {
    const query = (textToSend ?? input).trim();
    if (!query || loading) return;

    const sessionHistory: Array<{ role: 'user' | 'model'; text: string }> = messages
      .filter((m) => m.includeInHistory !== false)
      .slice(-6)
      .map((m) => ({
        role: m.sender === 'user' ? 'user' : 'model',
        text: m.text,
      }));

    const userMsg: ChatMsg = { id: Date.now(), sender: 'user', text: query, includeInHistory: live };
    setMessages((prev) => [...prev, userMsg]);
    if (!textToSend) setInput('');
    setLoading(true);

    try {
      const resp = await api.chatbot(query, language, sessionHistory, live);
      const replyMode = resp.source === 'cloudflare' ? 'cloudflare' :
        resp.source === 'gemini_ai' ? 'gemini_ai' : 'local_faq';
      const unavailable = Boolean((resp as { gemini_unavailable?: boolean }).gemini_unavailable);
      setLastMode(replyMode);
      setLastFallbackNotice(unavailable ? (resp.notice || null) : null);
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: 'bot',
          text: resp.reply,
          source: resp.source,
          modelUsed: resp.model_used,
          notice: unavailable ? resp.notice : undefined,
          geminiUnavailable: unavailable,
          includeInHistory: live && replyMode === 'cloudflare',
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: 'bot',
          text: extractErrorMessage(err, 'ShieldBot could not respond right now. For emergencies in India, call 1930.'),
          includeInHistory: false,
        },
      ]);
    } finally {
      setLoading(false);
      window.setTimeout(() => scrollMessagesToBottom(true), 60);
    }
  };

  const clearChat = () => {
    setLastMode(null);
    setLastFallbackNotice(null);
    setMessages([
      {
        id: Date.now(),
        sender: 'bot',
        text: INITIAL_GREETING[language] || INITIAL_GREETING.en,
        includeInHistory: false,
      },
    ]);
  };

  const suggestedList = SUGGESTED[language] || SUGGESTED.en;

  const floatingPanelStyle: React.CSSProperties | undefined = keyboardBox
    ? {
        bottom: `${keyboardBox.bottom}px`,
        maxHeight: `${keyboardBox.maxHeight}px`,
      }
    : undefined;

  return (
    <>
      {/* Floating launcher with accessible hover/focus tooltip */}
      <div className="group fixed bottom-[max(1.25rem,env(safe-area-inset-bottom))] right-[max(1.25rem,env(safe-area-inset-right))] z-50 sm:bottom-6 sm:right-6">
        {!open && (
          <span
            role="tooltip"
            className="pointer-events-none absolute right-16 top-1/2 hidden -translate-y-1/2 whitespace-nowrap rounded-lg border border-cs-border bg-cs-card px-3 py-1.5 text-xs font-semibold text-cs-text opacity-0 shadow-lg transition-all duration-150 group-hover:translate-x-0 group-hover:opacity-100 group-focus-within:opacity-100 sm:block"
          >
            {t('chatbot.launcherTooltip')}
          </span>
        )}
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-label={open ? t('chatbot.closeLabel') : t('chatbot.openLabel')}
          aria-expanded={open}
          className="inline-flex h-14 w-14 items-center justify-center rounded-full border border-cyan-300/30 bg-gradient-to-br from-cs-accent to-cs-cyan text-white shadow-xl transition-all duration-200 hover:-translate-y-0.5 hover:scale-105 hover:shadow-glow focus:outline-none focus:ring-4 focus:ring-cs-cyan/40"
        >
          {open ? <X className="h-6 w-6" /> : <Bot className="h-6 w-6" />}
        </button>
      </div>

      {/* Original compact floating chat panel (shifts cleanly above virtual keyboard when open) */}
      {open && (
        <div
          role="dialog"
          aria-label="ShieldBot Chatbot"
          style={floatingPanelStyle}
          className="fixed bottom-24 right-4 z-50 flex h-[540px] max-h-[calc(100dvh-7.5rem)] w-[calc(100vw-2rem)] max-w-sm flex-col overflow-hidden rounded-2xl border border-cs-cyan/25 bg-cs-card shadow-2xl sm:right-6"
        >
          {/* Header */}
          <div className="flex shrink-0 items-center justify-between border-b border-cs-border bg-gradient-to-r from-cs-bg-secondary via-cs-card to-cs-bg-secondary px-4 py-3">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cs-cyan/30 bg-cs-accent/15 text-cs-cyan">
                <Bot className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <h2 className="font-heading text-sm font-bold text-cs-text">
                    {t('chatbot.title')}
                  </h2>
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                      isLiveMode
                        ? 'border-emerald-500/35 bg-emerald-500/15 text-emerald-700 dark:text-emerald-400'
                        : 'border-cs-border bg-cs-bg-secondary text-cs-muted'
                    }`}
                  >
                    {isLiveMode && (
                      <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                    )}
                    {isLiveMode ? t('chatbot.modeLive') : t('chatbot.modeFaq')}
                  </span>
                </div>
                <p className="truncate text-[11px] text-cs-muted">
                  {t('chatbot.subtitle')}
                </p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <button
                type="button"
                disabled={loading}
                onClick={clearChat}
                title={t('chatbot.clear')}
                aria-label={t('chatbot.clear')}
                className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-cs-muted transition hover:bg-cs-bg-secondary hover:text-cs-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70 sm:h-8 sm:w-8"
              >
                <Trash2 className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                title={t('chatbot.closeLabel')}
                aria-label={t('chatbot.closeLabel')}
                className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-cs-muted transition hover:bg-cs-bg-secondary hover:text-cs-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cs-cyan/70 sm:h-8 sm:w-8"
              >
                <X className="h-5 w-5 sm:h-4 sm:w-4" />
              </button>
            </div>
          </div>

          {/* Concise AI availability & privacy notice */}
          <div className="flex shrink-0 items-start gap-2 border-b border-cs-border bg-cs-bg-secondary/75 px-3.5 py-2 text-[11px] leading-snug text-cs-muted">
            {lastFallbackNotice ? (
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
            ) : (
              <Info
                className={`mt-0.5 h-3.5 w-3.5 shrink-0 ${
                  isLiveMode ? 'text-emerald-600 dark:text-emerald-400' : 'text-cs-cyan'
                }`}
              />
            )}
            <span className="flex-1" aria-live="polite">
              {lastFallbackNotice || (live ? (lastMode === 'local_faq' ? copy[3] : copy[4])
                : isLiveMode ? t('chatbot.externalNotice') : t('chatbot.offlineNotice'))}
            </span>
            {cloudReady && (
              <button type="button" disabled={loading} onClick={changeMode}
                className="shrink-0 rounded-lg border border-cs-border px-2 py-1 font-semibold text-cs-cyan disabled:opacity-50">
                {live ? copy[2] : copy[1]}
              </button>
            )}
          </div>

          {/* Scrollable Messages */}
          <div
            ref={messagesContainerRef}
            className="min-h-0 flex-1 space-y-3 overflow-y-auto overflow-x-hidden overscroll-contain px-4 py-3.5"
          >
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${m.sender === 'user' ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-sm ${
                    m.sender === 'user'
                      ? 'rounded-br-sm bg-cs-accent text-white whitespace-pre-line break-words'
                      : 'rounded-bl-sm border border-cs-border bg-cs-bg-secondary text-cs-text'
                  }`}
                >
                  {m.sender === 'user' ? m.text : <FormattedChatText text={m.text} />}
                </div>
                {m.sender === 'bot' && m.source && (
                  <span
                    className={`mt-1 px-1 text-[10px] ${
                      m.geminiUnavailable ? 'text-amber-600 dark:text-amber-400' : 'text-cs-muted'
                    }`}
                  >
                    {(m.source === 'gemini_ai' || m.source === 'cloudflare')
                      ? t('chatbot.modeLive')
                      : m.geminiUnavailable
                        ? `${t('chatbot.modeFaq')} · ${t('chatbot.geminiUnavailableShort')}`
                        : t('chatbot.modeFaq')}
                  </span>
                )}
              </div>
            ))}
            {loading && (
              <div className="flex justify-start" aria-label={t('chatbot.thinking')}>
                <div className="inline-flex items-center gap-1.5 rounded-2xl rounded-bl-sm border border-cs-border bg-cs-bg-secondary px-3.5 py-2.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-cs-cyan motion-safe:animate-bounce [animation-delay:-0.2s]" />
                  <span className="h-1.5 w-1.5 rounded-full bg-cs-cyan motion-safe:animate-bounce [animation-delay:-0.1s]" />
                  <span className="h-1.5 w-1.5 rounded-full bg-cs-cyan motion-safe:animate-bounce" />
                </div>
              </div>
            )}
          </div>

          {/* Suggested questions — compactly hidden when keyboard leaves minimal height */}
          {messages.length <= 2 && !(keyboardBox && keyboardBox.maxHeight < 360) && (
            <div className="flex shrink-0 flex-wrap gap-1.5 border-t border-cs-border bg-cs-bg-secondary/50 px-3 py-2">
              {suggestedList.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => sendMessage(q)}
                  className="rounded-full border border-cs-border bg-cs-card px-2.5 py-1 text-[11px] font-medium text-cs-muted transition hover:border-cs-cyan hover:text-cs-cyan"
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          {/* Pinned Input Bar (always visible above mobile virtual keyboard, >=16px prevents iOS auto-zoom) */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="flex shrink-0 items-center gap-2 border-t border-cs-border bg-cs-bg-secondary p-3"
          >
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              enterKeyHint="send"
              autoComplete="off"
              placeholder={t('chatbot.placeholder')}
              aria-label={t('chatbot.placeholder')}
              className="min-w-0 flex-1 rounded-xl border border-cs-border bg-cs-card px-3.5 py-2.5 text-base leading-snug text-cs-text placeholder:text-cs-muted focus:border-cs-accent focus:outline-none focus:ring-2 focus:ring-cs-accent/30 sm:text-xs"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label={t('chatbot.send')}
              className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-cs-accent text-white shadow-soft transition hover:bg-blue-500 disabled:opacity-50 sm:h-10 sm:w-10"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>
      )}
    </>
  );
};
