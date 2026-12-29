import { useState } from 'react'
import { useApp } from '../store'
export default function Welcome() {
  const { setUser } = useApp()
  const [name, setName] = useState('')
  const [ok, setOk] = useState(false)
  return <div className="welcome">
    <div><strong className="brand">Yantrajna<small>Proof of Work</small></strong>
      <h1>Your skills are more than a list. Make them verifiable.</h1>
      <p>Build an evidence-backed skill record from your resume, certificate and real GitHub work.</p>
      <details><summary>How verification works</summary><ol><li>Add a resume and a certificate (PDF).</li><li>Choose one GitHub repository.</li><li>Answer 10 targeted questions.</li><li>Get your Skill Passport, with its limits stated.</li></ol></details></div>
    <section className="card light"><h2>Get started</h2>
      <label>Your name<input value={name} onChange={e => setName(e.target.value)} /></label>
      <label className="check"><input type="checkbox" checked={ok} onChange={e => setOk(e.target.checked)} />I agree to have my resume, certificate and chosen repository analysed by AI.</label>
      <button className="btn" disabled={!ok || !name.trim()} onClick={() => setUser({ name: name.trim() })}>Continue</button>
      <p>Connect your GitHub repository in the next steps to verify your real work.</p></section></div>
}
