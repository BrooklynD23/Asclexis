import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

const WAIT_FOR_TIMEOUT_MESSAGE =
  'page.waitForTimeout in e2e code. Why banned: a fixed sleep is either too short (flaky) or too long (slow), and CI retries hide the flake. ' +
  'Fix: wait on the thing you need: await expect(locator).toBeVisible(), page.waitForResponse(url) or expect.poll(fn). ' +
  'Timing-gate settle windows belong in e2e/support/gates.ts. Do not add an eslint-disable or a suppression.';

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
      // Relax some rules for rapid development
      '@typescript-eslint/no-explicit-any': 'warn',
      '@typescript-eslint/no-empty-function': 'off',
    },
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
      ],
    },
  }
);
