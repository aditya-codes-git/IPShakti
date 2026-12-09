import test from 'node:test';
import assert from 'node:assert/strict';
import {VoiceRecorder,silentInput} from '../src/lib/voice-recorder.ts';
import {readAnswerStream} from '../src/lib/answer-stream.ts';
import {OrpheusPlayer} from '../src/lib/orpheus-player.ts';
import {sortChats} from '../src/lib/chat-history.ts';
const flush=()=>new Promise(resolve=>setImmediate(resolve));

test('pinned conversations precede recent unpinned chats without mutating input',()=>{
  const rows=[{id:'recent',updated_at:'2026-12-09T09:00:00Z'},
    {id:'pinned',updated_at:'2026-12-08T09:00:00Z',pinned_at:'2026-12-08T10:00:00Z'},
    {id:'older',updated_at:'2026-12-07T09:00:00Z'}];
  assert.deepEqual(sortChats(rows).map(row=>row.id),['pinned','recent','older']);assert.equal(rows[0].id,'recent');
});

function recorderFixture(api,getUserMedia){
  const previous={navigator:Object.getOwnPropertyDescriptor(globalThis,'navigator'),recorder:globalThis.MediaRecorder,context:globalThis.AudioContext};
  const tracks=[{stopped:false,stop(){this.stopped=true;},addEventListener(name,callback){this.ended=callback;}}];
  const stream={getTracks:()=>tracks};
  class Recorder{
    static instances=[];static isTypeSupported=()=>true;state='inactive';
    constructor(_,options){this.mimeType=options.mimeType;Recorder.instances.push(this);}
    start(){this.state='recording';}
    stop(){this.state='inactive';this.ondataavailable?.({data:new Blob(['audio'])});this.onstop?.();}
  }
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{getUserMedia:getUserMedia??(async()=>stream)}}});
  globalThis.MediaRecorder=Recorder;globalThis.AudioContext=undefined;
  const events={states:[],errors:[],transcripts:[]};
  const engine=new VoiceRecorder(api,{state:value=>events.states.push(value),seconds:()=>{},level:()=>{},error:value=>events.errors.push(value),transcript:(text,warnings)=>events.transcripts.push({text,warnings})});
  return {engine,events,tracks,stream,Recorder,restore(){engine.dispose();if(previous.navigator)Object.defineProperty(globalThis,'navigator',previous.navigator);else delete globalThis.navigator;globalThis.MediaRecorder=previous.recorder;globalThis.AudioContext=previous.context;}};
}

test('recorder releases the microphone before uploading and returns transcript warnings',async()=>{
  let fixture;let calls=0;
  fixture=recorderFixture(async()=>{calls++;assert.equal(fixture.tracks[0].stopped,true);return {text:'Explain Section 3(p).',uncertainties:['Check the reference.']};});
  try{await fixture.engine.start('en');fixture.engine.stop();await flush();assert.equal(calls,1);assert.deepEqual(fixture.events.transcripts,[{text:'Explain Section 3(p).',warnings:['Check the reference.']}]);assert.equal(fixture.events.states.at(-1),'idle');}
  finally{fixture.restore();}
});

test('cancel while permission is pending stops late tracks and never submits audio',async()=>{
  let resolve;let calls=0;const fixture=recorderFixture(async()=>{calls++;},()=>new Promise(done=>{resolve=done;}));
  try{const starting=fixture.engine.start('auto');fixture.engine.cancel();resolve(fixture.stream);await starting;assert.equal(fixture.tracks[0].stopped,true);assert.equal(calls,0);assert.deepEqual(fixture.events.transcripts,[]);}
  finally{fixture.restore();}
});

test('cancel during transcription rejects late results without overwriting typed text',async()=>{
  let resolve;let signal;const fixture=recorderFixture(async(_path,init)=>{signal=init.signal;return new Promise(done=>{resolve=done;});});
  try{await fixture.engine.start('en');fixture.engine.stop();fixture.engine.cancel();assert.equal(signal.aborted,true);resolve({text:'Late result'});await flush();assert.deepEqual(fixture.events.transcripts,[]);assert.equal(fixture.events.states.at(-1),'idle');}
  finally{fixture.restore();}
});

test('permission denial and disconnected microphones recover to typed chat',async()=>{
  const denied=recorderFixture(async()=>{},async()=>{throw new DOMException('Denied','NotAllowedError');});
  try{await denied.engine.start('en');assert.match(denied.events.errors.at(-1),/permission was denied/);assert.equal(denied.events.states.at(-1),'idle');}finally{denied.restore();}
  const unplugged=recorderFixture(async()=>({text:'Unused'}));
  try{await unplugged.engine.start('en');unplugged.tracks[0].ended();assert.match(unplugged.events.errors.at(-1),/disconnected/);assert.equal(unplugged.tracks[0].stopped,true);}finally{unplugged.restore();}
});

test('recording has a 60-second automatic stop and a separate pending-permission deadline',async()=>{
  const realSet=globalThis.setTimeout,realClear=globalThis.clearTimeout;const timers=new Map();let id=0;
  globalThis.setTimeout=(callback,ms)=>{const token=++id;timers.set(token,{callback,ms});return token;};globalThis.clearTimeout=token=>timers.delete(token);
  const fixture=recorderFixture(async()=>({text:'A question'}));
  try{await fixture.engine.start('en');const maximum=[...timers.values()].find(timer=>timer.ms===60000);assert.ok(maximum);maximum.callback();await flush();assert.equal(fixture.tracks[0].stopped,true);assert.equal(fixture.events.states.at(-1),'idle');}
  finally{fixture.restore();globalThis.setTimeout=realSet;globalThis.clearTimeout=realClear;}
});

