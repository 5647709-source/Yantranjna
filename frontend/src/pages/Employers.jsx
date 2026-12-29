import { useEffect, useState } from 'react'
import * as api from '../api'
import { Page, Card, Badge } from '../ui'

export default function Employers() {
  const [skill, setSkill] = useState('python')
  const [minScore, setMinScore] = useState(0)
  const [searchRes, setSearchRes] = useState(null)
  const [proofId, setProofId] = useState('')
  const [verifyRes, setVerifyRes] = useState(null)
  const [proofs, setProofs] = useState([])
  const [err, setErr] = useState('')

  const loadProofs = () => api.listProofs().then(setProofs).catch(e => setErr(e.message))
  useEffect(() => { loadProofs() }, [])

  const runSearch = async e => {
    e.preventDefault(); setErr('')
    try { setSearchRes(await api.searchEmployers(skill, minScore)) } catch (ex) { setErr(ex.message) }
  }

  const runVerify = async idToCheck => {
    const target = (idToCheck || proofId).trim()
    if (!target) return
    setProofId(target); setErr('')
    try { setVerifyRes(await api.verifyProofById(target)) } catch (ex) { setErr(ex.message); setVerifyRes(null) }
  }

  return <Page title="Employer Verification Portal" intro="Search consenting candidates by verified skill and independently verify signed Proof Cards.">
    {err && <p className="notice bad" role="alert">{err}</p>}
    <div className="grid">
      <Card title="Search by verified skill" light>
        <form onSubmit={runSearch}>
          <label>Skill<input value={skill} onChange={e => setSkill(e.target.value)} placeholder="e.g. python, aws, react" /></label>
          <label>Minimum score (0-100)<input type="number" min="0" max="100" value={minScore} onChange={e => setMinScore(Number(e.target.value) || 0)} /></label>
          <button className="btn" type="submit">Search talent</button>
        </form>
        {searchRes && <div style={{ marginTop: 14 }}>
          <p><b>{searchRes.count}</b> matching proof card(s) for <code>{searchRes.skill}</code>:</p>
          {searchRes.matches.map(m => <p className="row" key={m.proof_id + m.skill}>
            <span><b>{m.name}</b> — {m.skill} ({m.score}/100) <small>[{m.college}]</small></span>
            <button className="link" onClick={() => runVerify(m.proof_id)}>Verify card</button>
          </p>)}
        </div>}
      </Card>

      <Card title="Verify a Proof Card ID" light>
        <label>Proof Card UUID<input value={proofId} onChange={e => setProofId(e.target.value)} placeholder="Paste proof_id here" /></label>
        <button className="btn" onClick={() => runVerify()}>Verify signature</button>
        {verifyRes && <div style={{ marginTop: 14 }}>
          <p className="row"><b>Integrity check</b><Badge s={verifyRes.valid ? 'Completed' : 'Needs review'} /></p>
          <p className={verifyRes.valid ? 'notice' : 'notice bad'}>
            {verifyRes.valid ? 'VALID — Cryptographic signature and SHA-256 hash match.' : 'TAMPERED — Record does not match original signature!'}
          </p>
          <p><b>Name:</b> {verifyRes.payload?.name} | <b>College:</b> {verifyRes.payload?.college}</p>
          <p><b>Overall status:</b> {verifyRes.payload?.overall_status}</p>
          <ul>{(verifyRes.payload?.skills || []).map(s => <li key={s.skill}>{s.skill}: {s.score}/100 ({s.status})</li>)}</ul>
        </div>}
      </Card>
    </div>

    <Card title="Issued Proof Cards">
      {!proofs.length ? <p>No Proof Cards issued yet. Complete the verification flow and sign one from the Skill Passport page.</p> :
        <ol className="journey">{proofs.map(p => <li key={p.proof_id} className="done">
          <span><b>{p.name}</b> ({p.college}) — {p.skills_count} disclosed skill(s), status: {p.overall_status}<br /><code style={{ fontSize: 12 }}>{p.proof_id}</code></span>
          <button className="btn" onClick={() => runVerify(p.proof_id)}>Verify</button>
        </li>)}</ol>}
    </Card>
  </Page>
}
