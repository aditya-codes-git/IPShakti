import { KokoroTTS } from 'kokoro-js';
import { env } from '@huggingface/transformers';
import { sentenceChunks } from './speech-text';

// Single-thread WASM works without cross-origin isolation and leaves UI work off this thread.
env.allowLocalModels = false;
if (env.backends.onnx.wasm) env.backends.onnx.wasm.numThreads = 1;
let model: Promise<KokoroTTS> | undefined;
let working = false;
self.onmessage = async (event: MessageEvent<{ text: string; rate: number }>) => {
  if (working) return;
  working = true;
  try {
    if (!model) {
      self.postMessage({ type:'status', text:'Downloading/loading Kokoro voice. First playback takes longer…' });
      model = KokoroTTS.from_pretrained('onnx-community/Kokoro-82M-v1.0-ONNX', {
        dtype:'q8', device:'wasm',
        progress_callback: (progress: { status?: string; progress?: number }) => {
          if (progress.status === 'progress' && typeof progress.progress === 'number') {
            self.postMessage({ type:'status', text:`Loading Kokoro voice file: ${Math.round(progress.progress)}%` });
          }
        },
      });
    }
    const tts = await model;
    console.info('[IPShakti speech] Kokoro ready; browser WASM, q8, English af_heart');
    self.postMessage({ type:'status', text:'Preparing natural speech on this device…' });
    for (const text of sentenceChunks(event.data.text)) {
      const result = await tts.generate(text, { voice:'af_heart', speed:event.data.rate });
      const samples = new Float32Array(result.audio);
      self.postMessage({ type:'audio', samples, sampleRate:result.sampling_rate }, { transfer:[samples.buffer] });
    }
    self.postMessage({ type:'done' });
  } catch {
    model = undefined;
    self.postMessage({ type:'error', text:'Kokoro could not load or generate speech. Check your connection or try another device. Text remains available.' });
  } finally { working = false; }
};
