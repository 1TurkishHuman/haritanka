import type { CategoryKey, GameMode, MapLayer, RegionKey } from '../types';

export const CATEGORY_META: Record<
  CategoryKey,
  { label: string; short: string; icon: string; color: string; description: string }
> = {
  harita_kavramlari: {
    label: 'Harita Kavramları',
    short: 'Harita Okuma',
    icon: '🧭',
    color: '#4f7dd9',
    description: 'Ölçek, lejant, yükselti ve katmanları birlikte oku.',
  },
  yon_bolge_komsular: {
    label: 'Yön, Bölge ve Komşular',
    short: 'Yön & Komşuluk',
    icon: '🗺️',
    color: '#2a9d8f',
    description: 'Pusula yönleri, 7 bölge ve komşu il sınırları.',
  },
  turizm_ve_ekonomi: {
    label: 'Turizm ve Ekonomi',
    short: 'Kültür & Ekonomi',
    icon: '🏛️',
    color: '#e98a47',
    description: 'Doğal miras, tarihî yerler, tarım ve sanayi.',
  },
};

export const MODE_META: Record<
  GameMode,
  { label: string; short: string; icon: string; description: string }
> = {
  city_finder: {
    label: 'Tıkla ve Bul',
    short: 'Tıkla-Bul',
    icon: '📍',
    description: 'İpucunu oku, doğru ili haritada işaretle.',
  },
  drag_drop: {
    label: 'Sürükle ve Yerleştir',
    short: 'Sürükle-Bırak',
    icon: '🧩',
    description: 'İl kartlarını haritadaki doğru sınırlara taşı.',
  },
};

export const LAYER_META: Record<MapLayer, { label: string; description: string }> = {
  political: {
    label: 'Mülki',
    description: 'İl sınırlarını ve bölge renklerini birlikte gösterir.',
  },
  region: {
    label: 'Bölgeler',
    description: 'Yedi coğrafi bölgeyi güçlü renklerle ayırır.',
  },
  physical: {
    label: 'Fiziki',
    description: 'Yükselti basamaklarını renklerle gösterir.',
  },
  blank: {
    label: 'Dilsiz',
    description: 'Adları gizler; yalnızca sınırları bırakır.',
  },
};

export const REGION_TIPS: Record<RegionKey, string> = {
  marmara: 'İstanbul Boğazı, sanayi ve ulaşımın kalbi.',
  ege: 'Zeytin, üzüm, antik kentler ve kıyı ovaları.',
  akdeniz: 'Toroslar, turizm ve sıcak iklim kuşağı.',
  ic_anadolu: 'Geniş platolar, bozkır ve tahıl üretimi.',
  karadeniz: 'Yeşil dağlar, fındık, çay ve bol yağış.',
  dogu_anadolu: 'Yüksek platolar, volkanik dağlar ve sert kışlar.',
  guneydogu_anadolu: 'Sıcak iklim, bereketli ovalar ve köklü kültürler.',
};

const numberFormatter = new Intl.NumberFormat('tr-TR');

export function formatNumber(value: number): string {
  return numberFormatter.format(Math.max(0, Math.round(value)));
}

export function formatDistance(km: number | null): string {
  if (km === null) return '';
  if (km < 1) return '1 km’den yakın';
  return `${formatNumber(km)} km`;
}

/**
 * Sunucu tüm zaman damgalarını UTC olarak üretir. SQLite sürücüsü saat dilimi
 * ekini düşürebildiği için, eki olmayan ISO değerlerini UTC olarak yorumlarız;
 * aksi hâlde tarayıcı onları yerel saat sanıp "3 saat önce" gibi yanlış sonuç verir.
 */
export function parseApiDate(value: string): Date {
  const trimmed = value.trim();
  if (!trimmed) return new Date(Number.NaN);
  if (!trimmed.includes('T')) return new Date(`${trimmed}T00:00:00Z`);
  if (/(?:Z|[+-]\d{2}:?\d{2})$/i.test(trimmed)) return new Date(trimmed);
  return new Date(`${trimmed}Z`);
}

export function formatDate(value: string): string {
  if (!value) return '—';
  const date = parseApiDate(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date);
}

export function formatDateTime(value: string): string {
  if (!value) return '—';
  const date = parseApiDate(value);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('tr-TR', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

export function relativeTime(value: string): string {
  if (!value) return '—';
  const date = parseApiDate(value);
  if (Number.isNaN(date.getTime())) return '—';
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const formatter = new Intl.RelativeTimeFormat('tr-TR', { numeric: 'auto' });
  if (Math.abs(seconds) < 60) return formatter.format(seconds, 'second');
  const minutes = Math.round(seconds / 60);
  if (Math.abs(minutes) < 60) return formatter.format(minutes, 'minute');
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 24) return formatter.format(hours, 'hour');
  const days = Math.round(hours / 24);
  if (Math.abs(days) < 30) return formatter.format(days, 'day');
  return formatDate(value);
}

export function knowledgeLevelLabel(level: number): string {
  const labels: Record<number, string> = {
    1: 'Yeni Kaşif',
    2: 'Gezgin',
    3: 'Seyyah',
    4: 'Piri Reis',
  };

  return labels[level] ?? 'Bilinmiyor';
}

export function directionArrow(degrees: number | null): string {
  if (degrees === null) return '↑';
  return '↑';
}

export function directionRotation(degrees: number | null): number {
  return degrees ?? 0;
}

export function foldTurkish(value: string): string {
  return value
    .replace(/İ/g, 'i')
    .replace(/I/g, 'ı')
    .toLocaleLowerCase('tr-TR')
    .replace(/ı/g, 'i')
    .replace(/ş/g, 's')
    .replace(/ğ/g, 'g')
    .replace(/ü/g, 'u')
    .replace(/ö/g, 'o')
    .replace(/ç/g, 'c')
    .replace(/â/g, 'a')
    .replace(/î/g, 'i')
    .replace(/û/g, 'u')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

export function plural(count: number, singular: string, pluralForm: string): string {
  return `${formatNumber(count)} ${count === 1 ? singular : pluralForm}`;
}

export function accuracyTone(accuracy: number): 'good' | 'mid' | 'low' {
  if (accuracy >= 80) return 'good';
  if (accuracy >= 55) return 'mid';
  return 'low';
}
