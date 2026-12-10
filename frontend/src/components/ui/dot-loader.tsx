"use client";

import { useMemo, type CSSProperties } from 'react';

export interface GradientConfig { from: string; via?: string; to: string; direction?: 'diagonal' | 'horizontal' | 'vertical' }
export interface DotLoaderProps {
  /** Size of each dot in pixels. Defaults to 5 */
  dotSize?: number;
  /** Gap between dots in pixels. Defaults to 4 */
  gap?: number;
  /** Duration of one full animation cycle in seconds. Defaults to 1.2 */
  speed?: number;
  /** Color of active dots. Defaults to currentColor. */
  color?: string;
  /** Multi-stop gradient color configuration */
  gradient?: GradientConfig;
  /** Enable bloom / glow effect. Defaults to false */
  bloom?: boolean;
  /** Inactive dot opacity (0 - 1). Defaults to 0.08 */
  opacity?: number;
  /** Optional custom class name */
  className?: string;
}
function rgb(color: string): number[] | null {
  if (/^#[\da-f]{3}$/i.test(color)) color = '#' + [...color.slice(1)].map(c => c + c).join('');
  if (/^#[\da-f]{6}$/i.test(color)) return [1,3,5].map(i => parseInt(color.slice(i,i+2),16));
  const match = color.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i);
  return match ? match.slice(1,4).map(Number) : null;
}
function gradientColor(gradient: GradientConfig | undefined, row: number, col: number) {
  if (!gradient) return undefined;
  const start = rgb(gradient.from), end = rgb(gradient.to), middle = gradient.via ? rgb(gradient.via) : null;
  if (!start || !end) return undefined;
  let progress = gradient.direction === 'horizontal' ? col/4 : gradient.direction === 'vertical' ? row/4 : (row+col)/8;
  const a = middle && progress >= .5 ? middle : start, b = middle && progress < .5 ? middle : end;
  if (middle) progress = progress < .5 ? progress*2 : (progress-.5)*2;
  return `rgb(${a.map((value,i) => Math.round(value+(b[i]-value)*progress)).join(',')})`;
}
export function DotLoader({ matrix, motion, dotSize=5, gap=4, speed=1.2, color='currentColor', gradient, bloom=false, opacity=.08, className='' }: DotLoaderProps & { matrix: readonly string[]; motion: 'burst' | 'stair' }) {
  const dots = useMemo(() => matrix.flatMap((line,row) => [...line].map((value,col) => ({ active:value==='1',row,col,color:gradientColor(gradient,row,col) }))), [matrix,gradient]);
  return <span className={`atom-loader dot-loader ${bloom ? 'has-bloom' : ''} ${className}`} data-motion={motion} style={{'--dot-size':`${Math.max(2,dotSize)}px`,'--gap':`${Math.max(0,gap)}px`,'--speed':`${Math.max(.4,speed)}s`,'--idle-opacity':Math.min(1,Math.max(0,opacity)),color} as CSSProperties} aria-hidden="true">{dots.map(dot => <span key={`${dot.row}-${dot.col}`} className={dot.active ? 'active' : ''} style={{'--delay':`${(dot.row*5+dot.col)*.04}s`,backgroundColor:dot.color ?? 'currentColor'} as CSSProperties}/>)}</span>;
}
