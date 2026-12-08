import { useCallback, useEffect, useRef, useState } from 'react';
import type { Answer, AnswerLanguage } from '@/types';
import { KokoroPlayer } from './kokoro-player.ts';
import { sentenceChunks } from './speech-text.ts';

export type MediaApi = <T>(path: string, init?: RequestInit) => Promise<T>;
export type VoicePreferences = { auto_speak: boolean; rate: number; input_language: AnswerLanguage; voices: Record<string, string> };
export function voicePreferences(value: unknown): VoicePreferences {
  const data = value && typeof value === 'object' ? value as Partial<VoicePreferences> : {};
  return { auto_speak: data.auto_speak === true, rate: typeof data.rate === 'number' && data.rate >= .75 && data.rate <= 1.5 ? data.rate : 1,
    input_language: ['auto','en','hi','mr'].includes(data.input_language ?? '') ? data.input_language! : 'auto',
    voices: data.voices && typeof data.voices === 'object' ? Object.fromEntries(Object.entries(data.voices).filter(([,v]) => typeof v === 'string')) : {} };
}

export function spokenAnswer(answer: Answer) {
  const blocks = [answer.message];
  if (answer.status === 'answered') blocks.push(...(answer.review ? [answer.review.scope,...answer.review.findings.flatMap(finding => [finding.observation,finding.explanation])] : []), ...answer.claims.map(claim => claim.text), ...answer.limitations, answer.disclaimer);
  return blocks.join(' ').replace(/https?:\/\/\S+/g, '').replace(/\bphase1-[A-Za-z0-9-]+\b/g,'').replace(/\s+/g, ' ').trim();
}

export function speechChunks(text: string, maximum = 180) {
  const chunks: string[] = []; let current = '';
  for (const word of text.split(/\s+/)) {
    if (current && current.length + word.length + 1 > maximum) { chunks.push(current); current = ''; }
    current += (current ? ' ' : '') + word;
  }
  if (current) chunks.push(current);
  return chunks;
}

export function selectSpeechVoice(voices: SpeechSynthesisVoice[], language: string, preferred?: string) {
  const matching = voices.filter(voice => voice.lang.toLowerCase().replace('_','-').split('-')[0] === language);
  return matching.find(voice => voice.voiceURI === preferred) ?? matching.find(voice => voice.localService) ?? matching[0];
}

export function useSpeech(preferences: VoicePreferences) {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const kokoro = useRef<KokoroPlayer | null>(null);
  const version = useRef(0);
  const utterance = useRef<SpeechSynthesisUtterance | null>(null);
  const halt = useCallback((release: boolean) => { if (release) kokoro.current?.release(); else kokoro.current?.stop(); setStatus(''); version.current++; if ('speechSynthesis' in window) window.speechSynthesis.cancel(); utterance.current = null; setActiveId(null); }, []);
  const stop = useCallback(() => halt(true), [halt]);
  useEffect(() => {
    if (!('speechSynthesis' in window)) return () => { kokoro.current?.dispose(); };
    const update = () => setVoices(window.speechSynthesis.getVoices());
    update(); window.speechSynthesis.addEventListener('voiceschanged', update);
    return () => { kokoro.current?.dispose(); version.current++; window.speechSynthesis.cancel(); window.speechSynthesis.removeEventListener('voiceschanged', update); };
  }, []);
  function speak(answer: Answer, id: string) {
    halt(false); setError('');
    const language = answer.language ?? 'en';
    if (language === 'en') {
      if (typeof Worker === 'undefined' || typeof AudioContext === 'undefined') { setError('Natural speech is unavailable in this browser. Text remains available.'); return; }
      const sequence = version.current;
      kokoro.current ??= new KokoroPlayer(); setActiveId(id);
      setStatus('Loading Kokoro voice. First use downloads model files to this device…');
      void kokoro.current.play(spokenAnswer(answer),preferences.rate, message => { if (version.current === sequence) setStatus(message); },
        () => { if (version.current === sequence) { setActiveId(null); setStatus(''); } },
        message => { if (version.current === sequence) { setActiveId(null); setStatus(''); setError(message); } });
      return;
    }
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) { setError('Spoken replies are unavailable in this browser.'); return; }
    const voice = selectSpeechVoice(window.speechSynthesis.getVoices(),language,preferences.voices[language]);
    if (!voice) { setError(`No ${language === 'mr' ? 'Marathi' : language === 'hi' ? 'Hindi' : 'English'} voice is available on this device. The text answer remains available.`); return; }
    setStatus('Reading with a device voice. Kokoro English voice does not support this language.');
    const chunks = sentenceChunks(spokenAnswer(answer));
    const sequence = version.current;
    let index = 0;
    setActiveId(id);
    function next() {
      if (version.current !== sequence) return;
      if (index === chunks.length) { utterance.current = null; setActiveId(null); setStatus(''); return; }
      const item = new SpeechSynthesisUtterance(chunks[index++]);
      utterance.current = item; item.voice = voice; item.lang = voice.lang; item.rate = preferences.rate;
      item.onend = next;
      item.onerror = event => { if (version.current !== sequence) return; stop(); if (event.error !== 'canceled' && event.error !== 'interrupted') setError('Playback could not start or finish. Tap Read aloud to retry, or use the text answer.'); };
      try { window.speechSynthesis.speak(item); } catch { stop(); setError('Playback was blocked. Tap Read aloud to retry.'); }
    }
    window.speechSynthesis.resume(); next();
  }
  return { voices, activeId, status, error, speak, stop, clearError: () => setError('') };
}

