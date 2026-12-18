// AGU-VERIFY-FLOW: entry point of the verify CLIs. `node scripts/verify/cli.mjs <command> [args]`.
// It only dispatches a command to its runner and exits with the runner's code. Later rows add their commands here.

import { runFlow } from './flow.mjs';
import { runUi } from './ui.mjs';

const USAGE = [
  'usage: node scripts/verify/cli.mjs flow --row <ID> [--out <dir> | --commit]   (npm run verify:flow -- ...)',
  '       node scripts/verify/cli.mjs ui --row <ID> [--out <dir> | --commit]   (npm run verify:ui -- ...)',
].join('\n');

const [command, ...rest] = process.argv.slice(2);
if (command === 'flow') {
  process.exit(await runFlow({ argv: rest }));
}
if (command === 'ui') {
  process.exit(await runUi({ argv: rest }));
}
process.stderr.write(`verify: ${command ? `unknown command '${command}'` : 'no command given'}\n${USAGE}\n`);
process.exit(2);
