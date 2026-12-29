import { useApp } from '../store'
import { Page, Card, Empty } from '../ui'
export default function Passport() {
  const { record: r } = useApp()
  if (!r) return <Page title="Skill Passport"><Empty text="Complete evidence analysis and the assessment first." to="/" cta="See your next step" /></Page>
  return <Page title="Skill Passport" intro="A clearer picture of what you can demonstrate.">
    <section className="card light passport"><h2>{r.candidate_name}</h2>
      <p>Record #{r.id}{r.created_at && `, issued ${new Date(r.created_at).toLocaleDateString()}`}</p><p>{r.one_line_description}</p>
      {Object.entries(r.skill_scores).map(([k, v]) => <div key={k}><p className="row"><b>{k}</b><span>{v}/100</span></p><progress max="100" value={v} aria-label={k} /></div>)}</section>
    <Card title="What this does not prove"><p>{r.limitations}</p></Card>
    <Card title="How scores work"><p>Assessment up to 50, GitHub evidence up to 35 (10 less if red flags are found), verified matching certificate up to 15. Scores are indicators, not a guarantee of competence.</p></Card></Page>
}
