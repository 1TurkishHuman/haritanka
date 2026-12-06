import type { MapLayer } from '../types';

export interface MapConcept {
  id: string;
  title: string;
  icon: string;
  summary: string;
  detail: string;
  layer?: MapLayer;
}

export const MAP_CONCEPTS: MapConcept[] = [
  {
    id: 'olcek',
    title: 'Ölçek',
    icon: '📏',
    summary: 'Haritadaki uzunluğun gerçek dünyada ne kadar mesafeye karşılık geldiğini gösterir.',
    detail:
      'Bu haritanın altındaki ölçek çubuğu yaklaşık mesafeyi verir. Yakınlaştırdığında ayrıntı artar; ancak ölçek çubuğu da büyür. İki il arasındaki uzaklığı tahmin ederken önce ölçeği, sonra pusula yönünü kullan.',
  },
  {
    id: 'lejant',
    title: 'Lejant',
    icon: '🎨',
    summary: 'Renklerin ve işaretlerin ne anlama geldiğini açıklayan anahtardır.',
    detail:
      'Bölgeler katmanında renkler 7 coğrafi bölgeyi; fiziki katmanda ise yeşilden kahverengiye geçen tonlar yükseltiyi anlatır. Haritayı okumadan önce mutlaka lejanta bak.',
    layer: 'region',
  },
  {
    id: 'yukselti',
    title: 'Yükselti',
    icon: '⛰️',
    summary: 'Bir yerin deniz seviyesinden yüksekliğidir; iklimi ve ekonomiyi etkiler.',
    detail:
      'Fiziki katmanda koyu kahverengi alanlar yüksek dağları, açık yeşil alanlar alçak kıyıları gösterir. Doğu Anadolu’nun yüksek platoları ile Akdeniz kıyıları arasındaki renk farkını karşılaştır.',
    layer: 'physical',
  },
  {
    id: 'pusula',
    title: 'Pusula gülü',
    icon: '🧭',
    summary: 'Kuzey, güney, doğu ve batı yönlerini haritada sabitler.',
    detail:
      'Haritalarda kuzey genellikle yukarıdadır. “Kuzeydoğu” demek, hem kuzeye hem doğuya doğru ilerlemek demektir. Komşu il sorularında önce seçtiğin ilin hangi yönde kaldığını belirle.',
  },
  {
    id: 'katman',
    title: 'Katmanlar',
    icon: '🗂️',
    summary: 'Aynı haritanın farklı bilgileri öne çıkaran sürümleridir.',
    detail:
      'Mülki katman il sınırlarını, bölgeler katmanı 7 bölgeyi, fiziki katman yükseltiyi, dilsiz katman ise yalnızca sınırları gösterir. Aynı ili farklı katmanlarda incelemek konumu daha kalıcı öğretir.',
    layer: 'blank',
  },
];
