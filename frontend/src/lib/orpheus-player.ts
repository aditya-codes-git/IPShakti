import { sentenceChunks } from './speech-text.ts';
type Update = (message:string)=>void;
type Api = <T>(path:string,init?:RequestInit)=>Promise<T>;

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
  constructor(api:Api) {this.api=api;}
  stop() {
    this.version++; this.request?.abort(); this.request=null;
    this.waiting?.(); this.waiting=null;
    this.sources.forEach(source=>{try{source.stop();}catch{/* Already ended. */}});this.sources.clear();
    void this.context?.close().catch(()=>{});this.context=null;
  }
  dispose(){this.stop();this.cache.clear();this.bytes=0;}
  private remember(text:string,buffer:AudioBuffer){
    const bytes=buffer.length*buffer.numberOfChannels*4;
    if(bytes>this.limit)return;
    while(this.cache.size && this.bytes+bytes>this.limit){
      const key=this.cache.keys().next().value!;const old=this.cache.get(key)!;
      this.bytes-=old.length*old.numberOfChannels*4;this.cache.delete(key);
    }
    this.cache.set(text,buffer);this.bytes+=bytes;
  }
  async play(text:string,rate:number,update:Update,finished:()=>void,failed:Update){
    this.stop();const version=this.version;
    const controller=new AbortController();this.request=controller;
    try{
      const context=new AudioContext();this.context=context;
      await context.resume();
      if(version!==this.version)return;
      if(context.state!=='running')throw new Error('Playback blocked. Tap Read aloud to retry.');
      const chunks=sentenceChunks(text,190);
      let done=false;let nextStart=context.currentTime;
      const complete=()=>{if(version===this.version && done && !this.sources.size){this.stop();finished();}};
      for(let index=0;index<chunks.length && version===this.version;index++){
        // Keep at most two segments queued, with one provider request in flight.
        if(this.sources.size>=2)await new Promise<void>(resolve=>{this.waiting=resolve;});
        if(version!==this.version)return;
        const chunk=chunks[index];let buffer=this.cache.get(chunk);
        if(!buffer){
          if(!this.sources.size)update(`Preparing English speech segment ${index+1} of ${chunks.length}…`);
          const timer=setTimeout(()=>controller.abort(),30000);
          try{
            const result=await this.api<{audio:string;format:string}>('/api/media/speak',{method:'POST',body:JSON.stringify({text:chunk,language:'en'}),signal:controller.signal});
            if(version!==this.version)return;
            const bytes=Uint8Array.from(atob(result.audio),char=>char.charCodeAt(0));
            buffer=await context.decodeAudioData(bytes.buffer);
            if(version!==this.version)return;
            this.remember(chunk,buffer);
          }finally{clearTimeout(timer);}
        }
        const source=context.createBufferSource();source.buffer=buffer;source.playbackRate.value=rate;
        source.connect(context.destination);this.sources.add(source);
        source.onended=()=>{
          this.sources.delete(source);source.disconnect();this.waiting?.();this.waiting=null;
          if(version!==this.version)return;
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
