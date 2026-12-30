import type { ReactNode } from 'react';
import { Notice } from './Notice';
import { SearchBox } from './SearchBox';

interface Props {
  title: string;
  /** One sentence on what the page is for. */
  lead?: string;
  action?: ReactNode;
  children: ReactNode;
}

export function Page({ title, lead, action, children }: Props) {
  return (
    <>
      <header className="page-head">
        <h1>{title}</h1>
        <SearchBox />
        {action}
      </header>
      <div className="page">
        {lead && <p className="page-lead">{lead}</p>}
        {children}
        <Notice />
      </div>
    </>
  );
}
