import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Notification } from '../api/client'
import type { Session } from '../app-context'
import { useApp } from '../app-context'
import { messageOf } from '../format'
import { Icon } from './Icon'

export function NotificationsMenu({ session }: { session: Session }) {
  const { goTo, showError, setUnreadMessages } = useApp()
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const result = await api.notifications(session.token)
        if (active) {
          setNotifications(result.items)
          setUnreadCount(result.unread_count)
          setUnreadMessages(result.unread_messages)
        }
      } catch (error) {
        if (active) showError(messageOf(error, 'Unable to load notifications.'))
      }
    }
    void load()
    const intervalId = window.setInterval(() => void load(), 30_000)
    return () => {
      active = false
      window.clearInterval(intervalId)
    }
  }, [session.token, showError, setUnreadMessages])

  async function markRead(notification: Notification) {
    if (notification.is_read) return
    try {
      const updated = await api.markNotificationRead(session.token, notification.id)
      setNotifications((current) => current.map((item) => item.id === updated.id ? updated : item))
      setUnreadCount((count) => Math.max(0, count - 1))
    } catch (error) {
      showError(messageOf(error, 'Unable to update this notification.'))
    }
  }

  async function markAllRead() {
    if (unreadCount === 0) return
    try {
      await api.markAllNotificationsRead(session.token)
      const readAt = new Date().toISOString()
      setNotifications((current) => current.map((item) => (
        item.is_read ? item : { ...item, is_read: true, read_at: readAt }
      )))
      setUnreadCount(0)
    } catch (error) {
      showError(messageOf(error, 'Unable to update notifications.'))
    }
  }

  async function openNotification(notification: Notification) {
    await markRead(notification)
    setOpen(false)
    const role = session.user.role
    goTo(role === 'student' ? 'student' : role === 'owner' ? 'owner' : 'admin')
  }

  return (
    <div className="notification-menu">
      <button
        className="icon-button notification-toggle"
        aria-label={unreadCount > 0 ? `Notifications, ${unreadCount} unread` : 'Notifications'}
        aria-expanded={open}
        aria-controls="notification-panel"
        onClick={() => setOpen((isOpen) => !isOpen)}
      >
        {/* A new notification remounts the bell, which makes it wiggle. */}
        <span key={notifications[0]?.id} className={unreadCount > 0 ? 'bell wiggle' : 'bell'}><Icon name="bell" size={20} /></span>
        {unreadCount > 0 && <span className="notification-count" aria-hidden="true">{unreadCount > 99 ? '99+' : unreadCount}</span>}
      </button>
      {open && <section className="notification-panel" id="notification-panel" aria-label="Notifications">
        <div className="notification-panel-heading">
          <strong>Notifications</strong>
          {unreadCount > 0 && <button className="text-button" onClick={() => void markAllRead()}>Mark all read</button>}
        </div>
        {notifications.length === 0
          ? <p className="notification-empty">You’re all caught up.</p>
          : <div className="notification-list">{notifications.map((notification) => (
            <button
              type="button"
              key={notification.id}
              className={`notification-item${notification.is_read ? '' : ' notification-unread'}`}
              onClick={() => void openNotification(notification)}
            >
              <span className="notification-item-title">{notification.title}</span>
              <span>{notification.message}</span>
              <time dateTime={notification.created_at}>{new Date(notification.created_at).toLocaleString()}</time>
            </button>
          ))}</div>}
      </section>}
    </div>
  )
}
