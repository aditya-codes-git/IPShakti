type Api=<T>(path:string,init?:RequestInit)=>Promise<T>;
export type RecorderState='idle'|'starting'|'recording'|'transcribing';
type Callbacks={state:(state:RecorderState)=>void;seconds:(value:number)=>void;level:(value:number)=>void;
  error:(text:string)=>void;transcript:(text:string,warnings:string[])=>void};
export function silentInput(frames:number,peak:number){return frames>=4&&peak<.0005;}

/** Owns tracks, timers and late-result fencing independently of React rendering. */
export class VoiceRecorder {
  private recorder:MediaRecorder|null=null;private stream:MediaStream|null=null;
  private request:AbortController|null=null;private timers=new Set<ReturnType<typeof setTimeout>>();
  private context:AudioContext|null=null;private version=0;private active=false;private disposed=false;
  private callbacks:Callbacks;
  private api:Api;
  constructor(api:Api,callbacks:Callbacks){this.api=api;this.callbacks=callbacks;}
  private later(callback:()=>void,ms:number){const timer=setTimeout(()=>{this.timers.delete(timer);callback();},ms);this.timers.add(timer);return timer;}
  private release(){
    this.timers.forEach(clearTimeout);this.timers.clear();
    this.stream?.getTracks().forEach(track=>track.stop());this.stream=null;
    void this.context?.close().catch(()=>{});this.context=null;if(!this.disposed)this.callbacks.level(0);
  }
  cancel(){
    this.version++;this.active=false;this.request?.abort();this.request=null;
    const recorder=this.recorder;this.recorder=null;
    if(recorder?.state==='recording')recorder.stop();
    this.release();if(!this.disposed){this.callbacks.state('idle');this.callbacks.seconds(0);}
  }
  dispose(){this.disposed=true;this.cancel();}
  stop(){if(this.recorder?.state==='recording')this.recorder.stop();}
  async start(language:string){
    if(this.active||this.disposed)return;
    const sequence=++this.version;this.active=true;this.callbacks.error('');this.callbacks.state('starting');this.callbacks.seconds(0);
    try{
      if(!globalThis.navigator?.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined')throw new Error('Recording is unsupported. Use a recent browser over HTTPS or type your question.');
      const permissionTimer=this.later(()=>{if(sequence===this.version){this.cancel();this.callbacks.error('Microphone permission is still pending. Allow access, then retry, or type your question.');}},30000);
      const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,channelCount:1}});
      clearTimeout(permissionTimer);this.timers.delete(permissionTimer);
      if(sequence!==this.version||this.disposed){stream.getTracks().forEach(track=>track.stop());return;}
      this.stream=stream;
      for(const track of stream.getTracks())track.addEventListener?.('ended',()=>{if(sequence===this.version){this.cancel();this.callbacks.error('The microphone disconnected. Your typed text is still available. Reconnect and retry.');}},{once:true});
      const mime=['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm'].find(type=>MediaRecorder.isTypeSupported(type));
      if(!mime)throw new Error('No supported recording format is available. Type your question instead.');
      const recorder=new MediaRecorder(stream,{mimeType:mime,audioBitsPerSecond:64000});this.recorder=recorder;
      let chunks:Blob[]=[];let size=0;let frames=0;let peak=0;
      if(typeof AudioContext!=='undefined'){
        try{
          const context=new AudioContext();this.context=context;const analyser=context.createAnalyser();analyser.fftSize=256;
          const source=context.createMediaStreamSource(stream);source.connect(analyser);
          const samples=new Float32Array(analyser.fftSize);
          const meter=()=>{
            if(sequence!==this.version||recorder.state!=='recording')return;
            if(context.state==='running'){
              analyser.getFloatTimeDomainData(samples);const rms=Math.sqrt(samples.reduce((sum,value)=>sum+value*value,0)/samples.length);
              frames++;peak=Math.max(peak,rms);this.callbacks.level(Math.min(1,rms*8));
            }
            this.later(meter,100);
          };
          void context.resume().catch(()=>{});this.later(meter,100);
        }catch{/* Transcription remains available when an input meter is unsupported. */}
      }
      recorder.ondataavailable=event=>{
        if(sequence!==this.version)return;
        size+=event.data.size;
        if(size>5*1024*1024){this.cancel();this.callbacks.error('Recording is too large. Keep the question shorter.');return;}
        if(event.data.size)chunks.push(event.data);
      };
      recorder.onerror=()=>{if(sequence===this.version){this.cancel();this.callbacks.error('Recording failed. Check microphone access and try again.');}};
      recorder.onstop=()=>{
        if(sequence!==this.version){chunks=[];return;}
        this.release();const audio=new Blob(chunks,{type:recorder.mimeType});chunks=[];
        if(!audio.size||silentInput(frames,peak)){
          this.cancel();this.callbacks.error(!audio.size?'No audio was recorded. Try again.':'No audible input was detected. Check the microphone or type your question.');return;
        }
        this.callbacks.state('transcribing');const request=new AbortController();this.request=request;
        const timeout=this.later(()=>request.abort(),50000);
        void this.api<{text:string;uncertainties?:string[]}>(`/api/media/transcribe?language=${language}`,{method:'POST',headers:{'Content-Type':audio.type},body:audio,signal:request.signal})
          .then(result=>{if(sequence===this.version&&!this.disposed){if(result.text.trim())this.callbacks.transcript(result.text,result.uncertainties??[]);else this.callbacks.error('No clear speech was found. Try again or type your question.');}})
          .catch(reason=>{if(sequence===this.version&&!this.disposed)this.callbacks.error(reason instanceof Error&&reason.name!=='AbortError'?reason.message:'Transcription timed out. Try again or type your question.');})
          .finally(()=>{clearTimeout(timeout);this.timers.delete(timeout);if(sequence===this.version&&!this.disposed){this.active=false;this.recorder=null;this.request=null;this.callbacks.state('idle');}});
      };
      recorder.start(500);this.callbacks.state('recording');const began=Date.now();
      const tick=()=>{if(sequence!==this.version||recorder.state!=='recording')return;this.callbacks.seconds(Math.floor((Date.now()-began)/1000));this.later(tick,1000);};
      tick();this.later(()=>recorder.state==='recording'&&recorder.stop(),60000);
    }catch(reason){
      if(sequence!==this.version||this.disposed)return;
      this.cancel();const name=reason instanceof Error?reason.name:'';
      this.callbacks.error(name==='NotAllowedError'?'Microphone permission was denied. Allow access in your browser or type your question.':
        name==='NotFoundError'?'No microphone was found. Connect one or type your question.':
        name==='NotReadableError'?'The microphone is busy or unavailable. Close other recording apps and retry.':reason instanceof Error?reason.message:'Microphone could not start.');
    }
  }
}
