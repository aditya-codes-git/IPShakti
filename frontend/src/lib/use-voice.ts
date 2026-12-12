import { VoiceRecorder, type RecorderState } from './voice-recorder.ts';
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
  if (answer.status !== 'answered') return '';
  const kind=answer.routing?.dialogue?.kind;
  const text=answer.claims.length?answer.claims.map(claim => claim.text).join(' '):['general','verification','research_status'].includes(kind??'')?answer.message:'';
  return text.replace(/https?:\/\/\S+/g, '').replace(/\s+/g, ' ').trim();
}

export function useSpeech(preferences: VoicePreferences, api: MediaApi, accountId='') {
  const [activeId,setActiveId]=useState<string|null>(null);
  const [error,setError]=useState('');
  const [status,setStatus]=useState('');
  const [paused,setPaused]=useState(false);
  const [paragraph,setParagraph]=useState<number|undefined>(undefined);
  const player=useRef<OrpheusPlayer|null>(null);
  const version=useRef(0);
  const account=useRef(accountId);
  const stop=useCallback(()=>{version.current++;player.current?.stop();setActiveId(null);setStatus('');setPaused(false);},[]);
  useEffect(()=>()=>{version.current++;player.current?.dispose();},[]);
  useEffect(()=>{if(account.current!==accountId){stop();player.current?.dispose();player.current=null;account.current=accountId;setError('');}},[accountId,stop]);
  function speak(answer:Answer,id:string,claimIndex?:number){
    if(account.current!==accountId){player.current?.dispose();player.current=null;account.current=accountId;}
    stop();setError('');
    if((answer.language??'en')!=='en'){setError('Spoken replies are available in English only. Hindi and Marathi text and voice input remain available.');return;}
    if(typeof AudioContext==='undefined'){setError('Audio playback is unavailable in this browser.');return;}
    const text=claimIndex===undefined?spokenAnswer(answer):answer.status==='answered'?answer.claims[claimIndex]?.text??'':'';if(!text)return;
    const sequence=version.current;player.current??=new OrpheusPlayer(api);setActiveId(id);
    setParagraph(claimIndex);
    setStatus('Preparing Orpheus English speech…');
    void player.current.play(text,preferences.rate,message=>{if(sequence===version.current)setStatus(message);},
      ()=>{if(sequence===version.current){setActiveId(null);setStatus('');}},
      message=>{if(sequence===version.current){setActiveId(null);setStatus('');setError(message);}},id,answer.request_id,claimIndex);
  }
  async function togglePause(){
    const sequence=version.current;const current=player.current;if(!current||!activeId)return;
    try{if(current.paused){await current.resume();if(sequence===version.current){setPaused(false);setStatus('Reading with Orpheus English voice…');}}
      else{await current.pause();if(sequence===version.current){setPaused(true);setStatus('Playback paused');}}}
    catch{if(sequence===version.current){stop();setError('Playback could not resume. Start reading again.');}}
  }
  return {activeId,status,error,speak,stop,paused,paragraph,togglePause,clearError:()=>setError('')};
}

export function useRecorder(api:MediaApi,onTranscript:(text:string,warnings:string[])=>void,stopSpeech:()=>void){
  const [state,setState]=useState<RecorderState>('idle');const [seconds,setSeconds]=useState(0);
  const [level,setLevel]=useState(0);const [error,setError]=useState('');const [supported,setSupported]=useState(false);
  const transcript=useRef(onTranscript);transcript.current=onTranscript;
  const engine=useRef<VoiceRecorder|null>(null);
  if(!engine.current)engine.current=new VoiceRecorder(api,{state:setState,seconds:setSeconds,level:setLevel,error:setError,
    transcript:(text,warnings)=>transcript.current(text,warnings)});
  useEffect(()=>{if(!engine.current)engine.current=new VoiceRecorder(api,{state:setState,seconds:setSeconds,level:setLevel,error:setError,transcript:(text,warnings)=>transcript.current(text,warnings)});setSupported(!!navigator.mediaDevices?.getUserMedia&&typeof MediaRecorder!=='undefined'&&window.isSecureContext);
    return ()=>{engine.current?.dispose();engine.current=null;};},[]);
  return {state,seconds,level,error,supported,start:(language:AnswerLanguage)=>{stopSpeech();return engine.current!.start(language==='hi-Latn'?'hi':language);},
    stop:()=>engine.current?.stop(),cancel:()=>engine.current?.cancel(),clearError:()=>setError('')};
}
