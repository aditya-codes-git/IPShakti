import test from 'node:test';
import assert from 'node:assert/strict';
import {voicePreferences,spokenAnswer} from '../src/lib/use-voice.ts';
import {sentenceChunks} from '../src/lib/speech-text.ts';
import {OrpheusPlayer} from '../src/lib/orpheus-player.ts';

test('speech preferences default auto playback off and retain supported input languages',()=>{
  assert.deepEqual(voicePreferences({rate:99,auto_speak:'yes',input_language:'mr'}),{rate:1,auto_speak:false,input_language:'mr'});
});
test('speech chunks preserve legal wording within provider limits',()=>{
  const text='Section 3(p) does not permit patents for traditional knowledge. '+'A citation does not establish compliance. '.repeat(15).trim();
  const chunks=sentenceChunks(text,190);
  assert.ok(chunks.every(chunk=>chunk.length<=200));assert.equal(chunks.join(' '),text);
});
test('withheld answers never speak unverified claims',()=>{
  const text=spokenAnswer({message:'Answer withheld.',status:'abstained',claims:[{text:'Invented claim.'}],limitations:[],disclaimer:'Disclaimer'});
  assert.equal(text,'');
});
test('Orpheus prefetch is bounded, replay uses cache and Stop aborts requests',async()=>{
  const previous=globalThis.AudioContext;const contexts=[];let calls=0;
  class Context{
    currentTime=0;state='running';destination={};sources=[];
    constructor(){contexts.push(this);}
    async resume(){} async close(){this.closed=true;}
    async decodeAudioData(){return {duration:1,length:24000,numberOfChannels:1};}
    createBufferSource(){const source={playbackRate:{value:1},connect(){},disconnect(){},start(time){this.time=time;},stop(){this.stopped=true;}};this.sources.push(source);return source;}
  }
  globalThis.AudioContext=Context;
  const api=async()=>{calls++;return {audio:btoa('audio'),format:'wav'};};
  const player=new OrpheusPlayer(api);const errors=[];let finished=0;
  const text='The relevant provision needs careful review. '.repeat(18).trim();
  try{
    const pending=player.play(text,1,()=>{},()=>finished++,e=>errors.push(e));
    const flush=()=>new Promise(resolve=>setImmediate(resolve));
    await flush();assert.equal(contexts[0].sources.length,2);
    assert.ok(calls<=2);
    let index=0;
    while(finished===0){
      const source=contexts[0].sources[index++];assert.ok(source);source.onended();await flush();
    }
    await pending;assert.equal(finished,1);assert.deepEqual(errors,[]);
    const before=calls;
    const replay=player.play(text,1,()=>{},()=>finished++,e=>errors.push(e));await flush();
    assert.equal(calls,before);player.stop();await replay;assert.equal(contexts[1].closed,true);
    player.dispose();
    let signal;
    const stalled=new OrpheusPlayer(async(path,init)=>{signal=init.signal;return new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(new DOMException('Cancelled','AbortError'))));});
    const request=stalled.play('A new reply.',1,()=>{},()=>{},e=>errors.push(e));await flush();stalled.stop();await request;
    assert.equal(signal.aborted,true);assert.deepEqual(errors,[]);stalled.dispose();
  }finally{player.dispose();globalThis.AudioContext=previous;}
});


test('read aloud includes only answer paragraphs, without interface or source boilerplate',()=>{
  const answer={status:'answered',message:'Source-backed orientation for your selected jurisdiction.',
    claims:[{text:'Traditional knowledge is excluded under Section 3(p).'},{text:'Changing a ratio does not automatically establish patentability.'}],
    review:{scope:'Provisional label route',findings:[{observation:'Observation',explanation:'Review-only note'}]},
    limitations:['Limited source snapshot'],disclaimer:'Information, not legal advice.',
    evidence:[{title:'Read complete documents',url:'https://example.org/document.pdf'}]};
  assert.equal(spokenAnswer(answer),'Traditional knowledge is excluded under Section 3(p). Changing a ratio does not automatically establish patentability.');
});
