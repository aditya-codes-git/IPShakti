"use client";
import { DotLoader, type DotLoaderProps } from './dot-loader';
export type { GradientConfig } from './dot-loader';
export interface BurstSupernovaCoreLoaderProps extends DotLoaderProps {}
const MATRIX = ['11111','11111','11111','11111','11111'] as const;
export function BurstSupernovaCoreLoader(props: BurstSupernovaCoreLoaderProps) { return <DotLoader {...props} matrix={MATRIX} motion="burst"/>; }
export default BurstSupernovaCoreLoader;
