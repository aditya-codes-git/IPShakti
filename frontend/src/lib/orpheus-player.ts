import { sentenceChunks } from './speech-text.ts';
type Update = (message:string)=>void;
type Api = <T>(path:string,init?:RequestInit)=>Promise<T>;
type SpeechJob={id:string;token:string;segments:string[];voice_key:string};
function abortable<T>(operation:Promise<T>,signal:AbortSignal):Promise<T>{
  if(signal.aborted)return Promise.reject(new DOMException('Cancelled','AbortError'));
  return new Promise((resolve,reject)=>{
    const abort=()=>reject(new DOMException('Cancelled','AbortError'));
    signal.addEventListener('abort',abort,{once:true});
    operation.then(value=>{signal.removeEventListener('abort',abort);resolve(value);},error=>{signal.removeEventListener('abort',abort);reject(error);});
  });
}

export class OrpheusPlayer {
  private context:AudioContext|null=null;
  private request:AbortController|null=null;
  private sources=new Set<AudioBufferSourceNode>();
  private version=0;
  private waiting:(()=>void)|null=null;
  private cache=new Map<string,AudioBuffer>();
  private bytes=0;
  private limit=8*1024*1024;
  private api:Api;
  private job:SpeechJob|null=null;
  constructor(api:Api) {this.api=api;}
  stop() {
    this.version++; this.request?.abort(); this.request=null;
    const job=this.job;this.job=null;
    if(job)void this.api(`/api/media/speech-jobs/${job.id}`,{method:'DELETE',headers:{'X-Speech-Token':job.token}}).catch(()=>{});
    this.waiting?.(); this.waiting=null;
    this.sources.forEach(source=>{source.onended=null;try{source.stop();}catch{/* Already ended. */}});this.sources.clear();
    void this.context?.close().catch(()=>{});this.context=null;
  }
  dispose(){this.stop();this.cache.clear();this.bytes=0;}
  get paused(){return this.context?.state==='suspended';}
  async pause(){await this.context?.suspend();}
  async resume(){await this.context?.resume();}
  private remember(text:string,buffer:AudioBuffer){
    const bytes=buffer.length*buffer.numberOfChannels*4;
    if(bytes>this.limit)return;
    const previous=this.cache.get(text);if(previous){this.bytes-=previous.length*previous.numberOfChannels*4;this.cache.delete(text);}
    while(this.cache.size && this.bytes+bytes>this.limit){
      const key=this.cache.keys().next().value!;const old=this.cache.get(key)!;
      this.bytes-=old.length*old.numberOfChannels*4;this.cache.delete(key);
    }
    this.cache.set(text,buffer);this.bytes+=bytes;
  }
  async play(text:string,rate:number,update:Update,finished:()=>void,failed:Update,turnId?:string,answerRequestId?:string,claimIndex?:number){
    this.stop();const version=this.version;
    const controller=new AbortController();this.request=controller;
    try{
      const context=new AudioContext();this.context=context;
      await context.resume();
      if(version!==this.version)return;
      if(context.state!=='running')throw new Error('Playback blocked. Tap Read aloud to retry.');
      let job:SpeechJob|null=null;
      if(turnId){
        const timer=setTimeout(()=>controller.abort(),15000);
        try{job=await this.api<SpeechJob>('/api/media/speech-jobs',{method:'POST',body:JSON.stringify({turn_id:turnId,answer_request_id:answerRequestId,claim_index:claimIndex}),signal:controller.signal});}
        finally{clearTimeout(timer);}
        if(version!==this.version){if(job)void this.api(`/api/media/speech-jobs/${job.id}`,{method:'DELETE',headers:{'X-Speech-Token':job.token}}).catch(()=>{});return;}
        this.job=job;
      }
      const chunks=job?.segments??sentenceChunks(text,190);
      let done=false;let nextStart=context.currentTime;
      const complete=()=>{if(version===this.version && done && !this.sources.size){this.stop();finished();}};
      for(let index=0;index<chunks.length && version===this.version;index++){
        // Keep at most two segments queued, with one provider request in flight.
        if(this.sources.size>=2)await new Promise<void>(resolve=>{this.waiting=resolve;});
        if(version!==this.version)return;
        const chunk=chunks[index];const cacheKey=(job?.voice_key??'legacy')+'\0'+chunk;let buffer=this.cache.get(cacheKey);
        if(!buffer){
          if(!this.sources.size)update(`Preparing English speech segment ${index+1} of ${chunks.length}…`);
          const timer=setTimeout(()=>controller.abort(),30000);
          try{
            const result=await this.api<{audio:string;format:string}>(job?`/api/media/speech-jobs/${job.id}/${index}`:'/api/media/speak',{
              method:'POST',headers:job?{'X-Speech-Token':job.token}:undefined,
              body:job?undefined:JSON.stringify({text:chunk,language:'en'}),signal:controller.signal});
            if(version!==this.version)return;
            if(result.format!=='wav'||typeof result.audio!=='string'||result.audio.length>3*1024*1024)throw new Error('Speech audio could not be read safely.');
            const bytes=Uint8Array.from(atob(result.audio),char=>char.charCodeAt(0));
            buffer=await abortable(context.decodeAudioData(bytes.buffer),controller.signal);
            if(version!==this.version)return;
            this.remember(cacheKey,buffer);
          }finally{clearTimeout(timer);}
        }
        const source=context.createBufferSource();source.buffer=buffer;source.playbackRate.value=rate;
        source.connect(context.destination);this.sources.add(source);
        source.onended=()=>{
          source.disconnect();
          if(version!==this.version)return;
          this.sources.delete(source);this.waiting?.();this.waiting=null;
          if(!done && !this.sources.size)update('Preparing the next English speech segment…');
          complete();
        };
        const start=Math.max(nextStart,context.currentTime+.025);nextStart=start+buffer.duration/rate;
        source.start(start);update('Reading with Orpheus English voice…');
      }
      done=true;complete();
    }catch(error){
      if(version!==this.version)return;
      this.stop();failed(error instanceof Error && error.name!=='AbortError' ? error.message : 'English speech timed out. Retry or use the text answer.');
    }
  }
}
