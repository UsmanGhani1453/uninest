import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { ReportReason } from '../api/client'
import { messageOf, reportReasons } from '../format'

/** Asks what's wrong with a conversation. Shown while rendered; `onSend` should throw if the report can't be sent. */
export function ReportDialog({ name, canBlock, onSend, onClose }: {
  name: string
  canBlock: boolean
  onSend: (report: { reason: ReportReason; details: string }, block: boolean) => Promise<void>
  onClose: () => void
}) {
  const dialogRef = useRef<HTMLDialogElement>(null)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  useEffect(() => {
    const dialog = dialogRef.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setSending(true)
    setError('')
    try {
      await onSend({ reason: data.get('reason') as ReportReason, details: String(data.get('details')) }, data.has('block'))
      onClose()
    } catch (failure) {
      // Shown here, because the page's own messages are behind the dialog.
      setError(messageOf(failure, 'Unable to send your report.'))
      setSending(false)
    }
  }

  return (
    <dialog ref={dialogRef} className="report-dialog" aria-labelledby="report-title" onCancel={(event) => { event.preventDefault(); onClose() }}>
      <h2 id="report-title">Report {name}</h2>
      <p>UniNest’s admins will be able to read this conversation. {name} isn’t told about your report.</p>
      <form className="stacked-form" onSubmit={(event) => void submit(event)}>
        <label>What’s wrong?<select name="reason" required defaultValue="">
          <option value="" disabled>Choose a reason</option>
          {Object.entries(reportReasons).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Anything else we should know? (optional)<textarea name="details" rows={3} maxLength={1000} /></label>
        {canBlock && <div className="report-block"><input type="checkbox" id="report-block" name="block" /><label htmlFor="report-block">Also block {name}</label></div>}
        {error && <p className="report-error" role="alert">{error}</p>}
        <div className="report-actions">
          <button type="button" className="button button-secondary" onClick={onClose}>Cancel</button>
          <button className="button button-primary" disabled={sending}>{sending ? 'Sending…' : 'Send report'}</button>
        </div>
      </form>
    </dialog>
  )
}
