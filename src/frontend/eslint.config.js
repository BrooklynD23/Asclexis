import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

const WAIT_FOR_TIMEOUT_MESSAGE =
  'page.waitForTimeout in e2e code. Why banned: a fixed sleep is either too short (flaky) or too long (slow), and CI retries hide the flake. ' +
  'Fix: wait on the thing you need: await expect(locator).toBeVisible(), page.waitForResponse(url) or expect.poll(fn). ' +
  'Timing-gate settle windows belong in e2e/support/gates.ts. Do not add an eslint-disable or a suppression.';

// GATEWINDOW-GUARD: gateWindow takes only a literal window name and is only called directly; both selectors share this message.
const GATE_WINDOW_MESSAGE =
  'gateWindow with something other than a window name written as a string literal, or gateWindow used other than by a direct call. ' +
  "Why banned: a gate window's length must come from GATE_WINDOWS_MS in e2e/support/gates.ts; a cast (as never, <never>, as unknown as), a variable, an alias or a cast of gateWindow itself hands it a value the type check would refuse. " +
  "Fix: call gateWindow(page, '<name>') with a key of GATE_WINDOWS_MS (a new window is a new line in that table, in a reviewed diff of gates.ts); to wait for the page, wait on the thing itself (a locator, a response, expect.poll). " +
  'Do not add an eslint-disable or a suppression.';

// UI-MICRO: named transition properties and the 12 px type floor; raw <button className> belongs to components/ui/ only.
const BANNED_CLASS_REGEX = '/transition-all|text-\\[(9|10)px\\]/';
const BANNED_CLASS_MESSAGE =
  'transition-all, text-[9px] or text-[10px] in app source. Why banned: transition-all animates every property (layout included) and the two arbitrary sizes sit below the 12 px type floor. ' +
  'Fix: name the properties that animate (transition-colors, transition-[border-color,box-shadow]) and use text-xs. Do not add an eslint-disable.';
const BANNED_CLASS_SELECTORS = [
  { selector: `Literal[value=${BANNED_CLASS_REGEX}]`, message: BANNED_CLASS_MESSAGE },
  { selector: `TemplateElement[value.raw=${BANNED_CLASS_REGEX}]`, message: BANNED_CLASS_MESSAGE },
];
const RAW_BUTTON_SELECTOR = {
  selector: "JSXOpeningElement[name.name='button']:has(> JSXAttribute[name.name='className'])",
  message:
    '<button className=...> outside src/components/ui/. Why banned: a raw button skips the press feedback, 44 px target and focus ring of the primitive. ' +
    'Fix: use Button or IconButton from components/ui and pass className as an override.',
};

// AGU-FE-TIMER-BAN (owner AGENTIC-UP-Q4): raw timers live in src/hooks only. Bare calls and member calls (window.,
// globalThis., computed) are both caught.
const RAW_TIMER_SELECTOR = {
  selector:
    "CallExpression[callee.type='Identifier'][callee.name=/^set(Timeout|Interval)$/], " +
    "CallExpression[callee.type='MemberExpression'][callee.property.name=/^set(Timeout|Interval)$/], " +
    "CallExpression[callee.type='MemberExpression'][callee.property.value=/^set(Timeout|Interval)$/]",
  message:
    'Raw setTimeout/setInterval in a component. Why banned: unmanaged timers leak after unmount, race React state and make tests wall-clock dependent. ' +
    "Fix: use useTimeout, useIdlePrewarm or useFlag from src/hooks (import from '@/hooks/useTimeout' and so on). " +
    "Moving focus after a dialog closes? Use the dialog's onCloseAutoFocus. Do not add an eslint-disable or a suppression.",
};

export default tseslint.config(
  { ignores: ['dist', 'node_modules', 'coverage'] },
  {
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    files: ['**/*.{ts,tsx}'],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
    },
    plugins: {
      'react-hooks': reactHooks,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // Allow unused vars with underscore prefix
      '@typescript-eslint/no-unused-vars': [
        'error',
        { argsIgnorePattern: '^_', varsIgnorePattern: '^_' },
      ],
      // AGU-FE-ANY-DEPS (owner AGENTIC-UP-Q4): both are errors. react-hooks' recommended set has exhaustive-deps at
      // warn, so the override sits after the spread. useEffect is not banned.
      '@typescript-eslint/no-explicit-any': 'error',
      'react-hooks/exhaustive-deps': 'error',
      // Relax some rules for rapid development
      '@typescript-eslint/no-empty-function': 'off',
    },
  },
  // UI-MICRO. Flat config: a later block's no-restricted-syntax replaces an earlier one for the same files, so the
  // second block repeats the class selectors and adds the button selector. e2e/** is not under src/, so its own
  // waitForTimeout ban below is untouched. Tests may name the banned classes in assertions.
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/__tests__/**', 'src/**/*.test.{ts,tsx}'],
    rules: { 'no-restricted-syntax': ['error', ...BANNED_CLASS_SELECTORS, RAW_TIMER_SELECTOR] },
  },
  {
    files: ['src/**/*.{ts,tsx}'],
    ignores: ['src/components/ui/**', 'src/__tests__/**', 'src/**/*.test.{ts,tsx}'],
    rules: { 'no-restricted-syntax': ['error', ...BANNED_CLASS_SELECTORS, RAW_BUTTON_SELECTOR, RAW_TIMER_SELECTOR] },
  },
  // AGU-FE-TIMER-BAN: src/hooks owns the raw timers, so it gets the block above without the timer selector.
  {
    files: ['src/hooks/**/*.{ts,tsx}'],
    ignores: ['src/**/*.test.{ts,tsx}'],
    rules: { 'no-restricted-syntax': ['error', ...BANNED_CLASS_SELECTORS, RAW_BUTTON_SELECTOR] },
  },
  // AGU-E2E-WAIT-BAN: no fixed sleeps in e2e code. Timing-gate settle windows live in e2e/support/gates.ts, the only exemption.
  {
    files: ['e2e/**/*.{ts,mjs}'],
    ignores: ['e2e/support/gates.ts'],
    linterOptions: { noInlineConfig: true },
    rules: {
      'no-restricted-syntax': [
        'error',
        {
          selector:
            "CallExpression[callee.type='MemberExpression'][callee.property.name='waitForTimeout'], CallExpression[callee.type='MemberExpression'][callee.property.value='waitForTimeout']",
          message: WAIT_FOR_TIMEOUT_MESSAGE,
        },
        {
          selector:
            "CallExpression[callee.type='Identifier'][callee.name='gateWindow']:not([arguments.length=2][arguments.1.type='Literal'][arguments.1.value=/^[A-Za-z][A-Za-z0-9]*$/])",
          message: GATE_WINDOW_MESSAGE,
        },
        {
          selector: "Identifier[name='gateWindow']:not(CallExpression > Identifier.callee, ImportSpecifier[local.name='gateWindow'] > Identifier)",
          message: GATE_WINDOW_MESSAGE,
        },
      ],
    },
  }
);
