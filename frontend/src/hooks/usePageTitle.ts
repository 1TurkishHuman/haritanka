import { useEffect } from 'react';

const BASE_TITLE = 'Harita Pusulası';

export function usePageTitle(title?: string) {
  useEffect(() => {
    document.title = title ? `${title} · ${BASE_TITLE}` : `${BASE_TITLE} · Türkiye'yi Keşfet`;
    return () => {
      document.title = `${BASE_TITLE} · Türkiye'yi Keşfet`;
    };
  }, [title]);
}
