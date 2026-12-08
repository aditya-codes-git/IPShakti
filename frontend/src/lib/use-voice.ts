import { useCallback, useEffect, useRef, useState } from 'react';
import type { Answer, AnswerLanguage } from '@/types';
import { OrpheusPlayer } from './orpheus-player.ts';

export type MediaApi = <T>(path: string, init?: RequestInit) => Promise<T>;
export type VoicePreferences = { auto_speak: boolean; rate: number; input_language: AnswerLanguage };
export function voicePreferences(value: unknown): VoicePreferences {
  const data = value && typeof value === 'object' ? value as Partial<VoicePreferences> : {};
  return { auto_speak: data.auto_speak === true, rate: typeof data.rate === 'number' && data.rate >= .75 && data.rate <= 1.5 ? data.rate : 1,
    input_language: ['auto','en','hi','mr'].includes(data.input_language ?? '') ? data.input_language! : 'auto' };
}

export function spokenAnswer(answer: Answer) {
  const blocks = [answer.message];
  if (answer.status === 'answered') blocks.push(...(answer.review ? [answer.review.scope,...answer.review.findings.flatMap(finding => [finding.observation,finding.explanation])] : []), ...answer.claims.map(claim => claim.text), ...answer.limitations, answer.disclaimer);
  return blocks.join(' ').replace(/https?:\/\/\S+/g, '').replace(/\bphase1-[A-Za-z0-9-]+\b/g,'').replace(/\s+/g, ' ').trim();
}

export function useSpeech(preferences: VoicePreferences, api: MediaApi) {
  const [activeId,setActiveId]=useState<string|null>(null);
  const [error,setError]=useState('');
  const [status,setStatus]=useState('');
  const player=useRef<OrpheusPlayer|null>(null);
  const version=useRef(0);
  const stop=useCallback(()=>{version.current++;player.current?.stop();setActiveId(null);setStatus('');},[]);
  useEffect(()=>()=>{version.current++;player.current?.dispose();},[]);
  function speak(answer:Answer,id:string){
    stop();setError('');
    if((answer.language??'en')!=='en'){setError('Spoken replies are available in English only. Hindi and Marathi text and voice input remain available.');return;}
    if(typeof AudioContext==='undefined'){setError('Audio playback is unavailable in this browser.');return;}
    const sequence=version.current;player.current??=new OrpheusPlayer(api);setActiveId(id);
    setStatus('Preparing Orpheus English speech…');
    void player.current.play(spokenAnswer(answer),preferences.rate,message=>{if(sequence===version.current)setStatus(message);},
      ()=>{if(sequence===version.current){setActiveId(null);setStatus('');}},
      message=>{if(sequence===version.current){setActiveId(null);setStatus('');setError(message);}});
  }
  return {activeId,status,error,speak,stop,clearError:()=>setError('')};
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
