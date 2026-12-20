import { useCallback, useEffect, useState } from 'react';
import {
  speechService,
  type SpeechLang,
  type SpeechState,
  type SpeechWarning,
} from '../services/speechService';

export type { SpeechLang, SpeechWarning };

/**
 * Reactive React hook backed by the centralised `speechService` singleton.
 * Passing `ownerId` scopes `speaking`, `paused`, and `warning` UI state to the
 * specific Listen button while preventing overlapping audio across the app.
 */
export function useSpeech(ownerId?: string) {
  const [state, setState] = useState<SpeechState>(() => speechService.getState());

  useEffect(() => {
    return speechService.subscribe(setState);
  }, []);

  const isOwner = ownerId ? state.activeId === ownerId : true;
  const speaking = isOwner && state.speaking;
  const paused = isOwner && state.paused;
  const voiceWarning = isOwner ? state.warning : null;

  const speak = useCallback(
    (text: string, lang: SpeechLang = 'en') => {
      void speechService.speak(text, lang, ownerId);
    },
    [ownerId],
  );

  const pause = useCallback(() => speechService.pause(), []);
  const resume = useCallback(() => speechService.resume(), []);
  const stop = useCallback(() => speechService.stop(), []);
  const setRate = useCallback((nextRate: number) => speechService.setRate(nextRate), []);
  const hasVoiceFor = useCallback((lang: SpeechLang) => speechService.hasVoiceFor(lang), []);

  return {
    supported: state.supported,
    voicesLoaded: state.voicesLoaded,
    voices: state.voices,
    speaking,
    paused,
    rate: state.rate,
    setRate,
    voiceWarning,
    activeVoiceName: isOwner ? state.activeVoiceName : null,
    activeVoiceLang: isOwner ? state.activeVoiceLang : null,
    hasVoiceFor,
    speak,
    pause,
    resume,
    stop,
  };
}
