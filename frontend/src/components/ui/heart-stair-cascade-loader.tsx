"use client";
import { DotLoader, type DotLoaderProps } from './dot-loader';
export type { GradientConfig } from './dot-loader';
export interface HeartStairCascadeLoaderProps extends DotLoaderProps {}
const MATRIX = ['01010','11111','11111','01110','00100'] as const;
export function HeartStairCascadeLoader(props: HeartStairCascadeLoaderProps) { return <DotLoader {...props} matrix={MATRIX} motion="stair"/>; }
export default HeartStairCascadeLoader;
