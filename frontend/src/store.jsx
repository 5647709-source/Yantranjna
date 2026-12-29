import { createContext, useContext, useState } from 'react'
import * as api from './api'
const Ctx = createContext()
export const useApp = () => useContext(Ctx)
const empty = { resume: null, certificate: null, owner: '', repo: '', token: '' }
export function Provider({ children }) {
  const [user, setUser] = useState(null)
  const [input, setInput] = useState(empty)
  const [result, setResult] = useState(null)
  const [answers, setAnswers] = useState({})
  const [record, setRecord] = useState(null)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const reset = () => { setResult(null); setAnswers({}); setRecord(null); setError('') }
  // Changing evidence starts a new verification session
  const update = patch => { setInput(i => ({ ...i, ...patch })); reset() }
  const run = async (label, fn) => {
    setBusy(label); setError('')
    try { await fn() } catch (e) { setError(e.message) } finally { setBusy('') }
  }
  const analyze = () => run('analyze', async () => { reset(); setResult(await api.analyze(input)) })
  const submit = () => run('submit', async () => setRecord(await api.submitAssessment(result.session_id, answers)))
  const clear = () => { setInput(empty); reset(); setUser(null) }
  return <Ctx.Provider value={{ user, setUser, input, update, result, answers, setAnswers, record, busy, error, analyze, submit, clear }}>{children}</Ctx.Provider>
}
