import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApp } from '../store'
import { Page, Card, Empty } from '../ui'
export default function Assessment() {
  const { result, answers, setAnswers, submit, busy, record } = useApp()
  const [i, setI] = useState(0)
  const [confirm, setConfirm] = useState(false)
  if (record) return <Page title="Assessment submitted"><Empty text="Your answers have been scored." to="/passport" cta="View Skill Passport" /></Page>
  const qs = result?.public_questions
  if (!qs?.length) return <Page title="Show what you know"><Empty text="Your questions will appear after evidence analysis." to="/verification" cta="Go to verification" /></Page>
  const q = qs[i], left = qs.filter(x => !answers[x.id]).length
  return <Page title="Show what you know" intro="Answer independently. Leaving or refreshing the page loses this session.">
    <progress max={qs.length} value={qs.length - left} aria-label="Answered questions" />
    <div className="dots">{qs.map((x, n) => <button key={x.id} aria-current={n === i} className={answers[x.id] ? 'done' : ''} onClick={() => setI(n)}>{n + 1}</button>)}</div>
    <Card light><p>Question {i + 1} of {qs.length}, {q.skill}, {q.difficulty}</p>
      <fieldset disabled={!!busy}><legend>{q.question}</legend>{q.options.map((o, n) => { const v = 'ABCD'[n]; return <label className="check" key={v}>
        <input type="radio" name={'q' + q.id} checked={answers[q.id] === v} onChange={() => setAnswers(a => ({ ...a, [q.id]: v }))} />{o}</label> })}</fieldset>
      <p className="row"><button className="link" disabled={!i} onClick={() => setI(i - 1)}>Previous</button><button className="link" disabled={i === qs.length - 1} onClick={() => setI(i + 1)}>Next</button></p></Card>
    {confirm ? <p className="notice">{left} unanswered. Submit final answers? <button className="btn" disabled={!!busy} onClick={submit}>Yes, submit</button> <button className="link" onClick={() => setConfirm(false)}>Keep editing</button></p>
      : <button className="btn" onClick={() => setConfirm(true)}>Submit answers</button>}
  </Page>
}
