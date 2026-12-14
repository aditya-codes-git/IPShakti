import test from 'node:test';
import assert from 'node:assert/strict';
import {dragSidebarWidth,readSidebarLayout} from '../src/lib/sidebar-size';

test('sidebar defaults and persisted values stay within the expanded bounds',()=>{
  assert.deepEqual(readSidebarLayout(null),{width:250,collapsed:false});
  assert.deepEqual(readSidebarLayout('{"width":300,"collapsed":true}'),{width:300,collapsed:true});
  assert.deepEqual(readSidebarLayout('{"width":900,"collapsed":false}'),{width:360,collapsed:false});
  assert.deepEqual(readSidebarLayout('{"width":12,"collapsed":true}'),{width:210,collapsed:true});
  for(const value of ['broken','null','{}','{"width":"300","collapsed":false}','{"width":280,"collapsed":"false"}'])
    assert.deepEqual(readSidebarLayout(value),{width:250,collapsed:false});
});
test('dragging collapses below 210 and requires twelve pixels of hysteresis to reopen',()=>{
  assert.deepEqual(dragSidebarWidth(210,false),{width:210,collapsed:false});
  assert.deepEqual(dragSidebarWidth(209,false),{width:64,collapsed:true});
  assert.deepEqual(dragSidebarWidth(211,true),{width:64,collapsed:true});
  assert.deepEqual(dragSidebarWidth(221,true),{width:64,collapsed:true});
  assert.deepEqual(dragSidebarWidth(222,true),{width:222,collapsed:false});
  assert.deepEqual(dragSidebarWidth(215,false),{width:215,collapsed:false});
});
test('dragging cannot grow beyond 360 or produce a negative collapsed width',()=>{
  assert.deepEqual(dragSidebarWidth(9999,false),{width:360,collapsed:false});
  assert.deepEqual(dragSidebarWidth(-100,false),{width:64,collapsed:true});
});
