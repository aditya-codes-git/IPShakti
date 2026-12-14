import {build} from 'esbuild';
import {spawnSync} from 'node:child_process';
import {resolve} from 'node:path';
const output=resolve('node_modules/.cache/sidebar-resize-test.mjs');
await build({entryPoints:['tests/sidebar-resize.test.ts'],outfile:output,bundle:true,platform:'node',format:'esm',packages:'external'});
const result=spawnSync(process.execPath,['--test',output],{stdio:'inherit'});process.exitCode=result.status??1;
