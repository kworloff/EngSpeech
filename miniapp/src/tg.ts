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
