import { useState } from 'react'
import { api } from '../api/client'
import type { AdminReport, ReportedMessage } from '../api/client'
import { useApp } from '../app-context'
import { dateAndTime, messageOf, reportReasons } from '../format'
import { useSuspension } from '../suspension'

/** Reported conversations waiting for an admin. */
export function ReportsPanel({ token, reports, onChanged }: { token: string; reports: AdminReport[]; onChanged: () => void }) {
  return (
    <section className="panel admin-bookings-panel">
      <div className="panel-heading"><h2>Reported conversations <span className="count-badge">{reports.length}</span></h2></div>
      <p className="muted">You can read a conversation only while its report is open.</p>
      {reports.length === 0
        ? <p className="muted empty-inline">There are no reports to look at.</p>
        : <div className="manage-list">{reports.map((report) => <ReportCard key={report.id} token={token} report={report} onChanged={onChanged} />)}</div>}
    </section>
  )
}

function personText(person: AdminReport['reporter']) {
  return person ? <><strong>{person.name}</strong> ({person.role}) · <a href={`mailto:${person.email}`}>{person.email}</a>{person.is_suspended && ' · Suspended'}</> : 'A removed account'
}

function ReportCard({ token, report, onChanged }: { token: string; report: AdminReport; onChanged: () => void }) {
  const { showError, showNotice, clearError } = useApp()
  const [messages, setMessages] = useState<ReportedMessage[] | null>(null)
  const changeSuspension = useSuspension(token, onChanged)
  const { reported } = report

  async function toggleMessages() {
    if (messages) {
      setMessages(null)
      return
    }
    clearError()
    try {
      setMessages(await api.reportedMessages(token, report.id))
    } catch (error) {
      showError(messageOf(error, 'Unable to load this conversation.'))
    }
  }

  async function markHandled() {
    if (!window.confirm('Mark this report as handled? It leaves the list, and you can no longer read the conversation.')) return
    clearError()
    try {
      await api.handleReport(token, report.id)
      showNotice('Report marked as handled.')
      onChanged()
    } catch (error) {
      showError(messageOf(error, 'Unable to update this report.'))
    }
  }

  return (
    <article className="booking-item report-item">
      <div className="booking-item-header">
        <div><h3>{reportReasons[report.reason]}</h3><span className="booking-ref">{report.listing_title} · {dateAndTime(report.created_at)}</span></div>
      </div>
      <p>Reported: {personText(report.reported)}</p>
      <p>Reported by: {personText(report.reporter)}</p>
      {report.details && <p className="booking-message">“{report.details}”</p>}
      {messages && (messages.length === 0
        ? <p className="muted">There are no messages.</p>
        : <div className="message-list" role="log" aria-label="Reported conversation" tabIndex={0}>{messages.map((message) => (
          <div key={message.id} className="message">
            <strong>{(message.from_reported ? report.reported : report.reporter)?.name ?? 'Removed account'}</strong>
            <p>{message.text}</p>
            <time dateTime={message.created_at}>{dateAndTime(message.created_at)}</time>
          </div>
        ))}</div>)}
      <div className="booking-actions">
        <button className="button button-secondary button-small" aria-expanded={messages !== null} onClick={() => void toggleMessages()}>{messages ? 'Hide conversation' : 'Read conversation'}</button>
        <button className="button button-primary button-small" onClick={() => void markHandled()}>Mark as handled</button>
        {reported && reported.role !== 'admin' && !reported.is_suspended && <button className="text-button danger-text" onClick={() => void changeSuspension(reported)}>Suspend {reported.name}</button>}
      </div>
    </article>
  )
}
