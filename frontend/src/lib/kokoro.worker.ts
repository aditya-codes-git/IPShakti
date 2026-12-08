import { KokoroTTS } from 'kokoro-js';
import { env } from '@huggingface/transformers';
import { sentenceChunks } from './speech-text';

// Use one CPU worker; do not compete with the browser renderer for GPU memory.
env.allowLocalModels = false;
if (env.backends.onnx.wasm) env.backends.onnx.wasm.numThreads = 1;
type Job = { id:number; text:string; rate:number };
let model: Promise<KokoroTTS> | undefined;
const backend = 'wasm';
let pending: Job | null = null;
let latest = 0;
let running = false;
const send = (id:number, data:object) => { if (id === latest) self.postMessage({id,...data}); };

async function load(id:number): Promise<KokoroTTS> {
  if (model) return model;
  send(id,{type:'status',phase:'loading',text:'Loading lightweight CPU voice. First use downloads model files…'});
  model = KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX', {
    dtype:'q8', device:'wasm',
    progress_callback:(progress:{status?:string;progress?:number})=>{
      if(progress.status==='progress' && typeof progress.progress==='number') send(latest,{type:'status',phase:'loading',text:`Loading Kokoro CPU voice file: ${Math.round(progress.progress)}%`});
    },
  });
  return model;
}

async function drain() {
  if (running) return;
  running = true;
  try {
    while (pending) {
      const job:Job = pending; pending = null;
      try {
        const tts = await load(job.id);
        const chunks = sentenceChunks(job.text,220);
        for (let index=0;index<chunks.length && job.id===latest;index++) {
          const started = performance.now();
          send(job.id,{type:'status',phase:'generating',text:`Generating speech segment ${index+1} of ${chunks.length} (CPU)…`});
          const result = await tts.generate(chunks[index],{voice:'af_heart',speed:job.rate});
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
