import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent, KeyboardEvent, ReactNode } from 'react'
import { api } from '../api/client'
import type { ChatMessage, Conversation, ReportReason } from '../api/client'
import type { MessageTarget, Session } from '../app-context'
import { useApp } from '../app-context'
import { Avatar } from '../components/Avatar'
import { Icon } from '../components/Icon'
import { ReportDialog } from '../components/ReportDialog'
import { dateAndTime, messageOf } from '../format'

const LIST_EVERY_MS = 30_000
const THREAD_EVERY_MS = 10_000

/** Runs `task` now and then regularly, but not while the tab is in the background. */
function useRegularly(task: () => Promise<void>, everyMs: number) {
  useEffect(() => {
    void task()
    const runIfVisible = () => { if (!document.hidden) void task() }
    const timer = window.setInterval(runIfVisible, everyMs)
    document.addEventListener('visibilitychange', runIfVisible)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', runIfVisible)
    }
  }, [task, everyMs])
}

/** `target` is who to write to when the page was opened from a listing or a booking. */
export function MessagesPage({ session, target }: { session: Session; target: MessageTarget | null }) {
  const { showError, goTo, setUnreadMessages } = useApp()
  const { token } = session
  const [conversations, setConversations] = useState<Conversation[] | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)
  // Whether the conversation the page was opened for is still the one to show.
  const [showTarget, setShowTarget] = useState(target !== null)

  const loadList = useCallback(async () => {
    try {
      setConversations(await api.conversations(token))
    } catch (error) {
      showError(messageOf(error, 'Unable to load your messages.'))
    }
  }, [token, showError])
  useRegularly(loadList, LIST_EVERY_MS)

  const targetConversation = target && conversations?.find((item) => item.listing_id === target.listingId && item.student_id === target.studentId)
  const current = showTarget ? targetConversation ?? null : conversations?.find((item) => item.id === openId) ?? null
  const isNew = showTarget && target !== null && conversations !== null && !targetConversation

  useEffect(() => {
    if (conversations) setUnreadMessages(conversations.filter((item) => item.unread_count > 0).length)
  }, [conversations, setUnreadMessages])

  const updateConversation = useCallback((updated: Conversation) => {
    setConversations((items) => items && items.map((item) => (item.id === updated.id ? updated : item)))
  }, [])

  async function startConversation(text: string) {
    if (!target) return
    const started = await api.startConversation(token, {
      text,
      ...(target.bookingId ? { booking_id: target.bookingId } : { listing_id: target.listingId }),
    })
    setConversations((items) => [started, ...(items ?? []).filter((item) => item.id !== started.id)])
    setOpenId(started.id)
    setShowTarget(false)
  }

  function open(id: string | null) {
    setShowTarget(false)
    setOpenId(id)
  }

  const threadOpen = current !== null || isNew
  return (
    <section className="content-section dashboard-section">
      <div className="dashboard-header">
        <div><h1>Messages</h1><p>{session.user.role === 'student' ? 'Ask owners about their places.' : 'Answer students who ask about your places.'}</p></div>
      </div>
      {conversations?.length === 0 && !isNew
        ? <div className="empty-state panel-empty">
          <div className="empty-icon"><Icon name="message" size={24} /></div><h3>No messages yet</h3>
          {session.user.role === 'student'
            ? <><p>Open a place and choose “Message the owner” to ask a question.</p><button className="button button-primary" onClick={() => goTo('browse')}>Find a place</button></>
            : <p>When a student asks about one of your places, you can answer here.</p>}
        </div>
        : <div className={`messages-layout${threadOpen ? ' thread-open' : ''}`}>
          <nav className="conversation-list" aria-label="Conversations">
            {conversations?.map((item) => (
              <button key={item.id} className="conversation-item" aria-current={item.id === current?.id} onClick={() => open(item.id)}>
                <Avatar name={item.other_name} url={item.other_avatar_url} size={40} />
                <span className="conversation-summary">
                  <strong>{item.other_name}</strong>
                  <span>{item.listing_title}</span>
                  <span>{item.last_message_mine && 'You: '}{item.last_message_text}</span>
                </span>
                {item.unread_count > 0 && <span className="message-count" aria-label={`${item.unread_count} unread`}>{item.unread_count}</span>}
              </button>
            ))}
          </nav>
          <div className="thread">
            {current
              ? <Thread key={current.id} token={token} conversation={current} onUpdate={updateConversation} onSent={loadList} onBack={() => open(null)} />
              : isNew
                ? <>
                  <ThreadHeading title={target.name} subtitle={target.listingTitle} onBack={() => open(null)} />
                  <p className="thread-empty">Write your first message. Your email and phone number aren’t shown.</p>
                  <MessageForm onSend={startConversation} />
                </>
                : <p className="thread-empty">{conversations ? 'Choose a conversation.' : 'Loading…'}</p>}
          </div>
        </div>}
    </section>
  )
}

