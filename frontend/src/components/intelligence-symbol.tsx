import { useId } from 'react';
import { motion, useReducedMotion } from 'framer-motion';

export type IntelligenceState = 'idle' | 'focused' | 'researching' | 'complete';
export function IntelligenceSymbol({ state='idle', small=false }: {state?:IntelligenceState;small?:boolean}) {
  const id=useId().replaceAll(':',''), reduced=useReducedMotion();
  return <motion.span className={`intelligence-symbol ${small?'intelligence-small':''}`} data-state={state} aria-hidden="true" animate={{scale:state==='focused'?1.06:1,rotate:state==='complete'?12:0}} transition={reduced?{duration:0}:{type:'spring',stiffness:180,damping:22}} >
    <svg viewBox="0 0 100 100" focusable="false"><defs><radialGradient id={id+'-orb'} cx="28%" cy="20%" r="90%"><stop stopColor="#b7d6ff"/><stop offset=".52" stopColor="#7d9af0"/><stop offset="1" stopColor="#b098e9"/></radialGradient><linearGradient id={id+'-core'} x2="0" y2="1"><stop stopColor="#fff"/><stop offset="1" stopColor="#e5ecff"/></linearGradient></defs><circle cx="50" cy="50" r="47" fill={`url(#${id}-orb)`}/><motion.g animate={!reduced&&state==='researching'?{rotate:360}:!reduced&&state==='idle'?{rotate:[-5,5,-5]}:{rotate:0}} transition={state==='researching'?{duration:8,repeat:Infinity,ease:'linear'}:{duration:9,repeat:Infinity,ease:'easeInOut'}} style={{transformOrigin:'50px 50px'}}>
      <path d="M50 19C55 35 62 38 80 42C65 46 60 53 58 69C50 57 43 55 26 59C37 47 39 39 35 24C42 29 46 28 50 19Z" fill={`url(#${id}-core)`}/><path d="M66 29C63 39 65 45 74 51C64 51 59 56 55 66C54 55 49 50 39 47C50 44 55 39 56 28Z" fill="#fff" opacity=".65"/>
    </motion.g></svg>
  </motion.span>;
}
