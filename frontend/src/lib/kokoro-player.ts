type Update = (message: string) => void;

// Own worker, audio graph and cancellation together. Never send answer text to a TTS server.
export class KokoroPlayer {
  private worker: Worker | null = null;
  private context: AudioContext | null = null;
  private version = 0;
  private sources = new Set<AudioBufferSourceNode>();

  stop() {
    this.version++;
    this.worker?.terminate(); this.worker = null;
    this.sources.forEach(source => { try { source.stop(); } catch { /* Already ended. */ } });
    this.sources.clear();
    void this.context?.close().catch(() => {}); this.context = null;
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
      const worker = new Worker(new URL('./kokoro.worker.ts', import.meta.url), { type:'module' });
      this.worker = worker;
      let nextStart = context.currentTime;
      let done = false;
      const complete = () => {
        if (version !== this.version || !done || this.sources.size) return;
        this.stop(); finished();
      };
      const fail = (message: string) => { if (version !== this.version) return; this.stop(); failed(message); };
      worker.onerror = () => fail('Natural voice could not start. Check your connection or try another browser.');
      worker.onmessage = (event: MessageEvent) => {
        if (version !== this.version) return;
        const data = event.data;
        if (data.type === 'status') update(data.text);
        if (data.type === 'error') fail(data.text);
        if (data.type === 'done') { done = true; complete(); }
        if (data.type === 'audio') {
          try {
            const buffer = context.createBuffer(1,data.samples.length,data.sampleRate);
            buffer.copyToChannel(data.samples,0);
            const source = context.createBufferSource(); source.buffer = buffer;
            source.playbackRate.value = 1; source.connect(context.destination);
            this.sources.add(source);
            source.onended = () => { this.sources.delete(source); source.disconnect(); complete(); };
            const start = Math.max(nextStart,context.currentTime + .025);
            nextStart = start + buffer.duration;
            source.start(start); update('Reading with Kokoro natural voice…');
          } catch { fail('Audio playback could not finish. Tap Read aloud to retry.'); }
        }
      };
      worker.postMessage({text,rate});
    } catch {
      if (version === this.version) { this.stop(); failed('Playback was blocked or unavailable. Tap Read aloud to retry.'); }
    }
  }
}
