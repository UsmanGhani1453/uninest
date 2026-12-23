import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { Booking, Payment, PaymentKind, PaymentMethod } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { countedTotal, localDateString, longDate, messageOf, money, paymentMethods } from '../format'

/** What the student paid the owner directly. Owners record it, students can question it, admins only look. */
export function BookingPayments({ booking, session, onReload }: { booking: Booking; session: Session; onReload: () => void }) {
  const { showError, showNotice, clearError } = useApp()
  const [recording, setRecording] = useState(false)
  const [opening, setOpening] = useState(false)
  const { role } = session.user
  const paidOnline = booking.payments.some((payment) => payment.method === 'online')
  const canRecord = role === 'owner' && booking.status === 'approved'
  if (booking.payments.length === 0 && booking.status !== 'approved') return null

  async function run(action: () => Promise<void>, notice: string) {
    clearError()
    try {
      await action()
      showNotice(notice)
      onReload()
    } catch (error) {
      showError(messageOf(error, 'Unable to update this payment.'))
    }
  }

  async function payOnline() {
    clearError()
    setOpening(true)
    try {
      const { url } = await api.startOnlineDeposit(session.token, booking.id)
      window.location.assign(url)
    } catch (error) {
      setOpening(false)
      showError(messageOf(error, 'Unable to open the payment page.'))
      onReload()
    }
  }

  function remove(payment: Payment) {
    if (!window.confirm(`Remove this ${payment.kind} payment of ${money(payment.amount)}? It stays in the list, marked as removed, and the student is told.`)) return
    void run(() => api.removePayment(session.token, booking.id, payment.id), 'Payment marked as removed.')
  }

  function question(payment: Payment) {
    const reason = window.prompt(`What’s wrong with this ${payment.kind} payment of ${money(payment.amount)}? The owner and UniNest’s admins will see your answer.`)
    if (reason === null) return
    if (reason.trim().length < 5) {
      showError('Please explain in at least 5 characters.')
      return
    }
    void run(() => api.questionPayment(session.token, booking.id, payment.id, reason.trim()), 'Thank you. The owner and UniNest’s admins have been told.')
  }

  return (
    <section className="booking-payments" aria-label="Payments">
      <div className="booking-payments-heading">
        <h4>Payments</h4>
        {booking.payments.length > 0 && <span>Rent {money(countedTotal(booking, 'rent'))} · Deposit {money(countedTotal(booking, 'deposit'))}</span>}
      </div>
      {role === 'student' && booking.can_pay_online && (
        <div className="pay-online">
          <button className="button button-primary" disabled={opening} onClick={() => void payOnline()}>{opening ? 'Opening Safepay…' : `Pay deposit online · ${money(Math.round(booking.security_deposit_snapshot))}`}</button>
          <p className="muted"><strong>Test mode, no real money.</strong> Use only Safepay’s test cards, never your own.</p>
        </div>
      )}
      {role === 'student' && booking.status === 'approved' && <p className="muted">{booking.can_pay_online ? 'Or pay' : paidOnline ? 'You pay your rent to' : 'You pay'} the owner directly. See the room before you pay, and ask for a receipt.{booking.payments.length > 0 ? ' If a payment is missing here, message the owner.' : ' The owner records your payments here.'}</p>}
      {role !== 'student' && booking.payments.length === 0 && <p className="muted">No payments recorded yet.</p>}
      {booking.payments.length > 0 && <ul className="payment-list">{booking.payments.map((payment) => (
        <li key={payment.id} className={payment.is_removed ? 'payment-removed' : undefined}>
          <div>
            <strong>{payment.kind === 'rent' ? 'Rent' : 'Deposit'} · {money(payment.amount)}</strong>
            <span>{longDate(payment.paid_on)} · {payment.method === 'online' ? 'Paid online (test)' : paymentMethods[payment.method]}{payment.is_removed && ' · Removed by the owner'}</span>
            {payment.question && <p className="review-note">{role === 'student' ? 'You said this is wrong' : 'The student says this is wrong'}: {payment.question}</p>}
          </div>
          {!payment.is_removed && payment.method !== 'online' && role === 'owner' && <button className="text-button danger-text" onClick={() => remove(payment)}>Remove</button>}
          {!payment.is_removed && payment.method !== 'online' && role === 'student' && (payment.question
            ? <button className="text-button" onClick={() => void run(() => api.withdrawPaymentQuestion(session.token, booking.id, payment.id), 'Marked as correct.')}>It’s correct now</button>
            : <button className="text-button" onClick={() => question(payment)}>This is wrong</button>)}
        </li>
      ))}</ul>}
      {canRecord && (recording
        ? <PaymentForm booking={booking} token={session.token} onCancel={() => setRecording(false)} onDone={() => { setRecording(false); showNotice('Payment recorded. The student can see it.'); onReload() }} />
        : <button className="button button-secondary button-small" onClick={() => setRecording(true)}>Record a payment</button>)}
    </section>
  )
}

function PaymentForm({ booking, token, onCancel, onDone }: { booking: Booking; token: string; onCancel: () => void; onDone: () => void }) {
  const usual = { rent: booking.monthly_rent_snapshot, deposit: booking.security_deposit_snapshot }
  const needsDeposit = usual.deposit > 0 && !booking.payments.some((payment) => payment.kind === 'deposit' && !payment.is_removed)
  const [kind, setKind] = useState<PaymentKind>(needsDeposit ? 'deposit' : 'rent')
  const [amount, setAmount] = useState(String(Math.round(usual[kind]) || ''))
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  function changeKind(next: PaymentKind) {
    setKind(next)
    setAmount(String(Math.round(usual[next]) || ''))
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setSaving(true)
    setError('')
    try {
      await api.recordPayment(token, booking.id, {
        kind,
        amount: Number(amount),
        paid_on: String(data.get('paid_on')),
        method: data.get('method') as PaymentMethod,
      })
      onDone()
    } catch (failure) {
      setError(messageOf(failure, 'Unable to record this payment.'))
      setSaving(false)
    }
  }

  return (
    <form className="stacked-form payment-form" onSubmit={(event) => void submit(event)}>
      <label>For<select value={kind} onChange={(event) => changeKind(event.target.value as PaymentKind)}>
        <option value="deposit">Deposit</option>
        <option value="rent">Rent</option>
      </select></label>
      <label>Amount in rupees<input type="number" inputMode="numeric" min={1} max={10_000_000} step={1} required value={amount} onChange={(event) => setAmount(event.target.value)} /></label>
      <label>Date received<input type="date" name="paid_on" required max={localDateString()} defaultValue={localDateString()} /></label>
      <label>How it was paid<select name="method">
        {Object.entries(paymentMethods).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      {error && <p className="report-error" role="alert">{error}</p>}
      <div className="report-actions">
        <button type="button" className="button button-secondary button-small" onClick={onCancel}>Cancel</button>
        <button className="button button-primary button-small" disabled={saving}>{saving ? 'Saving…' : 'Save payment'}</button>
      </div>
    </form>
  )
}
