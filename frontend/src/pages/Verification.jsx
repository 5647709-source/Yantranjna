import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card, Badge } from '../ui'
const agents = [
  ['Security Sentinel', 'File checks and prompt-injection screening'],
  ['Resume agent', 'Extracts claimed skills and projects'],
  ['Certificate agent', 'Checks signature, link and name match'],
  ['GitHub agent', 'Reads languages, commits and README'],
  ['Assessment agent', 'Writes 10 questions'],
]
export default function Verification() {
  const { input, result, busy, analyze } = useApp()
  const ready = input.resume && input.certificate && input.owner && input.repo
  const state = busy === 'analyze' ? 'Processing' : result?.status === 'CLEAN' ? 'Completed' : result ? 'Not available' : 'Not started'
  const f = result?.findings
  return <Page title="See what was checked" intro="Your claims are compared with the evidence in your chosen repository.">
    {!ready && <p className="notice">Add a resume, certificate and repository first. <Link to="/evidence">Add evidence</Link></p>}
    <button className="btn" disabled={!ready || !!busy} onClick={analyze}>{result ? 'Analyse again' : 'Start analysis'}</button>
    {result?.status === 'QUARANTINE' && <Card title="Submission needs review" light><Badge s="Needs review" />
      <ul>{result.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
      <p>Reference: #{result.quarantine_id}. Routed to <Link to="/reviews">Review Queue</Link>. This is not a finding of fraud.</p></Card>}
    <Card title="Pipeline"><ol className="journey">{agents.map(([n, d], i) =>
      <li key={n} className={state === 'Completed' ? 'done' : ''}><span><b>{n}</b><br />{d}</span><Badge s={result?.status === 'QUARANTINE' && i === 0 ? 'Needs review' : state} /></li>)}</ol>
      {state === 'Completed' && <Link className="btn" to="/assessment">Start assessment</Link>}</Card>
    {f && <div className="grid">
      <Card title="Resume findings" light>
        <p><b>Name:</b> {f.resume?.candidate_name || 'Unknown'}</p>
        <p><b>Claimed skills:</b> {(f.resume?.claimed_skills || []).join(', ') || 'None detected'}</p>
      </Card>
      <Card title="Certificate findings" light>
        <p><b>Status:</b> <Badge s={f.certificate?.status === 'VERIFIED' ? 'Completed' : 'Needs review'} /> ({f.certificate?.status})</p>
        <p><b>Signature:</b> {f.certificate?.sig_status || 'N/A'}</p>
        <p><b>Name match:</b> {f.certificate?.name_match ? 'Yes' : 'No'}</p>
        <p><b>Verification link live:</b> {f.certificate?.url_live ? 'Yes' : 'No'}</p>
      </Card>
      <Card title="GitHub findings" light>
        <p><b>Verified skills:</b> {(f.github?.verified_skills || []).join(', ') || 'None detected'}</p>
        <p>{f.github?.project_summary}</p>
        {!!f.github?.red_flags?.length && <><b>Red flags:</b><ul>{f.github.red_flags.map((rf, i) => <li key={i}>{rf}</li>)}</ul></>}
      </Card>
    </div>}
  </Page>
}
