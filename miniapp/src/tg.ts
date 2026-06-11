// Safe wrapper around window.Telegram.WebApp
const tg = (window as any).Telegram?.WebApp ?? null

export function tgReady() {
  try { tg?.ready() } catch {}
}

export function tgExpand() {
  try { tg?.expand() } catch {}
}

export function getInitData(): string {
  return tg?.initData ?? ''
}

export type HomeScreenStatus = 'unsupported' | 'unknown' | 'added' | 'missed'

export function checkHomeScreenStatus(cb: (status: HomeScreenStatus) => void) {
  try {
    if (typeof tg?.checkHomeScreenStatus === 'function') {
      tg.checkHomeScreenStatus(cb)
    } else {
      cb('unsupported')
    }
  } catch {
    cb('unsupported')
  }
}

export function addToHomeScreen() {
  try { tg?.addToHomeScreen() } catch {}
}

export function onTgEvent(event: string, handler: () => void) {
  try { tg?.onEvent(event, handler) } catch {}
  return () => { try { tg?.offEvent(event, handler) } catch {} }
}

export type InvoiceStatus = 'paid' | 'cancelled' | 'failed' | 'pending'

export function openInvoice(url: string, cb: (status: InvoiceStatus) => void) {
  try {
    if (typeof tg?.openInvoice === 'function') {
      tg.openInvoice(url, cb)
    } else {
      // Fallback: open in browser (dev environment)
      window.open(url, '_blank')
      cb('pending')
    }
  } catch {
    cb('failed')
  }
}

export function openTelegramLink(url: string) {
  try { tg?.openTelegramLink(url) } catch { window.open(url, '_blank') }
}

export function copyToClipboard(text: string): boolean {
  try {
    if (typeof tg?.HapticFeedback?.notificationOccurred === 'function') {
      tg.HapticFeedback.notificationOccurred('success')
    }
  } catch {}
  try {
    navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}
