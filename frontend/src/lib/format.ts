export function fmtCurrency(val: number | undefined | null, currency = 'USD'): string {
  const n = Number(val ?? 0);
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      maximumFractionDigits: n >= 1000 ? 0 : 2,
    }).format(n);
  } catch {
    return `$${n.toLocaleString('en-US', { maximumFractionDigits: 2 })}`;
  }
}

export function fmtCompact(val: number | undefined | null): string {
  const n = Number(val ?? 0);
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return n.toLocaleString('en-US');
}

export function fmtNumber(val: number | undefined | null): string {
  return Number(val ?? 0).toLocaleString('en-US');
}

export function fmtPct(val: number | undefined | null): string {
  return `${Number(val ?? 0).toFixed(2)}%`;
}

export function fmtDate(val: string | undefined | null): string {
  if (!val) return '—';
  try {
    const d = new Date(val);
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return val;
  }
}

export function fmtDateTime(val: string | undefined | null): string {
  if (!val) return '—';
  try {
    const d = new Date(val);
    return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  } catch {
    return val;
  }
}

export const PLATFORMS = ['Search Ads', 'Instagram', 'Facebook', 'YouTube', 'LinkedIn', 'TikTok', 'Email'];

export const PLATFORM_COLORS: Record<string, string> = {
  'Search Ads': '#14D9C5',
  Instagram: '#E1306C',
  Facebook: '#3B82F6',
  YouTube: '#EF4444',
  LinkedIn: '#0EA5E9',
  TikTok: '#A855F7',
  Email: '#10B981',
};
