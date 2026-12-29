import { useState } from 'react'
import { useApp } from '../store'
import { Page, Card } from '../ui'
export default function Settings() {
  const { user, input, update, clear, busy } = useApp()
  const [sure, setSure] = useState(false)
  return <Page title="Your evidence. Your control." intro="Manage selective disclosure from your Skill Passport before sharing with employers.">
    <Card title="Profile"><p>{user.name}</p></Card>
    <Card title="GitHub access"><p>{input.token ? 'A token is held in this tab.' : 'No token held.'}</p>
      <button className="btn" disabled={!input.token || !!busy} onClick={() => update({ token: '' })}>Remove token</button><p>Removing it starts a new session.</p></Card>
    <Card title="Sign out"><p>Clears this browser session. It does not delete data already sent to the server.</p>
      {sure ? <button className="btn" onClick={clear}>Confirm sign out</button> : <button className="btn" disabled={!!busy} onClick={() => setSure(true)}>Sign out</button>}</Card></Page>
}
