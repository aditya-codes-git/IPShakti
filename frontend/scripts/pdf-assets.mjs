import { cp, mkdir } from 'node:fs/promises';

const vendor = new URL('../node_modules/pdfjs-dist/', import.meta.url);
const publicRoot = new URL('../public/pdfjs/', import.meta.url);
await mkdir(publicRoot, { recursive: true });
await Promise.all(['wasm', 'standard_fonts', 'cmaps', 'iccs'].map(directory =>
  cp(new URL(`${directory}/`, vendor), new URL(`${directory}/`, publicRoot), { recursive: true })));
