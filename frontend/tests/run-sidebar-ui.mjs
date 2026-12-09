import { build } from 'esbuild';
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

const output=resolve('node_modules/.cache/ipshakti-sidebar-ui.mjs');
await build({entryPoints:['tests/sidebar-ui.test.tsx'],outfile:output,bundle:true,
  platform:'node',format:'esm',packages:'external',alias:{'@':resolve('src')},jsx:'automatic'});
const result=spawnSync(process.execPath,['--test',output],{stdio:'inherit'});
process.exitCode=result.status??1;
