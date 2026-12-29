import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card, Badge } from '../ui'
const agents = [['Security Sentinel', 'File checks and prompt-injection screening'], ['Resume agent', 'Extracts claimed skills and projects'],
  ['Certificate agent', 'Checks signature, link and name match'], ['GitHub agent', 'Reads languages, commits and README'], ['Assessment agent', 'Writes 10 questions']]
export default function Verification() {
  const { input, result, busy, analyze } = useApp()
  const ready = input.resume && input.certificate && input.owner && input.repo
  const state = busy === 'analyze' ? 'Processing' : result?.status === 'CLEAN' ? 'Completed' : result ? 'Not available' : 'Not started'
  return <Page title="See what was checked" intro="Your claims are compared with the evidence in your chosen repository.">
    {!ready && <p className="notice">Add a resume, certificate and repository first. <Link to="/evidence">Add evidence</Link></p>}
    <button className="btn" disabled={!ready || !!busy} onClick={analyze}>{result ? 'Analyse again' : 'Start analysis'}</button>
    {result?.status === 'QUARANTINE' && <Card title="Submission needs review" light><Badge s="Needs review" />
      <ul>{result.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul><p>Reference: {result.quarantine_id}. This is not a finding of fraud.</p></Card>}
    <Card title="Pipeline"><ol className="journey">{agents.map(([n, d], i) =>
      <li key={n} className={state === 'Completed' ? 'done' : ''}><span><b>{n}</b><br />{d}</span><Badge s={result?.status === 'QUARANTINE' && i === 0 ? 'Needs review' : state} /></li>)}</ol>
      {state === 'Completed' && <><p>Detailed findings for each check are not returned by the server yet.</p><Link className="btn" to="/assessment">Start assessment</Link></>}</Card>
  </Page>
}
