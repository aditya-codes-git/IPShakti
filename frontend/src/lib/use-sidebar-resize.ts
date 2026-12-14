import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react';
import { SIDEBAR, SIDEBAR_STORAGE_KEY, clampSidebarWidth, dragSidebarWidth, readSidebarLayout, type SidebarLayout } from './sidebar-size';

type Drag={pointerId:number;target:HTMLDivElement;startX:number;startWidth:number;initial:SidebarLayout;visible:number;collapsed:boolean;userSelect:string;cursor:string};

export function useSidebarResize() {
  const [layout,setLayout]=useState<SidebarLayout>(()=>{try{return readSidebarLayout(localStorage.getItem(SIDEBAR_STORAGE_KEY));}catch{return readSidebarLayout(null);}});
  const [dragging,setDragging]=useState(false),[snapping,setSnapping]=useState(false);
  const element=useRef<HTMLElement>(null),current=useRef(layout),drag=useRef<Drag|null>(null),frame=useRef<number|null>(null),snapTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  current.current=layout;

  function paint(width:number,expandedWidth:number){
    element.current?.style.setProperty('width',`${width}px`);
    element.current?.style.setProperty('--sidebar-width',`${expandedWidth}px`);
    drag.current?.target.setAttribute('aria-valuenow',String(width));
    drag.current?.target.setAttribute('aria-valuetext',width===SIDEBAR.collapsed?'Collapsed':`${Math.round(width)} pixels`);
  }
  function commit(next:SidebarLayout,animate=false){
    current.current=next;setLayout(next);setSnapping(animate);
    if(snapTimer.current)clearTimeout(snapTimer.current);
    if(animate)snapTimer.current=setTimeout(()=>setSnapping(false),200);
    try{localStorage.setItem(SIDEBAR_STORAGE_KEY,JSON.stringify(next));}catch{ /* Resizing still works when storage is unavailable. */ }
  }
  function finish(cancel=false){
    const active=drag.current;if(!active)return;
    drag.current=null;
    if(frame.current!==null)cancelAnimationFrame(frame.current);frame.current=null;
    document.body.style.userSelect=active.userSelect;document.body.style.cursor=active.cursor;
    // Collapsing retains the last settled expanded width, rather than the narrow snap boundary.
    const next=cancel?active.initial:{width:active.collapsed?active.initial.width:active.visible,collapsed:active.collapsed};
    paint(next.collapsed?SIDEBAR.collapsed:next.width,next.width);
    setDragging(false);commit(next);
    if(active.target.hasPointerCapture(active.pointerId))active.target.releasePointerCapture(active.pointerId);
  }
  useEffect(()=>{
    const blur=()=>finish();
    const escape=(event:globalThis.KeyboardEvent)=>{if(event.key==='Escape'&&drag.current){event.preventDefault();finish(true);}};
    const mobile=matchMedia('(max-width:880px)');const adapt=()=>{if(mobile.matches)finish();};
    window.addEventListener('blur',blur);window.addEventListener('keydown',escape);mobile.addEventListener('change',adapt);
    return()=>{
      window.removeEventListener('blur',blur);window.removeEventListener('keydown',escape);mobile.removeEventListener('change',adapt);
      if(frame.current!==null)cancelAnimationFrame(frame.current);if(snapTimer.current)clearTimeout(snapTimer.current);
      const active=drag.current;if(active){document.body.style.userSelect=active.userSelect;document.body.style.cursor=active.cursor;}
    };
  },[]);

  function start(event:PointerEvent<HTMLDivElement>){
    if(event.button!==0||!event.isPrimary||drag.current)return;
    event.preventDefault();event.currentTarget.focus({preventScroll:true});event.currentTarget.setPointerCapture(event.pointerId);
    drag.current={pointerId:event.pointerId,target:event.currentTarget,startX:event.clientX,startWidth:element.current?.getBoundingClientRect().width??(layout.collapsed?SIDEBAR.collapsed:layout.width),initial:{...current.current},visible:layout.collapsed?SIDEBAR.collapsed:layout.width,collapsed:layout.collapsed,userSelect:document.body.style.userSelect,cursor:document.body.style.cursor};
    document.body.style.userSelect='none';document.body.style.cursor='ew-resize';setDragging(true);setSnapping(false);
  }
  function move(event:PointerEvent<HTMLDivElement>){
    const active=drag.current;if(!active||event.pointerId!==active.pointerId)return;
    const next=dragSidebarWidth(active.startWidth+event.clientX-active.startX,active.collapsed);
    if(next.collapsed!==active.collapsed)setLayout(previous=>({...previous,collapsed:next.collapsed}));
    active.visible=next.width;active.collapsed=next.collapsed;
    if(frame.current===null)frame.current=requestAnimationFrame(()=>{frame.current=null;const latest=drag.current;if(latest)paint(latest.visible,latest.collapsed?latest.initial.width:latest.visible);});
  }
  function expand(){if(drag.current)finish();commit({...current.current,collapsed:false},true);}
  function collapse(){if(drag.current)finish();commit({...current.current,collapsed:true},true);}
  function keyboard(event:KeyboardEvent<HTMLDivElement>){
    if(!['ArrowLeft','ArrowRight','Home','End','Enter',' '].includes(event.key))return;
    event.preventDefault();if(drag.current)return;
    const saved=current.current,step=event.shiftKey?SIDEBAR.step*2:SIDEBAR.step;
    if(event.key==='Enter'||event.key===' '){saved.collapsed?expand():collapse();return;}
    if(event.key==='Home'){commit({width:SIDEBAR.min,collapsed:false},saved.collapsed);return;}
    if(event.key==='End'){commit({width:SIDEBAR.max,collapsed:false},saved.collapsed);return;}
    if(saved.collapsed){if(event.key==='ArrowRight')expand();return;}
    const width=saved.width+(event.key==='ArrowLeft'?-step:step);
    if(width<SIDEBAR.min)collapse();else commit({width:clampSidebarWidth(width),collapsed:false});
  }
  // A threshold render must use the live width, not overwrite the next animation frame.
  const visible=drag.current?.visible??(layout.collapsed?SIDEBAR.collapsed:layout.width);
  const expanded=drag.current?(drag.current.collapsed?drag.current.initial.width:drag.current.visible):layout.width;
  return {element,open:!layout.collapsed,dragging,snapping,expand,collapse,
    style:{width:visible,'--sidebar-width':`${expanded}px`} as CSSProperties,
    handle:{role:'separator' as const,tabIndex:0,'aria-label':'Resize sidebar','aria-orientation':'vertical' as const,'aria-controls':'research-sidebar','aria-valuemin':SIDEBAR.collapsed,'aria-valuemax':SIDEBAR.max,'aria-valuenow':visible,'aria-valuetext':layout.collapsed?'Collapsed':`${Math.round(visible)} pixels`,'aria-describedby':'sidebar-resize-help',onPointerDown:start,onPointerMove:move,onPointerUp:(event:PointerEvent<HTMLDivElement>)=>{if(event.pointerId===drag.current?.pointerId)finish();},onPointerCancel:(event:PointerEvent<HTMLDivElement>)=>{if(event.pointerId===drag.current?.pointerId)finish(true);},onLostPointerCapture:()=>finish(),onKeyDown:keyboard}};
}
