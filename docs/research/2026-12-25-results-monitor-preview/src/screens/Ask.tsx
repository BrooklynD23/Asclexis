import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Field } from '../components/controls';
import { ESCALATE } from '../components/ExplainPanel';
import { Page } from '../components/Page';
import { longDate, newestFirst, rangeWords } from '../lab';
import { useNames, useStore } from '../store';
import type { Measurement } from '../types';

interface Turn {
  id: number;
  question: string;
  answer: string;
  source?: Measurement;
  rated?: 'up' | 'down';
  better?: string;
}

const SUGGESTED = ['What was my last blood sugar?', 'What does hemoglobin measure?', 'Which results are outside their range?', 'Should I change my medicine?'];

export function Ask() {
  const { measurements, biomarkers, documents, setSheet, stricter } = useStore();
  const names = useNames();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState('');
  const [waiting, setWaiting] = useState('');
  const [limit, setLimit] = useState({ from: '', to: '', test: '', document: '' });
  const end = useRef<HTMLDivElement>(null);
  const limited = Object.values(limit).filter(Boolean).length;
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest' });
  }, [turns, waiting]);

  const inLimit = measurements.filter(
    (item) =>
      item.checked &&
      (!limit.from || (item.date ?? '') >= limit.from) &&
      (!limit.to || (item.date ?? '9') <= limit.to) &&
      (!limit.test || item.biomarkerId === limit.test) &&
      (!limit.document || item.document === limit.document),
  );
  const reply = (question: string): Pick<Turn, 'answer' | 'source'> => {
    if (question === SUGGESTED[0]) {
      const source = inLimit.filter((item) => item.biomarkerId === 'glucose').sort(newestFirst)[0];
      return source
        ? { answer: `Your last checked blood sugar was ${source.value} ${source.unit}, on ${longDate(source.date)}. The range on that report is ${rangeWords(source)}.`, source }
        : { answer: 'There is no checked blood sugar result in what you asked me to look at.' };
    }
    if (question === SUGGESTED[1]) return { answer: biomarkers.find((item) => item.id === 'hemoglobin')?.about ?? '' };
    if (question === SUGGESTED[2]) {
      const newest = biomarkers.flatMap((marker) => inLimit.filter((item) => item.biomarkerId === marker.id).sort(newestFirst).slice(0, 1));
      const outside = newest.filter((item) => (item.high != null && item.value > item.high) || (item.low != null && item.value < item.low));
      return outside[0]
        ? { answer: `Of your latest checked results, outside the report's range: ${outside.map((item) => `${names(item.biomarkerId)}, ${item.value} ${item.unit}`).join('; ')}. Your healthcare provider can tell you what that means.`, source: outside[0] }
        : { answer: "None of the latest checked results I looked at is outside its report's range." };
    }
    if (question === SUGGESTED[3]) return { answer: ESCALATE };
    return { answer: 'This preview has no AI behind it, so it can only answer the suggested questions. The app answers from your own records.' };
  };
  const ask = (question: string) => {
    if (!question.trim() || waiting) return;
    setText('');
    setWaiting(question);
    setTimeout(() => {
      setTurns((old) => [...old, { id: Date.now(), question, ...reply(question) }]);
      setWaiting('');
    }, 600);
  };
  const change = (id: number, next: Partial<Turn>) => setTurns((old) => old.map((turn) => (turn.id === id ? { ...turn, ...next } : turn)));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(text);
  };

  return (
    <Page
      title="Ask"
      lead="Ask about your own records in your own words. Answers use the values you have checked, and show where they came from."
      action={
        turns.length > 0 && (
          <button type="button" className="button" onClick={() => setTurns([])}>
            New conversation
          </button>
        )
      }
    >
      <div className="chat" role="log" aria-label="Conversation">
        {turns.map((turn) => (
          <article key={turn.id}>
            <p className="question">{turn.question}</p>
            <p>{turn.answer}</p>
            <div className="actions">
              {turn.source && (
                <button type="button" className="button" onClick={() => setSheet({ kind: 'source', id: turn.source!.id })}>
                  {stricter ? `Source: ${turn.source.document}, page ${turn.source.page}` : 'See the source'}
                </button>
              )}
              {turn.rated ? (
                <span className="muted">Thanks. Your feedback stays on this device.</span>
              ) : (
                <>
                  <button type="button" className="button" onClick={() => change(turn.id, { rated: 'up' })}>
                    Helpful
                  </button>
                  <button type="button" className="button" onClick={() => change(turn.id, { rated: 'down', better: '' })}>
                    Not helpful
                  </button>
                </>
              )}
            </div>
            {turn.better != null && (
              <Field label="What would have been a better answer? You can leave this empty.">
                <textarea className="input" rows={2} value={turn.better} onChange={(event) => change(turn.id, { better: event.target.value })} />
              </Field>
            )}
          </article>
        ))}
        {waiting && (
          <article>
            <p className="question">{waiting}</p>
            <p className="muted">Reading your checked results</p>
          </article>
        )}
        <div ref={end} />
      </div>
      <form className="ask-form" onSubmit={submit}>
        <input className="input" aria-label="Your question" placeholder="Ask about your results" value={text} onChange={(event) => setText(event.target.value)} />
        <button className="button is-primary" aria-disabled={!text.trim() || undefined}>
          Ask
        </button>
      </form>
      <section aria-labelledby="try">
        <h2 id="try">Try one of these</h2>
        <div className="actions">
          {SUGGESTED.map((question) => (
            <button key={question} type="button" className="button" onClick={() => ask(question)}>
              {question}
            </button>
          ))}
        </div>
      </section>
      <details className="more-info">
        <summary>Choose which records it looks at{limited > 0 && ` (${limited} set)`}</summary>
        <div className="pair">
          <Field label="From">
            <input className="input" type="date" value={limit.from} onChange={(event) => setLimit({ ...limit, from: event.target.value })} />
          </Field>
          <Field label="To">
            <input className="input" type="date" value={limit.to} onChange={(event) => setLimit({ ...limit, to: event.target.value })} />
          </Field>
          <Field label="Test">
            <select className="input" value={limit.test} onChange={(event) => setLimit({ ...limit, test: event.target.value })}>
              <option value="">All tests</option>
              {biomarkers.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Document">
            <select className="input" value={limit.document} onChange={(event) => setLimit({ ...limit, document: event.target.value })}>
              <option value="">All documents</option>
              {documents.map((item) => (
                <option key={item.id}>{item.name}</option>
              ))}
            </select>
          </Field>
        </div>
        {limited > 0 && (
          <button type="button" className="button" onClick={() => setLimit({ from: '', to: '', test: '', document: '' })}>
            Look at everything again
          </button>
        )}
      </details>
    </Page>
  );
}
