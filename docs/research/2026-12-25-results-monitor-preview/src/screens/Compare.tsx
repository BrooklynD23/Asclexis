import { useState } from 'react';
import { Choice } from '../components/controls';
import { useStore } from '../store';

type View = 'p' | 'd';

/** Every claim here can be seen in the two pictures or was measured on the two pages. */
const SCREENS = [
  {
    id: 'results',
    name: 'Results',
    today: ['Every test sits in a list beside the chart. The new dial shows five, and the rest are one tap away.', 'The full "For informational purposes only" notice is always open.'],
    fresh: ['Says in words where the number stands, when it was tested and how it changed.', 'Each point on the chart carries its own number and date.', 'Uses the everyday name first, then the lab\'s name.'],
  },
  {
    id: 'overview',
    name: 'Overview',
    today: ['On a computer, three cards show everything without scrolling. The new page needs a scroll and leaves the right side empty.'],
    fresh: ['One clear thing to do first, with the one filled button.', 'Numbers line up in a column, so they are quicker to scan.', 'Says when a document is stuck.'],
  },
  {
    id: 'medications',
    name: 'Medications',
    today: ['Shows on the list itself which medicines have reminders on.'],
    fresh: ['Full names on a phone. Today three different medicines all read "Met...".', 'Medications has its own phone tab, so logging a dose takes one tap fewer.', 'Shows when the last dose was logged.'],
  },
  {
    id: 'review',
    name: 'Review values',
    today: ['On a computer, the document can sit beside the values. The new design opens it in a window.', 'Shows a reading confidence score on every value.'],
    fresh: ['Shows each value with its range and its three choices in one block.', '"Compare with report" is the main button, so checking comes before confirming.', 'Warns in words when a number was hard to read.'],
  },
  {
    id: 'ask',
    name: 'Ask',
    today: ['The question box stays at the bottom, where phone users expect it.', 'Shows which AI model is answering.'],
    fresh: ['Suggested questions show in full instead of running off the edge.', 'Says at the top that answers use the values you checked.'],
  },
  {
    id: 'timeline',
    name: 'Timeline',
    today: ['Icons and coloured labels tell event types apart at a glance. The new one uses words only.'],
    fresh: ['Filters take one tap instead of a drop-down list.', 'Dates read "Apr 10, 2026" instead of "2026-03-14".', 'Records with no date get their own section, with how to fix them.'],
  },
] as const;

const FACTS = [
  ['Size of your lab value on Results, phone', '13px', '34px', 'new'],
  ['Smallest text, phone', '11px', '13px', 'new'],
  ['Medicine names cut short, phone', '3 of 3', '0 of 3', 'new'],
  ['Chart points with their number showing', '0 of 4', '4 of 4', 'new'],
  ['Taps from Results to logging a dose, phone', '3', '2', 'new'],
  ['Taps from Results to Documents, phone', '1', '2', 'today'],
  ['Words on the first Results view, computer', '185', '246', 'today'],
  ['Page length of Results, phone', '1,939px', '2,027px', 'today'],
  ['Running on real records, with the full test suite', 'Yes', 'No, a drawing', 'today'],
] as const;

export function Compare() {
  const { theme, setTheme } = useStore();
  const [id, setId] = useState<string>('results');
  const [view, setView] = useState<View>('p');
  const screen = SCREENS.find((item) => item.id === id)!;
  const picture = (which: 'today' | 'new') => (
    <figure>
      <figcaption>{which === 'today' ? "Today's app" : 'New design'}</figcaption>
      <img
        key={`${which}${id}${view}${theme}`}
        src={`img/${which}-${id}-${view}-${theme}.webp`}
        width={view === 'p' ? 780 : 1600}
        height={view === 'p' ? 1688 : 1000}
        alt={`${screen.name} in ${which === 'today' ? "today's app" : 'the new design'}, ${view === 'p' ? 'phone' : 'computer'}, ${theme}`}
      />
    </figure>
  );
  return (
    <main className="compare">
      <div className="compare-body">
        <header>
          <h1>Today and the new design, side by side</h1>
          <p>
            Pictures of the real app and of this preview, at the same screen size. The sample records differ a little, so
            compare the layout, not the numbers.
          </p>
        </header>
        <div className="compare-controls">
          <Choice chips label="Screen" options={SCREENS.map((item) => [item.id, item.name] as const)} value={id as (typeof SCREENS)[number]['id']} onChange={setId} />
          <div className="actions">
            <Choice label="Device" options={[['p', 'Phone'], ['d', 'Computer']]} value={view} onChange={setView} />
            <Choice label="Version" options={[['dark', 'Dark'], ['light', 'Light']]} value={theme} onChange={setTheme} />
          </div>
        </div>
        <div className={view === 'p' ? 'pictures' : 'pictures is-wide'}>
          {picture('today')}
          {picture('new')}
        </div>
        <div className="verdicts">
          <section>
            <h2>Today does this better</h2>
            <ul className="bullets">
              {screen.today.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </section>
          <section>
            <h2>The new design does this better</h2>
            <ul className="bullets">
              {screen.fresh.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </section>
        </div>
        <section>
          <h2>Measured on both</h2>
          <p>Phone is 390 by 844. Computer is 1440 by 900. The better one is in bold.</p>
          <table>
            <thead>
              <tr>
                <th scope="col">What</th>
                <th scope="col">Today</th>
                <th scope="col">New</th>
              </tr>
            </thead>
            <tbody>
              {FACTS.map(([what, today, fresh, better]) => (
                <tr key={what}>
                  <th scope="row">{what}</th>
                  <td>{better === 'today' ? <strong>{today}</strong> : today}</td>
                  <td>{better === 'new' ? <strong>{fresh}</strong> : fresh}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <section className="stack">
          <h2>Where everything went, and why</h2>
          <ul className="bullets">
            <li>Used most days: Overview, Results, Medications, Documents, Ask. These lead the menu.</li>
            <li>Used around an import or a visit: Review values, Timeline, Follow-ups, Pinboards, Doctor summary. These sit below a line.</li>
            <li>Used rarely: Settings, About and Lock now are behind your profile. Hardware and model choices are under Advanced.</li>
            <li>Things you do to one result, such as explain it, see its page, correct it or pin it, sit on that result.</li>
          </ul>
        </section>
      </div>
    </main>
  );
}
