import { useState } from 'react';
import { BiomarkerTrendChart } from '../components/BiomarkerTrendChart';
import { Choice, NO_FILES } from '../components/controls';
import { ExplainPanel } from '../components/ExplainPanel';
import { Icon } from '../components/Icon';
import { MeasurementInspector } from '../components/MeasurementInspector';
import { Notice } from '../components/Notice';
import { RadialBiomarkerDial } from '../components/RadialBiomarkerDial';
import { ResultAbout, ResultAnswer } from '../components/ResultAnswer';
import { SearchBox } from '../components/SearchBox';
import { SummaryStrip } from '../components/SummaryStrip';
import { count, longDate, newestFirst } from '../lab';
import { useStore } from '../store';

export function Results() {
  const store = useStore();
  const { biomarkers, measurements, medications, favourites, selected, openId, scene, saves, stricter } = store;
  const { select, setOpenId, setSheet, setToast } = store;
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [revealId, setRevealId] = useState<string | null>(null);

  const biomarker = biomarkers.find((item) => item.id === selected)!;
  const onDial = favourites.flatMap((id) => biomarkers.filter((item) => item.id === id));
  const readings = measurements.filter((item) => item.biomarkerId === selected);
  const latest = [...readings].sort(newestFirst)[0];
  const dated = readings.filter((item) => item.date);
  const charted = stricter ? dated.filter((item) => item.checked) : dated;
  const leftOut = dated.length - charted.length;
  const undated = readings.length - dated.length;
  const medicines = medications.filter((item) => latest?.date && item.started <= latest.date).map((item) => item.name);
  const ready = scene !== 'loading' && scene !== 'error';
  const openFromChart = (id: string) => {
    setOpenId(id);
    setRevealId(id);
  };

  const notes = [
    leftOut > 0 && (
      <>
        {leftOut === 1 ? '1 unchecked value is' : `${leftOut} unchecked values are`} left out by stricter safety mode.{' '}
        <a href="#review">Check {leftOut === 1 ? 'it' : 'them'}</a>
      </>
    ),
    undated > 0 && `${count(undated, 'value has', 'values have')} no date, so the chart leaves ${undated === 1 ? 'it' : 'them'} out.`,
    biomarker.hiddenUnits && `${count(biomarker.hiddenUnits, 'value is', 'values are')} not drawn: the app does not know the unit.`,
    new Set(charted.map((item) => `${item.low}-${item.high}`)).size > 1 && 'Your reports print different ranges, so the shaded area changes.',
  ].filter(Boolean);

  const menu = (
    <details className="menu" onKeyDown={(event) => event.key === 'Escape' && event.currentTarget.removeAttribute('open')}>
      <summary aria-label="Chart options">
        <Icon name="more" />
      </summary>
      <div onClick={(event) => event.currentTarget.parentElement?.removeAttribute('open')}>
        {latest && (
          <button type="button" onClick={() => setSheet({ kind: 'pin', id: `${biomarker.name}, ${latest.value} ${latest.unit}, ${longDate(latest.date)}` })}>
            Add to a pinboard
          </button>
        )}
        <button type="button" onClick={() => setToast({ text: NO_FILES })}>
          Save chart as a picture (PNG)
        </button>
        <button type="button" onClick={() => setToast({ text: NO_FILES })}>
          Save chart for print (SVG)
        </button>
      </div>
    </details>
  );

  return (
    <>
      <header className="page-head results-head">
        <div>
          <h1>Results</h1>
          <p className="crumb">Lab tests / Results</p>
        </div>
        <SearchBox />
        <Choice label="Lighting" options={[['calm', 'Calm'], ['glow', 'Glow']]} value={store.light} onChange={store.setLight} />
      </header>

      <div className="workspace">
        <div className="primary">
          {scene === 'override' && (
            <p className="override" role="alert">
              <strong>Privacy protection override is on.</strong> This installation is set to send external AI requests with
              reduced or no redaction, so names, birth dates and record numbers may leave this device. Each such request is
              recorded in the audit log.
            </p>
          )}
          {scene === 'loading' && (
            <div className="hero-message" role="status">
              <h2>Loading your results</h2>
              <p>Reading them from this device.</p>
            </div>
          )}
          {scene === 'error' && (
            <div className="hero-message" role="alert">
              <h2>Your results could not be loaded</h2>
              <p>Nothing was changed. Your records are still on this device.</p>
              <button type="button" className="button is-primary" onClick={() => store.setScene('ready')}>
                Try again
              </button>
            </div>
          )}
          {ready && measurements.length === 0 && (
            <div className="hero-message">
              <h2>No results yet</h2>
              <p>Import a lab report and its values appear here, ready for you to check.</p>
              <a className="button is-primary" href="#documents">
                Go to Documents
              </a>
            </div>
          )}
          {ready && measurements.length > 0 && (
            <>
              <div className="hero">
                <RadialBiomarkerDial
                  biomarkers={onDial}
                  readings={readings}
                  selected={selected}
                  onSelect={select}
                  allCount={biomarkers.length}
                  onAll={() => setSheet({ kind: 'tests' })}
                />
                <ResultAnswer biomarker={biomarker} readings={readings} />
                {charted.length > 0 && (
                  <BiomarkerTrendChart
                    name={biomarker.name}
                    readings={charted}
                    notes={notes}
                    menu={menu}
                    activeId={hoverId ?? openId}
                    onHover={setHoverId}
                    onOpen={openFromChart}
                  />
                )}
                {charted.length === 0 && readings.length > 0 && (
                  <section className="trend">
                    <h2>{biomarker.name} over time</h2>
                    <p>
                      Stricter safety mode leaves out values you have not checked, and none of these are checked yet.{' '}
                      <a href="#review">Review values</a>
                    </p>
                  </section>
                )}
                <ResultAbout biomarker={biomarker} readings={readings} medicines={medicines} />
              </div>
              {latest && <ExplainPanel key={latest.id} biomarker={biomarker} reading={latest} />}
              <SummaryStrip biomarkers={onDial} measurements={measurements} selected={selected} onSelect={select} />
            </>
          )}
          <Notice />
        </div>

        <MeasurementInspector
          readings={ready ? readings : []}
          openId={openId}
          hoverId={hoverId}
          revealId={revealId}
          saves={saves}
          onOpen={(id) => {
            setRevealId(null);
            setOpenId(id);
          }}
          onHover={setHoverId}
          onCheck={(id, checked) => void store.check([id], checked)}
          onSource={(id) => setSheet({ kind: 'source', id })}
        />
      </div>
    </>
  );
}
