// servepath.mjs: map a request path onto a file inside a served folder, or nothing.
// The lexical check alone was not enough: "/..%2Fsibling/x" passed a prefix test, and a symlink inside the folder
// could point anywhere, so both the folder and the file are resolved to their real paths before comparing.
import fs from 'node:fs';
import path from 'node:path';

/** The real path of the file that `urlPath` names inside `root`, or null when it is outside, missing, a directory,
 *  or reached through a symlink that leaves the folder. */
export function resolveUnder(root, urlPath) {
  let p;
  try { p = path.join(root, decodeURIComponent(new URL(urlPath, 'http://x').pathname)); } catch { return null; }
  let realRoot, real;
  try { realRoot = fs.realpathSync(root); real = fs.realpathSync(p); } catch { return null; }
  const rel = path.relative(realRoot, real);
  if (rel === '' || rel.startsWith('..') || path.isAbsolute(rel)) return null;
  try { if (fs.statSync(real).isDirectory()) return null; } catch { return null; }
  return real;
}