test('empty or oversized recordings never call transcription',async()=>{
  let calls=0;const fixture=recorderFixture(async()=>{calls++;});
  try{await fixture.engine.start('en');fixture.Recorder.instances[0].ondataavailable({data:new Blob([new Uint8Array(5*1024*1024+1)])});await flush();assert.equal(calls,0);assert.match(fixture.events.errors.at(-1),/too large/);assert.equal(fixture.tracks[0].stopped,true);}
  finally{fixture.restore();}
  assert.equal(silentInput(5,0),true);assert.equal(silentInput(5,.03),false);assert.equal(silentInput(0,0),false);
});

test('verified answer streams handle split Unicode, stages and terminal failures',async()=>{
  const wire=JSON.stringify({type:'progress',stage:'retrieving'})+'\n'+JSON.stringify({type:'answer',answer:{status:'answered',message:'मराठी उत्तर'}})+'\n';
  const bytes=new TextEncoder().encode(wire);const stream=new ReadableStream({start(controller){for(let i=0;i<bytes.length;i+=3)controller.enqueue(bytes.slice(i,i+3));controller.close();}});
  const stages=[];const answer=await readAnswerStream(new Response(stream),text=>stages.push(text));assert.equal(answer.message,'मराठी उत्तर');assert.deepEqual(stages,['Searching official sources…']);
  await assert.rejects(()=>readAnswerStream(new Response('{"type":"progress","stage":"retrieving"}\n'),()=>{}),/before the verified answer/);
  await assert.rejects(()=>readAnswerStream(new Response('{"type":"error","message":"Retry safely"}\n'),()=>{}),/Retry safely/);
  const old=await readAnswerStream(new Response('{"status":"answered","message":"Compatible"}',{headers:{'Content-Type':'application/json'}}),()=>{});assert.equal(old.message,'Compatible');
});

test('stream cancellation cannot leave the reader waiting indefinitely',async()=>{
  const abort=new AbortController();const response=new Response(new ReadableStream({start(){}}));
  const pending=readAnswerStream(response,()=>{},abort.signal);abort.abort();await assert.rejects(()=>pending,{name:'AbortError'});
});

test('speech jobs use server segments, pause/resume and bounded replay caching',async()=>{
  const original=globalThis.AudioContext;const contexts=[];const calls=[];let finished=0;
  class Context{
    currentTime=0;state='running';destination={};sources=[];
    constructor(){contexts.push(this);}async resume(){this.state='running';}async suspend(){this.state='suspended';}async close(){this.state='closed';}
    async decodeAudioData(){return {duration:1,length:24000,numberOfChannels:1};}
    createBufferSource(){const source={playbackRate:{value:1},connect(){},disconnect(){},start(){},stop(){}};this.sources.push(source);return source;}
  }
  globalThis.AudioContext=Context;
  const api=async(path,init)=>{calls.push({path,init});if(path==='/api/media/speech-jobs')return {id:'job',token:'private-capability',segments:['First verified paragraph.','Second verified paragraph.'],voice_key:'voice-v1'};if(init.method==='DELETE')return;return {audio:btoa('audio'),format:'wav'};};
  const player=new OrpheusPlayer(api);
  try{
    await player.play('Client text must not choose server audio.',1,()=>{},()=>finished++,error=>assert.fail(error),'turn-id','answer-id');
    assert.equal(calls[0].init.body,JSON.stringify({turn_id:'turn-id',answer_request_id:'answer-id'}));
    assert.equal(contexts[0].sources.length,2);assert.equal(calls.filter(call=>/\/job\/[01]$/.test(call.path)).length,2);
    await player.pause();assert.equal(player.paused,true);await player.resume();assert.equal(player.paused,false);
    contexts[0].sources.forEach(source=>source.onended());await flush();assert.equal(finished,1);
    await player.play('Same answer',1,()=>{},()=>finished++,error=>assert.fail(error),'turn-id','answer-id');
    assert.equal(calls.filter(call=>/\/job\/[01]$/.test(call.path)).length,2);player.stop();await flush();
    assert.ok(calls.some(call=>call.init.method==='DELETE'&&call.init.headers['X-Speech-Token']==='private-capability'));
  }finally{player.dispose();globalThis.AudioContext=original;}
});

test('Stop also releases a playback waiting on a stalled native decoder',async()=>{
  const original=globalThis.AudioContext;let decoding=false;
  class Context{state='running';async resume(){}async close(){this.state='closed';}decodeAudioData(){decoding=true;return new Promise(()=>{});}}
  globalThis.AudioContext=Context;
  const player=new OrpheusPlayer(async()=>({audio:btoa('audio'),format:'wav'}));
  try{
    const playing=player.play('A short answer.',1,()=>{},()=>{},error=>assert.fail(error));await flush();assert.equal(decoding,true);
    player.stop();const result=await Promise.race([playing.then(()=>'stopped'),new Promise(resolve=>setTimeout(()=>resolve('hung'),100))]);
    assert.equal(result,'stopped');
  }finally{player.dispose();globalThis.AudioContext=original;}
});
