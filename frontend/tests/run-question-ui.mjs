import { build } from 'esbuild';
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

const output=resolve('node_modules/.cache/ipshakti-question-ui.mjs');
await build({entryPoints:['tests/clarification-ui.test.tsx'],outfile:output,bundle:true,
  platform:'node',format:'esm',packages:'external',alias:{'@':resolve('src')},jsx:'automatic'});
const result=spawnSync(process.execPath,['--test','tests/clarifications.test.mjs',output],{stdio:'inherit'});
process.exitCode=result.status??1;