function ThreadHeading({ title, subtitle, onBack, children }: { title: string; subtitle: string; onBack: () => void; children?: ReactNode }) {
  return (
    <div className="thread-heading">
      <button className="icon-button thread-back" aria-label="Back to all messages" onClick={onBack}><Icon name="arrowLeft" size={20} /></button>
      <div className="thread-title"><h2>{title}</h2><p>{subtitle}</p></div>
      {children}
    </div>
  )
}

function Thread({ token, conversation, onUpdate, onSent, onBack }: {
  token: string
  conversation: Conversation
  onUpdate: (conversation: Conversation) => void
  onSent: () => Promise<void>
  onBack: () => void
}) {
  const { showError, showNotice, clearError } = useApp()
  const { id, blocked } = conversation
  const name = conversation.other_name
  const [reporting, setReporting] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[] | null>(null)
  const end = useRef<HTMLDivElement>(null)
  // Only the latest request may fill the page, so a slow older answer can't hide a message just sent.
  const latestRequest = useRef(0)

  const load = useCallback(async () => {
    const request = ++latestRequest.current
    try {
      const result = await api.messages(token, id)
      if (request !== latestRequest.current) return
      setMessages(result.messages)
      onUpdate(result.conversation)
    } catch (error) {
      if (request === latestRequest.current) showError(messageOf(error, 'Unable to load this conversation.'))
    }
  }, [token, id, onUpdate, showError])
  useRegularly(load, THREAD_EVERY_MS)
  useEffect(() => () => { latestRequest.current += 1 }, [])

  const lastId = messages?.at(-1)?.id
  useEffect(() => {
    const list = end.current?.parentElement
    if (list) list.scrollTop = list.scrollHeight
  }, [lastId])

  async function send(text: string) {
    await api.sendMessage(token, id, text)
    await Promise.all([load(), onSent()])
  }

  async function toggleBlocked() {
    if (!blocked && !window.confirm(`Block ${name}? Neither of you will be able to message the other or make new booking requests with each other. Current bookings don’t change.`)) return
    clearError()
    try {
      await api.setBlocked(token, id, !blocked)
      showNotice(`${name} is ${blocked ? 'no longer' : 'now'} blocked.`)
      await Promise.all([load(), onSent()])
    } catch (error) {
      showError(messageOf(error, 'Unable to update this conversation.'))
    }
  }

  async function report(details: { reason: ReportReason; details: string }, block: boolean) {
    clearError()
    await api.reportConversation(token, id, details)
    try {
      if (block) await api.setBlocked(token, id, true)
      showNotice(`Thank you. An admin will look at this conversation.${block ? ` ${name} is now blocked.` : ''}`)
    } catch {
      // The report did arrive, so the dialog must not offer to send it again.
      showError(`Your report was sent, but ${name} couldn’t be blocked. Please choose Block.`)
    }
    await Promise.all([load(), onSent()])
  }

  return <>
    <ThreadHeading title={name} subtitle={conversation.listing_title} onBack={onBack}>
      <div className="thread-actions">
        <button className="text-button" onClick={() => setReporting(true)}>Report</button>
        <button className={blocked ? 'text-button' : 'text-button danger-text'} onClick={() => void toggleBlocked()}>{blocked ? 'Unblock' : 'Block'}</button>
      </div>
    </ThreadHeading>
    {reporting && <ReportDialog name={name} canBlock={!blocked} onSend={report} onClose={() => setReporting(false)} />}
    <div className="message-list" role="log" aria-label={`Messages with ${conversation.other_name}`} tabIndex={0}>
      {messages === null && <p className="thread-empty">Loading…</p>}
      {messages?.map((message) => (
        <div key={message.id} className={message.mine ? 'message message-mine' : 'message'}>
          <p><span className="visually-hidden">{message.mine ? 'You' : conversation.other_name}: </span>{message.text}</p>
          <time dateTime={message.created_at}>{dateAndTime(message.created_at)}</time>
        </div>
      ))}
      <div ref={end} />
    </div>
    {conversation.can_reply
      ? <MessageForm onSend={send} />
      : <p className="thread-closed">{blocked ? 'You blocked this person. Unblock them to send a message.' : 'You can’t reply to this conversation.'}</p>}
  </>
}

function MessageForm({ onSend }: { onSend: (text: string) => Promise<void> }) {
  const { showError, clearError } = useApp()
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)

  async function submit(event?: FormEvent) {
    event?.preventDefault()
    const message = text.trim()
    if (!message || sending) return
    setSending(true)
    clearError()
    try {
      await onSend(message)
      setText('')
    } catch (error) {
      showError(messageOf(error, 'Unable to send your message.'))
    } finally {
      setSending(false)
    }
  }

  function sendOnEnter(event: KeyboardEvent) {
    // Shift+Enter starts a new line; Enter while choosing a word on an Urdu or other keyboard doesn't send.
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
    event.preventDefault()
    void submit()
  }

  return (
    <form className="message-form" onSubmit={(event) => void submit(event)}>
      <textarea aria-label="Your message" placeholder="Write a message" rows={2} maxLength={2000} value={text} onChange={(event) => setText(event.target.value)} onKeyDown={sendOnEnter} />
      <button className="button button-primary" disabled={sending || !text.trim()}>{sending ? 'Sending…' : 'Send'}</button>
    </form>
  )
}
