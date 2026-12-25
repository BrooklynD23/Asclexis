// Builds the preview into out/. Needs `npm ci` in src/frontend first. Run: node build.mjs
import { copyFileSync, cpSync, existsSync, mkdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const here = (path) => fileURLToPath(new URL(path, import.meta.url));
const { build } = createRequire(here('../../../src/frontend/package.json'))('esbuild');

/** The page loads React from script tags, so imports of it point at those globals. */
const reactFromPage = {
  name: 'react-from-page',
  setup(b) {
    b.onResolve({ filter: /^react(-dom\/client)?$/ }, ({ path }) => ({ path, namespace: 'page' }));
    b.onLoad({ filter: /.*/, namespace: 'page' }, ({ path }) => ({
      contents: `module.exports = window.${path === 'react' ? 'React' : 'ReactDOM'};`,
    }));
  },
};

mkdirSync(here('out'), { recursive: true });
await build({
  entryPoints: [here('src/main.tsx')],
  outfile: here('out/app.js'),
  bundle: true,
  format: 'iife',
  jsxFactory: 'React.createElement',
  jsxFragment: 'React.Fragment',
  jsx: 'transform',
  target: 'es2020',
  charset: 'utf8',
  plugins: [reactFromPage],
});
for (const file of ['src/tokens.css', 'src/monitor.css', 'index.html']) copyFileSync(here(file), here(`out/${file.split('/').pop()}`));
if (existsSync(here('img'))) cpSync(here('img'), here('out/img'), { recursive: true });
