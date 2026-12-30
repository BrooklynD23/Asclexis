import { useState } from 'react';
import { Dialog } from './Dialog';

/** One quiet line on every screen. The app's full wording stays one tap away. */
export function Notice() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className="notice">
        For informational purposes only. Consult healthcare provider.{' '}
        <button type="button" className="link" onClick={() => setOpen(true)}>
          Full notice
        </button>
      </p>
      {open && (
        <Dialog title="For informational purposes only" onClose={() => setOpen(false)}>
          <p>
            AI-generated interpretations are not medical advice. Always consult your healthcare provider before making
            decisions based on lab results. Critical or unexpected values should be reviewed by a physician.
          </p>
          <form method="dialog">
            <button className="button is-primary">Close</button>
          </form>
        </Dialog>
      )}
    </>
  );
}
