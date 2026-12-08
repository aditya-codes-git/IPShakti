import { KokoroTTS } from 'kokoro-js';
import { env } from '@huggingface/transformers';
import { sentenceChunks } from './speech-text';

// Single-thread WASM remains the fallback when browser GPU inference is unavailable.
env.allowLocalModels = false;
if (env.backends.onnx.wasm) env.backends.onnx.wasm.numThreads = 1;
type Job = { id:number; text:string; rate:number };
let model: Promise<KokoroTTS> | undefined;
let backend = 'wasm';
let pending: Job | null = null;
let latest = 0;
let running = false;
const send = (id:number, data:object) => { if (id === latest) self.postMessage({id,...data}); };

async function load(id:number, cpuOnly=false): Promise<KokoroTTS> {
  if (model) return model;
  model = (async () => {
    const gpu = (navigator as Navigator & {gpu?:{requestAdapter:()=>Promise<unknown>}}).gpu;
    let accelerated = false;
    if (!cpuOnly && gpu) { try { accelerated = !!(await gpu.requestAdapter()); } catch { /* CPU fallback. */ } }
    backend = accelerated ? 'webgpu' : 'wasm';
    const progress_callback = (progress:{status?:string;progress?:number}) => {
      if (progress.status === 'progress' && typeof progress.progress === 'number') send(latest,{type:'status',phase:'loading',text:`Loading Kokoro ${backend} voice file: ${Math.round(progress.progress)}%`});
    };
    send(id,{type:'status',phase:'loading',text:accelerated ? 'Loading GPU-accelerated voice. First use downloads larger model files…' : 'Loading CPU voice. First use downloads model files…'});
    try {
      return await KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX', {
        dtype:accelerated ? 'fp32' : 'q8', device:accelerated ? 'webgpu' : 'wasm', progress_callback,
      });
    } catch (error) {
      if (!accelerated) throw error;
      backend = 'wasm';
      send(latest,{type:'status',phase:'loading',text:'GPU initialization failed. Loading CPU voice…'});
      return KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX',{dtype:'q8',device:'wasm',progress_callback});
    }
  })();
  return model;
}

async function drain() {
  if (running) return;
  running = true;
  try {
    while (pending) {
      const job:Job = pending; pending = null;
      try {
        let tts = await load(job.id);
        const chunks = sentenceChunks(job.text,220);
        for (let index=0;index<chunks.length && job.id===latest;index++) {
          const started = performance.now();
          send(job.id,{type:'status',phase:'generating',text:`Generating speech segment ${index+1} of ${chunks.length} (${backend === 'webgpu' ? 'GPU' : 'CPU'})…`});
          let result;
          try { result = await tts.generate(chunks[index],{voice:'af_heart',speed:job.rate}); }
          catch (error) {
            if (backend !== 'webgpu') throw error;
            model = undefined; tts = await load(job.id,true);
            send(job.id,{type:'status',phase:'generating',text:`Generating speech segment ${index+1} of ${chunks.length} (CPU)…`});
            result = await tts.generate(chunks[index],{voice:'af_heart',speed:job.rate});
          }
          if (job.id!==latest) break;
          const samples = new Float32Array(result.audio);
          const seconds = samples.length/result.sampling_rate;
          console.info('[IPShakti speech] segment', {backend,segment:index+1,generation_ms:Math.round(performance.now()-started),audio_seconds:Math.round(seconds*10)/10});
          self.postMessage({id:job.id,type:'audio',samples,sampleRate:result.sampling_rate},{transfer:[samples.buffer]});
        }
        send(job.id,{type:'done'});
      } catch (error) {
        console.warn('[IPShakti speech] generation failed', {backend,error:error instanceof Error ? error.name : 'UnknownError'});
        model = undefined;
        send(job.id,{type:'error',text:'Natural speech failed on this device. Retry or use the text answer.'});
      }
    }
  } finally { running = false; }
}
self.onmessage = (event:MessageEvent<Job & {type:'speak'|'cancel'}>) => {
  latest = event.data.id;
  pending = event.data.type === 'speak' ? event.data : null;
  void drain();
};
