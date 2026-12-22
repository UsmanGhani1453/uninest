import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { AdminAccount } from '../api/client'
import { useApp } from '../app-context'
import { dateAndTime, messageOf } from '../format'
import { useSuspension } from '../suspension'

/** Find an account to suspend or restore. Without a search it lists the suspended ones. */
export function AccountsPanel({ token, reloadKey, onChanged }: { token: string; reloadKey: number; onChanged: () => void }) {
  const { showError } = useApp()
  const [query, setQuery] = useState('')
  const [accounts, setAccounts] = useState<AdminAccount[] | null>(null)
  const changeSuspension = useSuspension(token, onChanged)

  useEffect(() => {
    let active = true
    api.accounts(token, query)
      .then((result) => { if (active) setAccounts(result) })
      .catch((error) => { if (active) showError(messageOf(error, 'Unable to load accounts.')) })
    return () => {
      active = false
    }
  }, [token, query, reloadKey, showError])

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setQuery(String(new FormData(event.currentTarget).get('q')).trim())
  }

  return (
    <section className="panel admin-bookings-panel">
      <div className="panel-heading"><h2>Accounts</h2></div>
      <p className="muted">Suspending an account signs the person out and hides an owner’s listings. You can undo it.</p>
      <form className="account-search" role="search" onSubmit={search}>
        <input name="q" type="search" aria-label="Name or email" placeholder="Name or email" />
        <button className="button button-secondary">Find</button>
      </form>
      {accounts && <>
        <h3 className="account-list-title">{query ? `Accounts matching “${query}”` : 'Suspended accounts'}</h3>
        {accounts.length === 0
          ? <p className="muted">{query ? 'No account matches.' : 'No accounts are suspended.'}</p>
          : <div className="manage-list">{accounts.map((account) => (
            <article className="manage-item" key={account.id}>
              <div className="manage-item-main">
                <strong>{account.name}</strong>
                <span className="manage-item-meta account-email">{account.role} · {account.email}</span>
                {account.is_suspended && <span className="status-pill status-rejected">Suspended</span>}
                {account.is_suspended && account.suspended_at && <small className="review-note">{dateAndTime(account.suspended_at)}: {account.suspension_reason}</small>}
              </div>
              {account.role !== 'admin' && <div className="manage-actions">
                <button className={account.is_suspended ? 'text-button' : 'text-button danger-text'} onClick={() => void changeSuspension(account)}>{account.is_suspended ? 'Restore' : 'Suspend'}</button>
              </div>}
            </article>
          ))}</div>}
      </>}
    </section>
  )
}
