import { useCallback } from 'react'
import { api } from './api/client'
import type { AdminAccount } from './api/client'
import { useApp } from './app-context'
import { messageOf, plural } from './format'

/** Suspend an account, asking for a reason, or restore a suspended one; then call `onChanged`. */
export function useSuspension(token: string, onChanged: () => void) {
  const { showError, showNotice, clearError } = useApp()

  return useCallback(async (account: AdminAccount) => {
    clearError()
    try {
      if (account.is_suspended) {
        if (!window.confirm(`Restore ${account.name}’s account? They can sign in again${account.role === 'owner' ? ', and their listings show again' : ''}.`)) return
        await api.restoreAccount(token, account.id)
        showNotice(`${account.name}’s account is restored.`)
      } else {
        const reason = window.prompt(`Suspend ${account.name} (${account.email})? They’ll be signed out and can’t sign in${account.role === 'owner' ? ', and their listings will be hidden' : ''}. You can undo this.\n\nReason, for admins only:`)
        if (reason === null) return
        if (reason.trim().length < 5) {
          showError('Please enter a reason of at least 5 characters.')
          return
        }
        const { open_bookings: open } = await api.suspendAccount(token, account.id, reason.trim())
        showNotice(`${account.name}’s account is suspended.${open > 0 ? ` They still have ${plural(open, 'open booking')}, which you can cancel under All bookings.` : ''}`)
      }
      onChanged()
    } catch (error) {
      showError(messageOf(error, 'Unable to update this account.'))
    }
  }, [token, onChanged, showError, showNotice, clearError])
}
