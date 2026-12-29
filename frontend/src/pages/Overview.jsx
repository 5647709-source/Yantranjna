import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card, Badge, useSteps } from '../ui'
export default function Overview() {
  const app = useApp(), steps = useSteps(app)
  const next = steps.find(s => !s[1])
  return <Page title="Build your proof of work" intro={`Hi ${app.user.name}. Your evidence is the foundation. Your skills are the outcome.`}>
    <Link className="btn" to={next ? next[2] : '/passport'}>{next ? 'Next: ' + next[0] : 'View Skill Passport'}</Link>
    <Card title="Verification journey"><ol className="journey">{steps.map(([label, done, to]) =>
      <li key={label} className={done ? 'done' : ''}><Link to={to}>{label}</Link><Badge s={done ? 'Completed' : 'Not started'} /></li>)}</ol></Card>
    <Card title="Skill snapshot">{app.record
      ? Object.entries(app.record.skill_scores).slice(0, 5).map(([k, v]) => <p className="row" key={k}>{k}<b>{v}/100</b></p>)
      : <p>No results yet. Scores appear after you submit the assessment.</p>}</Card>
  </Page>
}
