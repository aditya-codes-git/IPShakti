import test from 'node:test';
import assert from 'node:assert/strict';
import { voicePreferences, speechChunks, spokenAnswer, selectSpeechVoice } from '../src/lib/use-voice.ts';
import { KokoroPlayer } from '../src/lib/kokoro-player.ts';

test('Kokoro keeps its model warm, caches replay and ignores cancelled audio', async t => {
  const previousWorker=globalThis.Worker, previousContext=globalThis.AudioContext;
  const workers=[], contexts=[];
  class FakeWorker {
    constructor() { workers.push(this); }
    postMessage(value) { this.sent=value; }
    terminate() { this.terminated=true; }
    emit(data) { this.onmessage({data:{id:this.sent.id,...data}}); }
  }
  class FakeContext {
    currentTime=2; state='running'; destination={}; sources=[];
    constructor() { contexts.push(this); }
    async resume() {}
    async close() { this.closed=true; }
    createBuffer(channels,length,rate) { return {duration:length/rate,copyToChannel() {}}; }
    createBufferSource() {
      const source={playbackRate:{value:1},connect(){},disconnect(){},start(time){this.startTime=time;},stop(){this.stopped=true;}};
      this.sources.push(source); return source;
    }
  }
  globalThis.Worker=FakeWorker; globalThis.AudioContext=FakeContext;
  const player=new KokoroPlayer();
  t.mock.timers.enable({apis:['setTimeout']});
  try {
    let finished=0; const errors=[], statuses=[];
    const play=async text=>player.play(text,1.25,message=>statuses.push(message),()=>finished++,error=>errors.push(error));
    await play('Do not claim compliance.');
    assert.equal(workers[0].sent.type,'speak');
    for(let i=0;i<2;i++) workers[0].emit({type:'audio',samples:new Float32Array(24000),sampleRate:24000});
    assert.ok(contexts[0].sources[1].startTime>=contexts[0].sources[0].startTime+1);
    workers[0].emit({type:'done'}); assert.equal(finished,0);
    contexts[0].sources.forEach(source=>source.onended());
    assert.equal(finished,1); assert.notEqual(workers[0].terminated,true);
    await play('Do not claim compliance.');
    assert.equal(workers.length,1); assert.equal(contexts[1].sources.length,2);
    contexts[1].sources.forEach(source=>source.onended()); assert.equal(finished,2);
    await play('Second reply.');
    assert.equal(workers.length,1);
    const oldId=workers[0].sent.id;
    player.stop();
    workers[0].emit({id:oldId,type:'audio',samples:new Float32Array(24000),sampleRate:24000});
    assert.equal(contexts[2].sources.length,0); assert.notEqual(workers[0].terminated,true);
    await play('Slow reply.');
    workers[0].emit({type:'status',phase:'generating',text:'Generating segment 1…'});
    t.mock.timers.tick(45001);
    assert.match(errors[0],/too slow/); assert.equal(workers[0].terminated,true);
    await play('A final reply.');
    const worker=workers[1];
    worker.emit({type:'audio',samples:new Float32Array(24000),sampleRate:24000});
    worker.emit({type:'status',phase:'generating',text:'Generating speech segment 2…'});
    contexts[4].sources[0].onended();
    assert.equal(statuses.at(-1),'Generating speech segment 2…');
    player.release();
    assert.equal(worker.terminated,true);
    assert.equal(contexts[4].closed,true);
  } finally { player.dispose(); t.mock.timers.reset(); globalThis.Worker=previousWorker; globalThis.AudioContext=previousContext; }
});

test('voice preferences reject invalid metadata and default automatic playback off', () => {
  const value=voicePreferences({rate:99,auto_speak:'yes',input_language:'unsupported',voices:{mr:'device-voice',hi:4}});
  assert.equal(value.auto_speak,false);assert.equal(value.rate,1);assert.equal(value.input_language,'auto');assert.deepEqual(value.voices,{mr:'device-voice'});
});
test('speech chunking preserves native text and negations', () => {
  const text='हे अनुपालन प्रमाणपत्र नाही. Section 3(p) बद्दल स्रोत तपासा. '.repeat(12).trim();
  const chunks=speechChunks(text);
  assert.ok(chunks.length>1);assert.ok(chunks.every(chunk=>chunk.length<=180));assert.equal(chunks.join(' '),text);
});
test('missing native voice never falls back to a different language', () => {
  const voices=[{lang:'en-US',voiceURI:'english',localService:true},{lang:'hi-IN',voiceURI:'hindi',localService:false}];
  assert.equal(selectSpeechVoice(voices,'mr'),undefined);
  assert.equal(selectSpeechVoice(voices,'hi')?.voiceURI,'hindi');
});
test('voice selection respects language and explicit device preference', () => {
  const voices=[{lang:'mr-IN',voiceURI:'remote',localService:false},{lang:'mr_IN',voiceURI:'local',localService:true},{lang:'en-US',voiceURI:'english',localService:true}];
  assert.equal(selectSpeechVoice(voices,'mr')?.voiceURI,'local');
  assert.equal(selectSpeechVoice(voices,'mr','remote')?.voiceURI,'remote');
  assert.equal(selectSpeechVoice(voices,'mr','english')?.voiceURI,'local');
});
test('spoken response excludes source URLs and never reads claims on a withheld answer', () => {
  const response={status:'abstained',message:'Answer withheld.',claims:[{text:'This claim must not be read.'}],limitations:[],disclaimer:'',evidence:[]};
  assert.equal(spokenAnswer(response),'Answer withheld.');
  const accepted={...response,status:'answered',message:'Source-backed answer.',claims:[{text:'This does not establish eligibility.'}],limitations:['Check https://example.org and phase1-1234-demo-v1.'],disclaimer:'Not legal advice.'};
  const spoken=spokenAnswer(accepted);assert.ok(spoken.includes('does not'));assert.ok(spoken.includes('Not legal advice'));assert.ok(!spoken.includes('https://'));assert.ok(!spoken.includes('phase1-1234'));
});


test('neural speech chunks retain legal wording and prefer complete sentences', async () => {
  const { sentenceChunks } = await import('../src/lib/speech-text.ts');
  const text = 'Section 3(p) does not allow traditional knowledge to be patented. ' + 'A source citation does not certify compliance. '.repeat(15);
  const chunks = sentenceChunks(text.trim());
  assert.ok(chunks.length > 1);
  assert.equal(chunks[0], 'Section 3(p) does not allow traditional knowledge to be patented.');
  assert.ok(chunks.every(chunk => chunk.length <= 280));
  assert.equal(chunks.join(' '), text.trim());
  assert.ok(chunks.some(chunk => chunk.endsWith('.')));
});


test('worker does not initialize WebGPU or download fp32 weights', async () => {
  const {readFile}=await import('node:fs/promises');
  const worker=await readFile(new URL('../src/lib/kokoro.worker.ts',import.meta.url),'utf8');
  assert.doesNotMatch(worker,/requestAdapter|device:\s*['"]webgpu|dtype:\s*['"]fp32/);
});