export function useRecorder(api: MediaApi, onTranscript: (text: string) => void, stopSpeech: () => void) {
  const [state, setState] = useState<'idle' | 'starting' | 'recording' | 'transcribing'>('idle');
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState('');
  const [supported, setSupported] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const request = useRef<AbortController | null>(null);
  const version = useRef(0);
  const active = useRef(false);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  const transcriptCallback = useRef(onTranscript); transcriptCallback.current = onTranscript;
  function release() { timers.current.forEach(clearTimeout); timers.current = []; stream.current?.getTracks().forEach(track => track.stop()); stream.current = null; }
  const cancel = useCallback(() => {
    version.current++; active.current = false; request.current?.abort();
    if (recorder.current?.state === 'recording') recorder.current.stop();
    recorder.current = null; release(); setState('idle'); setSeconds(0);
  }, []);
  useEffect(() => { setSupported(!!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined' && window.isSecureContext); return cancel; }, [cancel]);
  function stop() { if (recorder.current?.state === 'recording') recorder.current.stop(); }
  async function start(language: AnswerLanguage) {
    if (active.current) return;
    setError(''); stopSpeech(); active.current = true; setState('starting'); setSeconds(0);
    const sequence = ++version.current;
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') throw new Error('Recording is unsupported. Use a recent browser over HTTPS or type your question.');
      const input = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation:true, noiseSuppression:true, channelCount:1 } });
      if (version.current !== sequence) { input.getTracks().forEach(track => track.stop()); return; }
      stream.current = input;
      const mime = ['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm'].find(type => MediaRecorder.isTypeSupported(type));
      if (!mime) throw new Error('No supported audio recording format is available. Type your question instead.');
      const instance = new MediaRecorder(input, { mimeType:mime, audioBitsPerSecond:64000 });
      recorder.current = instance;
      let chunks: Blob[] = []; let size = 0;
      instance.ondataavailable = event => {
        if (version.current !== sequence) return;
        size += event.data.size;
        if (size > 5*1024*1024) { cancel(); setError('Recording is too large. Keep the question shorter.'); return; }
        if (event.data.size) chunks.push(event.data);
      };
      instance.onerror = () => { if (version.current === sequence) { cancel(); setError('Recording failed. Check microphone access and try again.'); } };
      instance.onstop = () => {
        if (version.current !== sequence) { chunks = []; return; }
        release();
        const audio = new Blob(chunks, { type:instance.mimeType }); chunks = [];
        if (!audio.size) { cancel(); setError('No audio was recorded. Try again.'); return; }
        setState('transcribing'); const controller = new AbortController(); request.current = controller;
        const timeout = setTimeout(() => controller.abort(), 50000); timers.current.push(timeout);
        void api<{text:string}>(`/api/media/transcribe?language=${language}`, { method:'POST',headers:{'Content-Type':audio.type},body:audio,signal:controller.signal })
          .then(result => { if (version.current === sequence) { if (result.text.trim()) transcriptCallback.current(result.text); else setError('No clear speech was found. Try again or type your question.'); } })
          .catch(reason => { if (version.current === sequence) setError(reason instanceof Error && reason.name !== 'AbortError' ? reason.message : 'Transcription timed out. Try again or type your question.'); })
          .finally(() => { clearTimeout(timeout); if (version.current === sequence) { active.current = false; setState('idle'); recorder.current = null; request.current = null; } });
      };
      instance.start(500); setState('recording');
      const began = Date.now();
      const tick = () => { if (version.current !== sequence || instance.state !== 'recording') return; setSeconds(Math.floor((Date.now()-began)/1000)); timers.current.push(setTimeout(tick,1000)); };
      tick(); timers.current.push(setTimeout(() => instance.state === 'recording' && instance.stop(),60000));
    } catch (reason) {
      if (version.current !== sequence) return;
      cancel();
      const name = reason instanceof Error ? reason.name : '';
      setError(name === 'NotAllowedError' ? 'Microphone permission was denied. Allow access in your browser or type your question.' : name === 'NotFoundError' ? 'No microphone was found. Connect one or type your question.' : reason instanceof Error ? reason.message : 'Microphone could not start.');
    }
  }
  return { state, seconds, error, supported, start, stop, cancel, clearError: () => setError('') };
}
