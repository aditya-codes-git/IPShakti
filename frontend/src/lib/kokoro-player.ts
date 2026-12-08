type Update = (message: string) => void;
type AudioChunk = {samples:Float32Array; sampleRate:number};

// Own worker, audio graph and cancellation together. Never send answer text to a TTS server.
export class KokoroPlayer {
  private worker: Worker | null = null;
  private context: AudioContext | null = null;
  private version = 0;
  private sources = new Set<AudioBufferSourceNode>();
  private deadline: ReturnType<typeof setTimeout> | undefined;
  private cache = new Map<string,AudioChunk[]>();
  private cacheBytes = 0;
  private readonly cacheLimit = 12*1024*1024;

  // Stop sound immediately; let an in-flight inference finish without unloading the warm model.
  stop() {
    this.version++;
    clearTimeout(this.deadline);
    this.worker?.postMessage({type:'cancel',id:this.version});
    this.sources.forEach(source => { try { source.stop(); } catch { /* Already ended. */ } });
    this.sources.clear();
    void this.context?.close().catch(() => {}); this.context = null;
  }
  release() {
    this.stop(); this.worker?.terminate(); this.worker = null;
  }
  dispose() {
    this.release();
    this.cache.clear(); this.cacheBytes = 0;
  }
  private remember(key:string,chunks:AudioChunk[],bytes:number) {
    if (bytes > this.cacheLimit) return;
    while (this.cache.size && this.cacheBytes+bytes>this.cacheLimit) {
      const oldest = this.cache.keys().next().value!;
      const previous = this.cache.get(oldest)!;
      this.cacheBytes -= previous.reduce((size,chunk)=>size+chunk.samples.byteLength,0);
      this.cache.delete(oldest);
    }
    this.cache.set(key,chunks); this.cacheBytes += bytes;
  }

  async play(text: string, rate: number, update: Update, finished: () => void, failed: Update) {
    this.stop();
    const version = this.version;
    try {
      this.context = new AudioContext();
      const context = this.context;
      await context.resume();
      if (version !== this.version) return;
      if (context.state !== 'running') throw new Error('Playback blocked');
      let nextStart = context.currentTime;
      let done = false;
      let generating = 'Preparing natural speech…';
      const key = JSON.stringify([rate,text]);
      const chunks:AudioChunk[] = []; let bytes=0;
      const complete = () => {
        if (version !== this.version || !done || this.sources.size) return;
        this.stop(); finished();
      };
      const fail = (message:string) => {
        if (version!==this.version) return;
        this.stop(); this.worker?.terminate(); this.worker=null; failed(message);
      };
      const arm = (loading=false) => {
        clearTimeout(this.deadline);
        this.deadline = setTimeout(()=>fail(loading ? 'Voice loading timed out. Check your connection and retry.' : 'Speech generation is too slow on this device. Try another device or use the text answer.'),loading ? 180000 : 45000);
      };
      const schedule = (chunk:AudioChunk) => {
        const buffer = context.createBuffer(1,chunk.samples.length,chunk.sampleRate);
        buffer.copyToChannel(chunk.samples,0);
        const source=context.createBufferSource(); source.buffer=buffer;
        source.playbackRate.value=1; source.connect(context.destination); this.sources.add(source);
        source.onended=()=>{
          this.sources.delete(source); source.disconnect();
          if (version!==this.version) return;
          if (!done && !this.sources.size) update(generating);
          complete();
        };
        const start=Math.max(nextStart,context.currentTime+.025);
        nextStart=start+buffer.duration; source.start(start);
        update('Reading with Kokoro natural voice…');
      };
      const cached=this.cache.get(key);
      if (cached) {
        console.info('[IPShakti speech] replay cache hit');
        for(const chunk of cached) schedule(chunk);
        done=true; complete(); return;
      }
      if (!this.worker) this.worker=new Worker(new URL('./kokoro.worker.ts',import.meta.url),{type:'module'});
      const worker=this.worker;
      worker.onerror=()=>fail('Natural voice could not start. Check your connection or try another browser.');
      worker.onmessage=(event:MessageEvent)=>{
        if (version!==this.version || event.data.id!==version) return;
        const data=event.data;
        if(data.type==='status') {
          generating=data.text;
          if(!this.sources.size) update(data.text);
          arm(data.phase==='loading');
        }
        if(data.type==='error') fail(data.text);
        if(data.type==='done') {
          clearTimeout(this.deadline); done=true;
          if(chunks.length) this.remember(key,chunks,bytes);
          complete();
        }
        if(data.type==='audio') {
          try {
            const chunk:AudioChunk={samples:data.samples,sampleRate:data.sampleRate};
            bytes+=chunk.samples.byteLength;
            if(bytes<=this.cacheLimit) chunks.push(chunk); else chunks.length=0;
            schedule(chunk); arm();
          } catch { fail('Audio playback could not finish. Tap Read aloud to retry.'); }
        }
      };
      arm(true);
      worker.postMessage({type:'speak',id:version,text,rate});
    } catch {
      if(version===this.version) { this.stop(); failed('Playback was blocked or unavailable. Tap Read aloud to retry.'); }
    }
  }
}
