import test from 'node:test';
import assert from 'node:assert/strict';
import { voicePreferences, speechChunks, spokenAnswer, selectSpeechVoice } from '../src/lib/use-voice.ts';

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
