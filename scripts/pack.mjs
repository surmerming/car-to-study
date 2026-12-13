// 打包发布目录：index.html + race.html + assets/models + assets/audio（路径都是 JS 动态拼的，必须整包发布）
import { cp, mkdir, rm, readdir } from 'node:fs/promises';
import { join, resolve } from 'node:path';

const ROOT = resolve(import.meta.dirname, '..');
const DIST = join(ROOT, 'dist');

await rm(DIST, { recursive: true, force: true });
await mkdir(join(DIST, 'assets', 'audio'), { recursive: true });
await mkdir(join(DIST, 'assets', 'models'), { recursive: true });

await cp(join(ROOT, 'index.html'), join(DIST, 'index.html'));
await cp(join(ROOT, 'race.html'), join(DIST, 'race.html'));
await cp(join(ROOT, 'assets', 'audio'), join(DIST, 'assets', 'audio'), { recursive: true });
await cp(join(ROOT, 'assets', 'models'), join(DIST, 'assets', 'models'), { recursive: true });

const files = await readdir(join(DIST, 'assets', 'audio'));
console.log(`dist/ 已生成：index.html + race.html + ${files.length} 个音频 + models/`);
console.log('发布：lark-cli apps +deploy --dir ./dist --app-id app_17ku6fx97h1');