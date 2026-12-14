import type { Answer } from '@/types';
import { useEffect, useId, useState } from 'react';
import { ChevronDown, Circle, Sparkles } from 'lucide-react';
import { BurstSupernovaCoreLoader } from './ui/burst-supernova-core-loader';
import { HeartStairCascadeLoader } from './ui/heart-stair-cascade-loader';

/** Adapted to the existing Framer Motion/lucide stack. Steps are observed events,
 * never a timed simulation of retrieval, reasoning or successful validation. */
export function ThoughtLine({working,steps=[],label='Researching…',elapsed,heavy=false,ordinary=false,answer}: {working:boolean;steps?:string[];label?:string;elapsed?:number;heavy?:boolean;ordinary?:boolean;answer?:Answer}) {
  const [open,setOpen]=useState(false),[seconds,setSeconds]=useState(0),id=useId();
  useEffect(()=>{if(!working)return;const start=performance.now();const timer=setInterval(()=>setSeconds((performance.now()-start)/1000),250);return()=>clearInterval(timer);},[working]);
  useEffect(()=>setOpen(false),[working]);
  return <div className="thought-line" data-working={working}><button className="thought-line-head" type="button" disabled={working} aria-expanded={!working&&open} aria-controls={working?undefined:id} onClick={()=>setOpen(value=>!value)}>
    {working ? ordinary ? <BurstSupernovaCoreLoader dotSize={3} gap={2} color="var(--task-orange)"/> : <HeartStairCascadeLoader dotSize={3} gap={2} color={heavy?'var(--task-red)':'var(--task-blue)'}/> : <Sparkles size={15}/>}
    <span>{working?label:'Research trace'}</span>{(working||elapsed!==undefined)&&<small>{(elapsed??seconds).toFixed(1)}s</small>}{!working&&<ChevronDown size={14}/>}</button>
    {!working&&open&&<div id={id} className="thought-line-trace"><p>Observed stages; a stage notification does not establish that a check passed.</p>{steps.length?<ol>{steps.map((step,index)=><li key={index}><Circle size={7}/>{step}</li>)}</ol>:<p>No stage telemetry was recorded for this saved response.</p>}{answer&&<dl className="native-trace-metadata">{answer.retrieval?.mode&&<div><dt>Retrieval</dt><dd>{answer.retrieval.mode}</dd></div>}{answer.retrieval?.fallback_reason&&<div><dt>Retrieval limitation</dt><dd>{answer.retrieval.fallback_reason}</dd></div>}{answer.routing?.model&&<div><dt>Answer model</dt><dd>{answer.routing.model}</dd></div>}{answer.routing?.capacity_fallback&&<div><dt>Provider recovery</dt><dd>Capacity fallback used</dd></div>}<div><dt>Evidence status</dt><dd>{answer.evidence_status}</dd></div><div><dt>Response status</dt><dd>{answer.status}</dd></div></dl>}</div>}
  </div>;
}
