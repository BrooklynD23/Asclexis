import { useState } from 'react';
import { BiomarkerTrendChart } from '../components/BiomarkerTrendChart';
import { MeasurementInspector } from '../components/MeasurementInspector';
import { Notice } from '../components/Notice';
import { RadialBiomarkerDial } from '../components/RadialBiomarkerDial';
import { ResultAbout, ResultAnswer } from '../components/ResultAnswer';
import { SearchBox } from '../components/SearchBox';
import { SummaryStrip } from '../components/SummaryStrip';
import type { Biomarker, BiomarkerId, LightMode, LoadState, Measurement, SaveState } from '../types';

interface Props {
  biomarkers: Biomarker[];
  measurements: Measurement[];
  selected: BiomarkerId;
  openId: string | null;
  load: LoadState;
  saves: Record<string, SaveState>;
  light: LightMode;
  stricter: boolean;
  onSelect: (id: BiomarkerId) => void;
  onOpen: (id: string | null) => void;
  onCheck: (id: string, checked: boolean) => void;
  onLight: (light: LightMode) => void;
  onRetry: () => void;
}

function LightToggle({ light, onLight }: Pick<Props, 'light' | 'onLight'>) {
  return (
    <fieldset className="segmented">
      <legend className="sr-only">Lighting</legend>
      {(['calm', 'glow'] as const).map((mode) => (
        <label key={mode}>
          <input type="radio" name="light" checked={light === mode} onChange={() => onLight(mode)} />
          <span>{mode === 'calm' ? 'Calm' : 'Glow'}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function Results(props: Props) {
  const { biomarkers, measurements, selected, openId, load, saves, light, stricter, onSelect, onOpen, onCheck } = props;
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [revealId, setRevealId] = useState<string | null>(null);

  const biomarker = biomarkers.find((item) => item.id === selected)!;
  const readings = measurements.filter((item) => item.biomarkerId === selected);
  const charted = stricter ? readings.filter((item) => item.checked) : readings;
  const openFromChart = (id: string) => {
    onOpen(id);
    setRevealId(id);
  };

  return (
    <>
      <header className="page-head results-head">
        <div>
          <h1>Results</h1>
          <p className="crumb">Lab tests / Results</p>
        </div>
        <SearchBox
          biomarkers={biomarkers}
          measurements={measurements}
          onBiomarker={(item) => onSelect(item.id)}
          onMeasurement={(item) => {
            onSelect(item.biomarkerId);
            openFromChart(item.id);
          }}
        />
        <LightToggle light={light} onLight={props.onLight} />
      </header>

      <div className="workspace">
        <div className="primary">
          {load === 'loading' && (
            <div className="hero-message" role="status">
              <h2>Loading your results</h2>
              <p>Reading them from this device.</p>
            </div>
          )}
          {load === 'error' && (
            <div className="hero-message" role="alert">
              <h2>Your results could not be loaded</h2>
              <p>Nothing was changed. Your records are still on this device.</p>
              <button type="button" className="button is-primary" onClick={props.onRetry}>
                Try again
              </button>
            </div>
          )}
          {load === 'ready' && measurements.length === 0 && (
            <div className="hero-message">
              <h2>No results yet</h2>
              <p>Import a lab report and its values appear here, ready for you to check.</p>
              <a className="button is-primary" href="#documents">
                Go to Documents
              </a>
            </div>
          )}
          {load === 'ready' && measurements.length > 0 && (
            <>
              <div className="hero">
                <RadialBiomarkerDial biomarkers={biomarkers} readings={readings} selected={selected} onSelect={onSelect} />
                <ResultAnswer biomarker={biomarker} readings={readings} />
                {charted.length > 0 && (
                  <BiomarkerTrendChart
                    name={biomarker.name}
                    readings={charted}
                    leftOut={readings.length - charted.length}
                    activeId={hoverId ?? openId}
                    onHover={setHoverId}
                    onOpen={openFromChart}
                  />
                )}
                {charted.length === 0 && readings.length > 0 && (
                  <section className="trend">
                    <h2>{biomarker.name} over time</h2>
                    <p>Stricter safety mode leaves out values you have not checked, and none of these are checked yet.</p>
                  </section>
                )}
                <ResultAbout biomarker={biomarker} readings={readings} />
              </div>
              <SummaryStrip biomarkers={biomarkers} measurements={measurements} selected={selected} onSelect={onSelect} />
            </>
          )}
          <Notice />
        </div>

        <MeasurementInspector
          readings={load === 'ready' ? readings : []}
          openId={openId}
          hoverId={hoverId}
          revealId={revealId}
          saves={saves}
          onOpen={(id) => {
            setRevealId(null);
            onOpen(id);
          }}
          onHover={setHoverId}
          onCheck={onCheck}
        />
      </div>
    </>
  );
}
