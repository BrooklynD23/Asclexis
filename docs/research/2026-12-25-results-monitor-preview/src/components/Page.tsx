import type { ReactNode } from 'react';
import { Notice } from './Notice';

/** Title row shared by the simple screens. */
export function Page({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <>
      <header className="page-head">
        <h1>{title}</h1>
        {action}
      </header>
      <div className="page">
        {children}
        <Notice />
      </div>
    </>
  );
}
