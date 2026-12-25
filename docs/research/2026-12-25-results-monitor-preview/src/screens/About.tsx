import { Page } from '../components/Page';

export function About() {
  return (
    <Page title="About Asclexis" lead="A local-first companion that explains your own medical results, with sources. It helps you ask better questions.">
      <section className="stack">
        <h2>What it is</h2>
        <p>Education, not medical advice. It explains what your report says and where each value came from.</p>
        <h2>What it is not</h2>
        <p>Asclexis is not a medical device. It does not diagnose a condition, and it does not suggest doses or changes to treatment.</p>
        <h2>Where your records live</h2>
        <p>On this device, encrypted in a separate vault for each profile. There is no cloud copy.</p>
        <h2>Capstone project</h2>
        <p>Asclexis is a capstone project.</p>
      </section>
    </Page>
  );
}
