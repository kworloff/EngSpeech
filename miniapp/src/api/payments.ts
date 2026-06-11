import client from './client'

export interface Plan {
  key: string
  label: string
  emoji: string
  description: string
  days: number
  stars: number
  price_rub: number
  is_current: boolean
}

export interface PlansInfo {
  current_plan: string
  subscription_until: string | null
  plans: Plan[]
}

export interface Referral {
  link: string
  total: number
  active: number
  reward_days: number
}

export async function getPlans(): Promise<PlansInfo> {
  const { data } = await client.get('/payments/plans')
  return data
}

export async function createInvoice(plan_key: string): Promise<{ url: string }> {
  const { data } = await client.post('/payments/invoice', { plan_key })
  return data
}

export async function getReferral(): Promise<Referral> {
  const { data } = await client.get('/payments/referral')
  return data
}
