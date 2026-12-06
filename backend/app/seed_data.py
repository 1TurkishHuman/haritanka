from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from .config import settings
from .constants import (
    CATEGORY_LABELS,
    REGION_LABELS,
)
from .models import (
    Badge,
    GeographyKnowledge,
    Province,
    province_neighbours,
)
from .services.embeddings import embed_text, extract_keywords, normalize_text


@dataclass(frozen=True)
class ProvinceSeed:
    plate_code: int
    name: str
    region: str
    elevation_m: int
    sea: str | None
    landforms: str
    economy: str
    tourism: str
    culture: str
    clue_economy: str
    clue_tourism: str


# Komşuluk grafiği, il sınırlarının ortak sınır çizgilerinden üretilmiştir.
NEIGHBOURS: dict[str, list[str]] = {
    "Adana": ["Kahramanmaraş", "Kayseri", "Mersin", "Niğde", "Osmaniye"],
    "Adıyaman": ["Diyarbakır", "Gaziantep", "Kahramanmaraş", "Malatya", "Şanlıurfa"],
    "Afyonkarahisar": ["Denizli", "Eskişehir", "Isparta", "Konya", "Kütahya", "Uşak"],
    "Ağrı": ["Bitlis", "Erzurum", "Iğdır", "Kars", "Muş", "Van"],
    "Aksaray": ["Ankara", "Kırşehir", "Konya", "Nevşehir", "Niğde"],
    "Amasya": ["Çorum", "Samsun", "Tokat", "Yozgat"],
    "Ankara": ["Aksaray", "Bolu", "Çankırı", "Eskişehir", "Kırıkkale", "Kırşehir", "Konya"],
    "Antalya": ["Burdur", "Isparta", "Karaman", "Konya", "Mersin", "Muğla"],
    "Ardahan": ["Artvin", "Erzurum", "Kars"],
    "Artvin": ["Ardahan", "Erzurum", "Rize"],
    "Aydın": ["Denizli", "İzmir", "Muğla"],
    "Balıkesir": ["Bursa", "Çanakkale", "İzmir", "Kütahya", "Manisa"],
    "Bartın": ["Karabük", "Kastamonu", "Zonguldak"],
    "Batman": ["Diyarbakır", "Mardin", "Siirt"],
    "Bayburt": ["Erzurum", "Gümüşhane", "Trabzon"],
    "Bilecik": ["Bolu", "Bursa", "Eskişehir", "Kütahya"],
    "Bingöl": ["Diyarbakır", "Elazığ", "Erzurum", "Muş", "Tunceli"],
    "Bitlis": ["Ağrı", "Muş", "Siirt", "Van"],
    "Bolu": ["Ankara", "Bilecik", "Düzce", "Karabük", "Sakarya"],
    "Burdur": ["Antalya", "Denizli", "Isparta", "Muğla"],
    "Bursa": ["Balıkesir", "Bilecik", "Kütahya", "Sakarya", "Yalova"],
    "Çanakkale": ["Balıkesir", "Edirne", "Tekirdağ"],
    "Çankırı": ["Ankara", "Çorum", "Karabük", "Kastamonu"],
    "Çorum": ["Amasya", "Çankırı", "Kastamonu", "Samsun", "Yozgat"],
    "Denizli": ["Afyonkarahisar", "Aydın", "Burdur", "Manisa", "Muğla", "Uşak"],
    "Diyarbakır": ["Adıyaman", "Batman", "Bingöl", "Elazığ", "Mardin", "Şanlıurfa"],
    "Düzce": ["Bolu", "Sakarya"],
    "Edirne": ["Çanakkale", "Kırklareli", "Tekirdağ"],
    "Elazığ": ["Bingöl", "Diyarbakır", "Erzincan", "Malatya", "Tunceli"],
    "Erzincan": ["Elazığ", "Erzurum", "Gümüşhane", "Malatya", "Sivas", "Tunceli"],
    "Erzurum": ["Ağrı", "Ardahan", "Artvin", "Bayburt", "Bingöl", "Erzincan", "Kars", "Muş", "Rize"],
    "Eskişehir": ["Afyonkarahisar", "Ankara", "Bilecik", "Kütahya"],
    "Gaziantep": ["Adıyaman", "Hatay", "Kahramanmaraş", "Kilis", "Osmaniye", "Şanlıurfa"],
    "Giresun": ["Gümüşhane", "Ordu", "Sivas"],
    "Gümüşhane": ["Bayburt", "Erzincan", "Giresun", "Trabzon"],
    "Hakkâri": ["Şırnak", "Van"],
    "Hatay": ["Gaziantep", "Osmaniye"],
    "Iğdır": ["Ağrı", "Kars"],
    "Isparta": ["Afyonkarahisar", "Antalya", "Burdur", "Konya"],
    "İstanbul": ["Kocaeli", "Tekirdağ"],
    "İzmir": ["Aydın", "Balıkesir", "Manisa"],
    "Kahramanmaraş": ["Adana", "Adıyaman", "Gaziantep", "Malatya", "Osmaniye", "Sivas"],
    "Karabük": ["Bartın", "Bolu", "Çankırı", "Kastamonu", "Zonguldak"],
    "Karaman": ["Antalya", "Konya", "Mersin"],
    "Kars": ["Ağrı", "Ardahan", "Erzurum", "Iğdır"],
    "Kastamonu": ["Bartın", "Çankırı", "Çorum", "Karabük", "Sinop"],
    "Kayseri": ["Adana", "Nevşehir", "Niğde", "Sivas", "Yozgat"],
    "Kilis": ["Gaziantep"],
    "Kırıkkale": ["Ankara", "Kırşehir"],
    "Kırklareli": ["Edirne", "Tekirdağ"],
    "Kırşehir": ["Aksaray", "Ankara", "Kırıkkale", "Nevşehir", "Yozgat"],
    "Kocaeli": ["İstanbul", "Sakarya"],
    "Konya": ["Afyonkarahisar", "Aksaray", "Ankara", "Antalya", "Isparta", "Karaman", "Mersin", "Niğde"],
    "Kütahya": ["Afyonkarahisar", "Balıkesir", "Bilecik", "Bursa", "Eskişehir", "Manisa", "Uşak"],
    "Malatya": ["Adıyaman", "Elazığ", "Erzincan", "Kahramanmaraş", "Sivas"],
    "Manisa": ["Balıkesir", "Denizli", "İzmir", "Kütahya", "Uşak"],
    "Mardin": ["Batman", "Diyarbakır", "Şanlıurfa", "Şırnak"],
    "Mersin": ["Adana", "Antalya", "Karaman", "Konya", "Niğde"],
    "Muğla": ["Antalya", "Aydın", "Burdur", "Denizli"],
    "Muş": ["Ağrı", "Bingöl", "Bitlis", "Erzurum"],
    "Nevşehir": ["Aksaray", "Kayseri", "Kırşehir", "Yozgat"],
    "Niğde": ["Adana", "Aksaray", "Kayseri", "Konya", "Mersin"],
    "Ordu": ["Giresun", "Samsun", "Sivas", "Tokat"],
    "Osmaniye": ["Adana", "Gaziantep", "Hatay", "Kahramanmaraş"],
    "Rize": ["Artvin", "Erzurum", "Trabzon"],
    "Sakarya": ["Bolu", "Bursa", "Düzce", "Kocaeli"],
    "Samsun": ["Amasya", "Çorum", "Ordu", "Sinop"],
    "Şanlıurfa": ["Adıyaman", "Diyarbakır", "Gaziantep", "Mardin"],
    "Siirt": ["Batman", "Bitlis", "Şırnak", "Van"],
    "Sinop": ["Kastamonu", "Samsun"],
    "Şırnak": ["Hakkâri", "Mardin", "Siirt", "Van"],
    "Sivas": ["Erzincan", "Giresun", "Kahramanmaraş", "Kayseri", "Malatya", "Ordu", "Tokat", "Yozgat"],
    "Tekirdağ": ["Çanakkale", "Edirne", "İstanbul", "Kırklareli"],
    "Tokat": ["Amasya", "Ordu", "Sivas", "Yozgat"],
    "Trabzon": ["Bayburt", "Gümüşhane", "Rize"],
    "Tunceli": ["Bingöl", "Elazığ", "Erzincan"],
    "Uşak": ["Afyonkarahisar", "Denizli", "Kütahya", "Manisa"],
    "Van": ["Ağrı", "Bitlis", "Hakkâri", "Siirt", "Şırnak"],
    "Yalova": ["Bursa"],
    "Yozgat": ["Amasya", "Çorum", "Kayseri", "Kırşehir", "Nevşehir", "Sivas", "Tokat"],
    "Zonguldak": ["Bartın", "Karabük"],
}

# İl sınırlarının geometrik merkezine yakın WGS84 koordinatları.
COORDINATES: dict[str, tuple[float, float]] = {
    "Adana": (37.4595, 35.5923),
    "Adıyaman": (37.8049, 38.3346),
    "Afyonkarahisar": (38.622, 30.6527),
    "Ağrı": (39.5753, 43.2689),
    "Amasya": (40.6915, 35.7215),
    "Ankara": (39.7937, 32.6207),
    "Antalya": (36.801, 30.9201),
    "Artvin": (41.1092, 41.8158),
    "Aydın": (37.7534, 28.0168),
    "Balıkesir": (39.6748, 27.8665),
    "Bilecik": (40.1158, 30.1197),
    "Bingöl": (39.0451, 40.7216),
    "Bitlis": (38.5504, 42.4014),
    "Bolu": (40.6015, 31.6656),
    "Burdur": (37.4231, 30.09),
    "Bursa": (40.1149, 29.026),
    "Çanakkale": (40.0558, 26.7508),
    "Çankırı": (40.6899, 33.4281),
    "Çorum": (40.5653, 34.6623),
    "Denizli": (37.7327, 29.2616),
    "Diyarbakır": (38.1364, 40.3457),
    "Edirne": (41.2431, 26.6018),
    "Elazığ": (38.6772, 39.4263),
    "Erzincan": (39.667, 39.3147),
    "Erzurum": (40.0537, 41.5625),
    "Eskişehir": (39.5988, 31.0795),
    "Gaziantep": (37.0921, 37.3437),
    "Giresun": (40.575, 38.5911),
    "Gümüşhane": (40.3318, 39.4133),
    "Hakkâri": (37.4356, 44.1095),
    "Hatay": (36.4408, 36.2558),
    "Isparta": (37.9223, 30.9528),
    "Mersin": (36.6916, 33.8239),
    "İstanbul": (41.1495, 28.8479),
    "İzmir": (38.4827, 27.3139),
    "Kars": (40.4732, 43.0645),
    "Kastamonu": (41.4905, 33.6699),
    "Kayseri": (38.6787, 35.8551),
    "Kırklareli": (41.6815, 27.4442),
    "Kırşehir": (39.3152, 34.1686),
    "Kocaeli": (40.8586, 29.8948),
    "Konya": (38.0363, 32.6416),
    "Kütahya": (39.2723, 29.5877),
    "Malatya": (38.5117, 38.1167),
    "Manisa": (38.7651, 28.1489),
    "Kahramanmaraş": (37.9198, 36.9851),
    "Mardin": (37.367, 40.8986),
    "Muğla": (37.0277, 28.471),
    "Muş": (39.014, 41.8815),
    "Nevşehir": (38.8108, 34.6908),
    "Niğde": (37.9532, 34.7366),
    "Ordu": (40.7875, 37.5374),
    "Rize": (40.9322, 40.869),
    "Sakarya": (40.741, 30.5398),
    "Samsun": (41.2135, 36.0185),
    "Siirt": (37.9486, 42.1852),
    "Sinop": (41.623, 34.884),
    "Sivas": (39.5672, 37.3146),
    "Tekirdağ": (41.112, 27.4438),
    "Tokat": (40.3662, 36.6057),
    "Trabzon": (40.7977, 39.8191),
    "Tunceli": (39.1887, 39.5108),
    "Şanlıurfa": (37.2505, 39.1031),
    "Uşak": (38.5346, 29.3598),
    "Van": (38.4737, 43.6381),
    "Yozgat": (39.6627, 35.251),
    "Zonguldak": (41.2522, 31.841),
    "Aksaray": (38.3707, 33.8411),
    "Bayburt": (40.2369, 40.2312),
    "Karaman": (37.0426, 33.1913),
    "Kırıkkale": (39.7786, 33.6972),
    "Batman": (38.0001, 41.4079),
    "Şırnak": (37.5074, 42.6151),
    "Bartın": (41.5486, 32.4689),
    "Ardahan": (41.1157, 42.7618),
    "Iğdır": (39.9042, 43.965),
    "Yalova": (40.587, 29.1234),
    "Karabük": (41.166, 32.6322),
    "Kilis": (36.8071, 37.1449),
    "Osmaniye": (37.2651, 36.2454),
    "Düzce": (40.8943, 31.2677),
}


PROVINCES: tuple[ProvinceSeed, ...] = (
    ProvinceSeed(
        1, "Adana", "akdeniz", 23, "Akdeniz",
        "Seyhan ve Ceyhan nehirlerinin oluşturduğu Çukurova'nın merkezinde yer alır; kuzeyi Toros Dağları ile çevrilidir.",
        "Pamuk, narenciye, mısır ve soya üretimi; gıda, dokuma ve tarım makineleri sanayisi güçlüdür.",
        "Varda Köprüsü, Karatepe-Aslantaş, Sabancı Merkez Camii, Aladağlar ve Seyhan Barajı öne çıkar.",
        "Acılı mutfağı, kebap kültürü, şalgam ve bici bici yöreye özgüdür.",
        "Seyhan ve Ceyhan nehirlerinin suladığı geniş bir ovanın merkezinde; pamuk, narenciye ve acılı mutfağıyla tanınır.",
        "Torosların eteklerindeki antik köprü ve Aladağlar'ın doğal güzellikleri, bu ili doğa ve kültür rotası yapar.",
    ),
    ProvinceSeed(
        2, "Adıyaman", "guneydogu_anadolu", 701, None,
        "Fırat Nehri'nin batısında, Nemrut Dağı'nın eteklerinde yüksek platolar ve vadiler bulunur.",
        "Tütün, antepfıstığı, tahıl ve bağcılık; Atatürk Barajı çevresinde sulu tarım ve balıkçılık yapılır.",
        "Nemrut Dağı heykelleri, Cendere Köprüsü, Karakuş Tümülüsü ve Atatürk Barajı görülmeye değerdir.",
        "Tütünlü dolma, çiğ köfte ve bağ bozumu geleneği öne çıkar.",
        "Fırat kıyısında tütün, fıstık ve bağcılıkla geçinen; dev baraj gölüne komşu bir il.",
        "Tepesinde dev Kommagene heykelleri bulunan dağın eteklerindeki antik tümülüsler ve Roma köprüsüyle ünlüdür.",
    ),
    ProvinceSeed(
        3, "Afyonkarahisar", "ege", 1021, None,
        "İç Batı Anadolu'da volkanik dağlar, geniş platolar, sıcak su kaynakları ve mermer yatakları bulunur.",
        "Mermer işletmeciliği, gıda ve et ürünleri, seramik, tekstil; tahıl, haşhaş ve şeker pancarı üretimi.",
        "Karahisar Kalesi, Frig Vadisi, termal tesisler, Kocatepe ve Akdağ tabiat parkı öne çıkar.",
        "Sucuk, kaymak, lokum ve termal kültür; taş işçiliği güçlüdür.",
        "Mermer ocakları, termal kaynakları ve et ürünleriyle ünlü; volkanik dağların çevrelediği bir İç Batı Anadolu ili.",
        "Frig anıtları, kaleye tırmanan tarihî sokaklar ve şifalı sular bu ilin başlıca keşif rotalarıdır.",
    ),
    ProvinceSeed(
        4, "Ağrı", "dogu_anadolu", 1632, None,
        "Yüksek platolar, volkanik dağlar ve geniş ovalar; kuzeydoğuda Türkiye'nin en yüksek zirvesi yer alır.",
        "Hayvancılık, süt ve et üretimi, arıcılık; tahıl tarımı ve sınır ticareti.",
        "İshak Paşa Sarayı, Doğubayazıt Kalesi, Meteor Çukuru ve yaylalar öne çıkar.",
        "Otlu peynir, kavurma ve dengbej anlatı geleneği yöre kültürünün parçasıdır.",
        "Türkiye'nin en yüksek volkanik dağının eteklerindeki yüksek plato; hayvancılık ve otlu peynirle tanınır.",
        "İshak Paşa Sarayı ve Doğubayazıt'taki tarihî kale, doğuya açılan sınır kentinin simgeleridir.",
    ),
    ProvinceSeed(
        5, "Amasya", "karadeniz", 411, None,
        "Yeşilırmak'ın derin vadisi boyunca kaya mezarları, verimli bahçeler ve dağlar sıralanır.",
        "Elma başta olmak üzere meyve, tahıl ve şeker pancarı; gıda sanayisi, el sanatları ve turizm.",
        "Harşena Kalesi, Pontus kralları kaya mezarları, şehzadeler şehri evleri ve Ferhat ile Şirin kanalı.",
        "Misket elması, bakır işlemeciliği ve Osmanlı şehir kültürü belirgindir.",
        "Yeşilırmak vadisine yayılan bahçelerde elma yetişir; nehir kıyısındaki Osmanlı evleriyle ünlüdür.",
        "Kaya mezarları, kale ve masal kahramanlarının anlatısı, vadinin iki yanındaki yüksek kayalıklarda buluşur.",
    ),
    ProvinceSeed(
        6, "Ankara", "ic_anadolu", 938, None,
        "İç Anadolu'nun ortasında geniş bir plato üzerinde; Sakarya ve Kızılırmak havzaları arasında yer alır.",
        "Kamu yönetimi, savunma ve makine sanayisi, elektronik, gıda; tahıl ve şeker pancarı üretimi.",
        "Anıtkabir, Gordion, Ankara Kalesi, Beypazarı evleri, Eymir ve Mogan gölleri.",
        "Ankara tavası, simit ve keçi kültürü; devlet tiyatroları ve üniversiteler şehre kimlik katar.",
        "Başkent olmanın getirdiği yönetim ve savunma sanayisiyle öne çıkan; geniş bozkırın ortasındaki büyük kent.",
        "Anıtkabir, Gordion ve tarihî kale mahallesi, bu ilin kültür rotalarının başında gelir.",
    ),
    ProvinceSeed(
        7, "Antalya", "akdeniz", 30, "Akdeniz",
        "Toros Dağları'nın Akdeniz'e dik indiği, uzun kumsallar, mağaralar ve verimli ovalar bulunan bir kıyı ili.",
        "Turizm, seracılık, narenciye, muz, pamuk ve balıkçılık; gıda ve yapı malzemeleri sanayisi.",
        "Kaleiçi, Aspendos, Perge, Side, Alanya Kalesi, Düden Şelalesi ve Olimpos.",
        "Turizm kültürü, Akdeniz mutfağı, portakal ve nar ürünleri öne çıkar.",
        "Akdeniz kıyısında seracılık ve narenciye; tarihî liman, uzun plajlar ve antik tiyatroyla turizmin merkezi.",
        "Kleopatra Plajı, Düden Şelalesi ve Aspendos Antik Tiyatrosu, kıyıdaki bu büyük şehrin simgeleridir.",
    ),
    ProvinceSeed(
        8, "Artvin", "karadeniz", 530, "Karadeniz",
        "Çoruh Nehri'nin derin vadisi, Kaçkar Dağları, buzul gölleri ve yoğun ormanlar ilin dokusunu oluşturur.",
        "Çay, fındık, ormancılık, arıcılık ve hidroelektrik; meyve ve sebze üretimi de yapılır.",
        "Karagöl, Şavşat, Yusufeli, Borçka Karagöl ve yaylalar.",
        "Yayla şenlikleri, tulum, mısır ekmeği ve ahşap mimari kültürel mirasın parçalarıdır.",
        "Çoruh Vadisi'nin yemyeşil yamaçlarında çay, fındık ve arıcılık; baraj gölleri ve yaylalarla ünlü.",
        "Buzul gölleri, sisli orman yolları ve ahşap evleriyle doğa yürüyüşlerinin gözde rotasıdır.",
    ),
    ProvinceSeed(
        9, "Aydın", "ege", 59, "Ege Denizi",
        "Büyük Menderes Nehri'nin oluşturduğu verimli ova, kıyı ovaları ve Aydın Dağları arasında uzanır.",
        "İncir, zeytin, pamuk, kestane ve narenciye; turizm, tekstil ve gıda sanayisi.",
        "Efes, Milet, Priene, Didyma, Afrodisias ve Kuşadası kıyıları.",
        "İncir ve zeytinyağı kültürü, antik kent mirası ve el dokumacılığı.",
        "Büyük Menderes ovasında incir ve zeytin; antik limanlar ve tiyatrolarla dolu bir Ege kenti.",
        "Efes'in antik sokakları, Didyma'daki tapınak ve Kuşadası kıyıları bu ilin adresleridir.",
    ),
    ProvinceSeed(
        10, "Balıkesir", "marmara", 145, "Ege ve Marmara",
        "Marmara ve Ege denizlerine kıyısı vardır; Kaz ve Ulus dağları, Manyas Gölü ve geniş ovalar bulunur.",
        "Zeytin ve zeytinyağı, bor, rüzgâr enerjisi, hayvancılık; turizm ve gıda sanayisi.",
        "Ayvalık, Cunda Adası, Kazdağları, Kuş Cenneti, Marmara Adası ve Şeytan Sofrası.",
        "Zeytinyağı, deniz ürünleri, el sanatları; Ege ve Marmara kültürünün kesişimi.",
        "Zeytinyağı, temiz koylar ve rüzgâr enerjisiyle öne çıkan; iki denize kıyısı olan bir Marmara ili.",
        "Cunda'nın taş sokakları, Ayvalık'ın koyları ve Kazdağları'nın serin ormanları burada buluşur.",
    ),
    ProvinceSeed(
        11, "Bilecik", "marmara", 513, None,
        "Sakarya Nehri'nin geçtiği vadiler, platolar ve ormanlarla kaplı tepeler; Marmara ile İç Anadolu arasında geçiş bölgesi.",
        "Seramik, mermer, tekstil ve gıda sanayisi; zeytin, tahıl ve meyve üretimi.",
        "Söğüt'teki Ertuğrul Gazi Türbesi, Osmanlı kuruluş mirası, Vezirhan ve Pelitözü Göleti.",
        "Osmanlı kuruluş kültürü, çömlekçilik ve yöresel mutfak.",
        "Seramik ve mermer sanayisiyle öne çıkan; Osmanlı'nın kuruluşuna tanıklık eden Söğüt ilçesine komşu il.",
        "Osmanlı kuruluşuna ev sahipliği yapan türbeler, vadideki eski köprüler ve seramik atölyeleri burada görülür.",
    ),
    ProvinceSeed(
        12, "Bingöl", "dogu_anadolu", 1151, None,
        "Doğu Toroslar'ın uzantıları, yüksek platolar, buzul gölleri ve fay hatları boyunca ovalar bulunur.",
        "Hayvancılık, arıcılık, tahıl; jeotermal enerji ve sanayi yatırımları.",
        "Yüzen Ada, Gölbahçe, Kiğı Kalesi ve çevredeki yaylalar.",
        "Yayla kültürü, bal ve dağ mutfağı; halk oyunları canlıdır.",
        "Yüksek dağların arasında yüzen adacıklarla bilinen bir krater gölü; hayvancılık ve balla tanınan il.",
        "Peri bacaları değil, depremle oluşmuş göller ve yaylalar; doğa gözlemcileri için sakin bir rota.",
    ),
    ProvinceSeed(
        13, "Bitlis", "dogu_anadolu", 1500, None,
        "Nemrut Krater Gölü, doğudaki yüksek dağlar ve Van Gölü'nün batı kıyıları ilin başlıca yer şekilleridir.",
        "Tütün, hayvancılık, arıcılık, ceviz ve bal; sınır ticareti.",
        "Ahlat Selçuklu Meydan Mezarlığı, Nemrut Krater Gölü, Van Gölü kıyısı ve Bitlis Kalesi.",
        "Ahlat taş işçiliği, bağcılık ve yüksek yayla kültürü.",
        "Van Gölü'nün batısında, Selçuklu mezarlarıyla ünlü Ahlat ilçesine sahip yüksek bir il.",
        "Dünyanın sayılı krater göllerinden biri ve kıyısındaki Selçuklu mirası, burada aynı rotada görülebilir.",
    ),
    ProvinceSeed(
        14, "Bolu", "karadeniz", 726, None,
        "Kuzey Anadolu Dağları'nın batı bölümü, ormanlar, göller ve kayak platoları; Düzce ve Sakarya ile komşudur.",
        "Ormancılık, hayvancılık, süt ürünleri, turizm; demir-çelik ve gıda sanayisi.",
        "Abant Gölü, Yedigöller, Kartalkaya, Gölcük Tabiat Parkı ve Göynük.",
        "Dolma, mantı ve ahşap ev kültürü; doğa turizmiyle büyüyen bir yerel ekonomi.",
        "Ormanlar ve göllerle kaplı; kayak merkezi, süt ürünleri ve doğa yürüyüşleriyle tanınır.",
        "Abant, Yedigöller ve Kartalkaya aynı ilin sınırları içinde bulunur; her mevsim doğa sunar.",
    ),
    ProvinceSeed(
        15, "Burdur", "akdeniz", 957, None,
        "Göller Yöresi'nin parçası; Salda, Burdur ve çevresindeki krater gölleri, Toroslar'ın batı uzantıları.",
        "Gül ve lavanta, hayvancılık, mermer; gıda ve turizm.",
        "Salda Gölü, Sagalassos, Kibyra, İnsuyu Mağarası ve Burdur Gölü.",
        "Gül ürünleri, el dokumacılığı, Burdur şişi ve yöresel türküler.",
        "Turkuaz renkli Salda Gölü'ne ve beyaz kumsallara komşu; gül ve mermerle tanınan göller ilindeyiz.",
        "Sagalassos'un dağdaki antik tiyatrosu, Salda'nın beyaz kıyıları ve mağaralar bu ilde bir arada.",
    ),
    ProvinceSeed(
        16, "Bursa", "marmara", 155, "Marmara Denizi",
        "Uludağ'ın kuzey eteklerinde verimli ova, güneyde yüksek dağlar ve kıyıda İzmit Körfezi'nin güney kıyıları.",
        "Otomotiv, tekstil, meyve suyu, gıda; kestane, şeftali, zeytin ve ipek böcekçiliği.",
        "Ulu Cami, Cumalıkızık, Kozahan, İznik, Uludağ ve Mudanya.",
        "İskender kebap, kestane şekeri, İznik çinisi ve ipek geleneği.",
        "Uludağ'ın eteklerindeki Osmanlı başkenti; otomotiv sanayisi, kestane şekeri ve İznik çinileriyle ünlü.",
        "Cumalıkızık'ın renkli evleri, Uludağ'ın kayak pistleri ve tarihî hanlar aynı kentte buluşur.",
    ),
    ProvinceSeed(
        17, "Çanakkale", "marmara", 6, "Ege ve Marmara",
        "Çanakkale Boğazı'nın iki yakası, Biga Yarımadası, Gelibolu ve adalar; Ege ile Marmara'yı birleştiren konum.",
        "Balıkçılık, zeytinyağı, şarap, turizm, seramik; tarım ve liman ticareti.",
        "Truva, Assos, Gelibolu Yarımadası, Kilitbahir, Bozcaada ve Gökçeada.",
        "Deniz ürünleri, zeytinyağı, bağcılık ve Truva mitolojisi.",
        "Boğazın iki yakasında kurulmuş; Truva atı, savaş tarihi ve adalarıyla ünlü bir kıyı ili.",
        "Truva'nın efsanevi surları, Gelibolu'nun anıtları ve rüzgârlı adalar bu ilin rotalarıdır.",
    ),
    ProvinceSeed(
        18, "Çankırı", "ic_anadolu", 727, None,
        "Kızılırmak'ın geçtiği derin vadiler, tuz yatakları ve Ilgaz Dağları'nın güney yamaçları.",
        "Tuz üretimi, buğday, arpa, nohut; hayvancılık ve savunma sanayisi yatırımları.",
        "Tuz Mağarası, Ilgaz Dağı Milli Parkı, Çankırı Kalesi ve Yaren evi.",
        "Yaren kültürü, tuz mağaraları ve el sanatları; yöresel türküler.",
        "Yeraltı tuz şehri ve tuz mağarasıyla bilinen; Ilgaz Dağları'nın güneyinde kalan İç Anadolu ili.",
        "Yerin altındaki tuz galerileri ve Ilgaz'ın çam ormanları, bu ilin iki farklı yüzünü gösterir.",
    ),
    ProvinceSeed(
        19, "Çorum", "karadeniz", 801, None,
        "Kızılırmak'ın geniş bir yay çizdiği geçiş bölgesi; dağlar, platolar ve tahıl ovaları.",
        "Nohut, mercimek, pirinç ve tahıl; gıda, çimento ve makine sanayisi.",
        "Hattuşa, Alacahöyük, Boğazkale, Yazılıkaya ve Osmancık.",
        "Hitit uygarlığı mirası, leblebi ve yöresel mutfak.",
        "Hititlerin başkentinin bulunduğu topraklar; nohut, pirinç ve arkeolojik zenginlikle tanınır.",
        "Aslanlı kapılar, yazılı kayalar ve antik başkentin surları bu ilin en ünlü geçmişini anlatır.",
    ),
    ProvinceSeed(
        20, "Denizli", "ege", 354, None,
        "Ege Bölgesi'nin iç kesiminde dağlar ve ovalar; Honaz Dağı, Büyük Menderes'in kolları ve travertenler.",
        "Tekstil, havlu ve bornoz, mermer, turizm; üzüm, zeytin ve elma.",
        "Pamukkale travertenleri, Hierapolis, Laodikeia, Kaklık Mağarası ve Babadağ.",
        "Dokumacılık, Pamukkale turizmi, üzüm ve ev yemekleri.",
        "Beyaz travertenler ve antik Hierapolis ile ünlü; havlu, bornoz ve tekstil üretiminde güçlü bir Ege ili.",
        "Şifalı suların oluşturduğu bembeyaz teraslar ve antik tiyatro, bu ilin simgesel manzarasıdır.",
    ),
    ProvinceSeed(
        21, "Diyarbakır", "guneydogu_anadolu", 674, None,
        "Dicle Nehri'nin kıyısında bazalt platolar, verimli sulak ovalar ve Karacadağ'ın volkanik yükseltileri.",
        "Karpuz, pamuk, tahıl; tekstil, gıda, mermer ve bakır işçiliği.",
        "Sur ilçesi ve Hevsel Bahçeleri, Diyarbakır Kalesi, Malabadi Köprüsü ve Gazi Köşkü.",
        "Bakır işlemeciliği, karpuz, ciğer kebabı ve dengbej kültürü.",
        "Dicle kıyısındaki bazalt surlarla çevrili tarihî şehir; karpuzu ve bakır işçiliğiyle tanınır.",
        "Karataş kapıları, Hevsel Bahçeleri ve Dicle'nin rengi bu ilin hafızasını oluşturur.",
    ),
    ProvinceSeed(
        22, "Edirne", "marmara", 42, "Ege Denizi",
        "Meriç ve Tunca nehirlerinin birleştiği düzlük; Trakya'nın batısında Bulgaristan ve Yunanistan sınırlarına yakın.",
        "Ayçiçeği, pirinç, buğday, hayvancılık; gıda sanayisi ve sınır ticareti.",
        "Selimiye Camii ve Külliyesi, Kırkpınar, Eski Cami, Meriç Köprüsü ve Enez kıyıları.",
        "Yağlı güreş, ciğer, bademli kurabiye, peynir ve Trakya müziği.",
        "İki nehrin buluştuğu, tarihî camisi ve yağlı güreşleriyle ünlü sınır kenti.",
        "Mimar Sinan'ın ustalık eseri olan cami ve her yıl düzenlenen güreş şenliği bu ilin simgeleridir.",
    ),
    ProvinceSeed(
        23, "Elazığ", "dogu_anadolu", 1067, None,
        "Fırat üzerindeki Keban Baraj Gölü, Hazar Gölü, dağlar ve verimli ovalar; Doğu Anadolu'nun batı kapısı.",
        "Bağcılık, hayvancılık, tahıl; tekstil, çimento, mermer ve hidroelektrik.",
        "Harput Kalesi, Hazar Gölü, Keban Barajı, Palu ve Buzluk Mağarası.",
        "Harput mutfağı, peynir, üzüm ve türküler; tarihî mahalle dokusu.",
        "Göl kıyısındaki Harput'un tarihî mahallesi ve bağlarıyla bilinen; Fırat'ın enerji ürettiği il.",
        "Kaleye tırmanan sokaklar, göl manzarası ve yöresel türküler bu ilde birleşir.",
    ),
    ProvinceSeed(
        24, "Erzincan", "dogu_anadolu", 1185, None,
        "Yukarı Fırat havzasında geniş bir ova, Munzur Dağları'nın uzantıları ve Karasu Nehri.",
        "Hayvancılık, tulum peyniri, tahıl, meyve; hidroelektrik ve maden işleme.",
        "Munzur Vadisi, Girlevik Şelalesi, Kemah Kalesi, Tercan ve Otlukbeli.",
        "Tulum peyniri, kesme çorbası ve bağlama kültürü.",
        "Fırat'ın yukarı çığırındaki ovalar; tulum peyniri, Munzur Vadisi ve şelaleleriyle tanınır.",
        "Munzur'un buz gibi suları, tarihî kale ve yaylalar bu doğu ilinin rotalarını oluşturur.",
    ),
    ProvinceSeed(
        25, "Erzurum", "dogu_anadolu", 1890, None,
        "Yüksek platolar, Palandöken Dağları, Çoruh ve Karasu kaynakları; kışların uzun ve sert geçtiği bir konum.",
        "Hayvancılık, süt ürünleri, tahıl; kayak turizmi, ticaret ve organize sanayi.",
        "Palandöken Kayak Merkezi, Yakutiye Medresesi, Çifte Minareli Medrese, Erzurum Kalesi ve Tortum Şelalesi.",
        "Cağ kebabı, kadayıf dolması, küflü peynir, ehram ve bar oyunları.",
        "Palandöken'in kayak pistleri, tarihî medreseleri ve cağ kebabıyla ünlü yüksek plato kenti.",
        "Kar altındaki taş medreseler ve kış sporları, bu ilin en belirgin iki manzarasıdır.",
    ),
    ProvinceSeed(
        26, "Eskişehir", "ic_anadolu", 788, None,
        "Porsuk Çayı'nın geçtiği geniş plato; Sakarya havzası, Frigya vadileri ve lületaşı yatakları.",
        "Seramik, lületaşı, havacılık ve savunma, gıda, tekstil; tahıl ve şeker pancarı.",
        "Odunpazarı evleri, Sazova Bilim Kültür ve Sanat Parkı, Frig Vadisi, Yazılıkaya ve Çatacık.",
        "Lületaşı işlemeciliği, öğrenci kültürü, börek ve Porsuk kıyısı yaşamı.",
        "Porsuk Çayı kıyısındaki öğrenci kenti; lületaşı, seramik ve havacılık sanayisiyle tanınır.",
        "Odunpazarı'nın renkli evleri, parklar ve Frigya anıtları bu ilin kültür rotalarıdır.",
    ),
    ProvinceSeed(
        27, "Gaziantep", "guneydogu_anadolu", 850, None,
        "Verimli platolar, Fırat'a yakın vadiler ve zeytin-fıstık bahçeleri; Suriye sınırına yakın konum.",
        "Antepfıstığı, zeytin, tahıl; tekstil, gıda, baklava ve bakır işçiliği; sanayi ve ticaret.",
        "Zeugma Mozaik Müzesi, Gaziantep Kalesi, Bakırcılar Çarşısı, Rumkale ve Yesemek.",
        "Baklava, fıstık, kebaplar, bakır ve sedef işçiliği.",
        "Fıstık bahçeleri, baklava ve bakır işçiliğiyle ünlü; mozaikleriyle dünyaca tanınan bir sanayi kenti.",
        "Zeugma'nın mozaikleri ve tarihî çarşılardaki bakır atölyeleri bu ilin kültür hazineleridir.",
    ),
    ProvinceSeed(
        28, "Giresun", "karadeniz", 7, "Karadeniz",
        "Karadeniz'e dik inen yeşil dağlar, fındık bahçeleri ve kısa ama serin bir kıyı şeridi.",
        "Fındık, balıkçılık, arıcılık; fındık işleme ve gıda sanayisi.",
        "Giresun Adası, Kümbet Yaylası, Şebinkarahisar Kalesi ve Karagöl.",
        "Fındık kültürü, yayla şenlikleri, hamsi ve deniz ürünleri.",
        "Fındık bahçeleri ve denizdeki adasıyla bilinen; yeşil yamaçların denize indiği Karadeniz ili.",
        "Kümbet Yaylası'nın sisli çayırları ve kıyıdaki tarihî ada bu ilin doğal simgeleridir.",
    ),
    ProvinceSeed(
        29, "Gümüşhane", "karadeniz", 1227, None,
        "Zigana geçidi, Harşit Vadisi ve yüksek dağlar; Karadeniz'in iç kesimindeki sert coğrafya.",
        "Madencilik, hayvancılık, arıcılık, tahıl; meyve ve gıda işleme.",
        "Karaca Mağarası, Zigana, Santa Harabeleri, Torul Kalesi ve Limni Gölü.",
        "Gümüş işçiliği, pestil, köme ve yayla kültürü.",
        "Eski gümüş madenleri, Karaca Mağarası ve Zigana geçidiyle tanınan dağlık bir Karadeniz ili.",
        "Sarkıt-dikitlerle dolu mağarası ve yaylaları, doğa gezisi için burada buluşur.",
    ),
    ProvinceSeed(
        30, "Hakkâri", "dogu_anadolu", 1727, None,
        "Türkiye'nin en yüksek dağlık alanlarından Cilo-Sat kütlesi, Zap Vadisi ve buzul gölleri.",
        "Hayvancılık, arıcılık, tahıl; sınır ticareti ve doğa turizmi potansiyeli.",
        "Cilo-Sat Dağları, Zap Vadisi, Mergabütan Yaylası ve Beytüşşebap yaylaları.",
        "Yayla yaşamı, otlu peynir, kilim dokumacılığı ve dağ kültürü.",
        "Türkiye'nin en yüksek zirvelerinden birine ve buzul göllerine ev sahipliği yapan serin dağlık il.",
        "Zap Vadisi'nin derin boğazları ve Cilo-Sat'ın karlı zirveleri doğa sporcularını çeker.",
    ),
    ProvinceSeed(
        31, "Hatay", "akdeniz", 80, "Akdeniz",
        "Asi Nehri'nin suladığı Amik Ovası, Amanos Dağları ve Akdeniz kıyısı; Türkiye'nin güney ucunda.",
        "Pamuk, zeytin, nar, defne; limon ve tarım ürünleri; işleme, metal ve turizm.",
        "Antakya tarihî kenti, Habib-i Neccar Camii, St. Pierre Kilisesi, Harbiye, İskenderun ve Samandağ.",
        "Mozaik, künefe, biberli ekmek, humus ve çok dilli mutfak kültürü.",
        "Asi Nehri kıyısındaki mozaik kenti; baharatlı mutfağı, defne sabunu ve limonuyla tanınır.",
        "Antik kiliseler, taş sokaklar ve Akdeniz kıyısındaki liman bu ilin kültürel dokusunu oluşturur.",
    ),
    ProvinceSeed(
        32, "Isparta", "akdeniz", 1050, None,
        "Göller Yöresi'nde Eğirdir Gölü, dağlar ve gül bahçeleri; Toroslar'ın batı kesimi.",
        "Gül yağı, elma, kiraz, lavanta; halıcılık, gıda ve turizm.",
        "Eğirdir Gölü, Davraz Kayak Merkezi, Gül Vadisi, Antiocheia ve Kovada Gölü.",
        "Gül hasadı, halı dokumacılığı, elma ve yöresel türküler.",
        "Gül bahçeleri ve elma bahçeleriyle ünlü; göl kıyısında kurulmuş bir Akdeniz ili.",
        "Gül yağı üretimi için hasat zamanı; Eğirdir'in mavi suları ve Davraz'ın pistleri bu ilde.",
    ),
    ProvinceSeed(
        33, "Mersin", "akdeniz", 10, "Akdeniz",
        "Toroslar'ın Akdeniz'e indiği uzun kıyı, verimli Çukurova'nın batısı, Tarsus Ovası ve limanlar.",
        "Turizm, liman ticareti, narenciye, muz, pamuk; petrokimya ve gıda sanayisi.",
        "Kızkalesi, Cennet-Cehennem obrukları, Uzuncaburç, Tarsus, Soli-Pompeiopolis ve Anamur Kalesi.",
        "Akdeniz mutfağı, narenciye, tantuni ve deniz kültürü.",
        "Akdeniz'in uzun kumsalları; muz, narenciye ve büyük limanıyla öne çıkan sıcak kıyı ili.",
        "Kızkalesi'nin denizdeki görüntüsü ve Cennet-Cehennem obrukları bu ilin doğa harikalarıdır.",
    ),
    ProvinceSeed(
        34, "İstanbul", "marmara", 40, "Marmara ve Karadeniz",
        "İstanbul Boğazı, Marmara Denizi, Haliç ve Karadeniz kıyıları; Avrupa ile Asya'nın kesişiminde.",
        "Finans, ticaret, turizm, ulaştırma, yazılım ve sanayi; liman ve hava yolu merkezi.",
        "Ayasofya, Topkapı Sarayı, Sultanahmet, Galata, Kapalıçarşı, Boğaz ve Adalar.",
        "Çok katmanlı mutfak, simit, ringa, baklava ve kültürlerarası şehir yaşamı.",
        "Boğaz'ın iki yakasına yayılan, sarayları ve tarihî yarımadasıyla ünlü finans ve kültür metropolü.",
        "Ayasofya'nın kubbesi, Galata Kulesi'nden Boğaz ve vapurla adalar bu şehrin klasik rotasıdır.",
    ),
    ProvinceSeed(
        35, "İzmir", "ege", 25, "Ege Denizi",
        "Ege Denizi'ne açılan geniş körfez, Gediz Ovası, kıyı ovaları ve kuzeyde Yunt Dağı.",
        "Liman ticareti, sanayi, turizm; zeytin, üzüm, incir, pamuk ve narenciye.",
        "Efes, Bergama, Çeşme, Alaçatı, Kemeraltı, Konak Meydanı ve Sığacık.",
        "Ege mutfağı, zeytinyağı, boyoz, kumru, otlar ve çok kültürlü kent yaşamı.",
        "Ege kıyısındaki büyük körfez kenti; üzüm, zeytinyağı, liman ticareti ve antik kentleriyle ünlü.",
        "Efes'in yamaç evleri, Bergama'nın dik tiyatrosu ve Çeşme'nin rüzgârlı koyları bu ilin çevresindedir.",
    ),
    ProvinceSeed(
        36, "Kars", "dogu_anadolu", 1768, None,
        "Yüksek platolar, Erzurum-Kars yaylası, Aras ve Kars Çayı; sert karasal iklim ve geniş meralar.",
        "Hayvancılık, kaşar peyniri, bal, tahıl; sınır ticareti ve turizm.",
        "Ani Harabeleri, Kars Kalesi, Sarıkamış Kayak Merkezi ve Kuyucuk Gölü.",
        "Kaşar peyniri, bal, aşık edebiyatı ve kaz eti mutfağı.",
        "Yüksek platoda kaşar peyniri ve balıyla tanınan; Orta Çağ'dan kalma Ani harabelerine komşu sınır ili.",
        "Sarıkamış'ın kar ormanları ve Ani'nin yıkık kiliseleri bu ilin en çarpıcı manzaralarıdır.",
    ),
    ProvinceSeed(
        37, "Kastamonu", "karadeniz", 774, "Karadeniz",
        "Küre Dağları, Ilgaz'ın kuzeyi, derin kanyonlar ve Karadeniz'e kısa bir kıyı; orman bakımından zengin.",
        "Ormancılık, bakır işletmeciliği; pirinç, sarımsak, tahıl, hayvancılık ve turizm.",
        "Valla Kanyonu, Ilgaz Dağı, Kastamonu Kalesi, Cide kıyıları ve Daday.",
        "Sarımsak, ahşap mimari, el dokumacılığı ve yayla kültürü.",
        "Ilgaz ormanları ve derin kanyonlarıyla ünlü; sarımsağı ve ahşap konaklarıyla bilinen Karadeniz ili.",
        "Valla Kanyonu'nun yarları, orman yürüyüşleri ve Karadeniz kıyısındaki küçük koylar burada keşfedilir.",
    ),
    ProvinceSeed(
        38, "Kayseri", "ic_anadolu", 1054, None,
        "Erciyes Dağı'nın eteğinde geniş ova, Kızılırmak havzası ve volkanik topraklar.",
        "Mobilya, tekstil, gıda, ticaret; tahıl, şeker pancarı, meyve ve hayvancılık.",
        "Erciyes Kayak Merkezi, Kültepe, Kayseri Kalesi, Soğanlı Vadisi ve Hunat Külliyesi.",
        "Pastırma, mantı, sucuk ve ticaret kültürü; Selçuklu mimarisi.",
        "Erciyes'in eteğindeki ticaret kenti; pastırma, mantı ve mobilya sanayisiyle tanınır.",
        "Volkanik dağın kayak pistleri, antik ticaret merkezi Kültepe ve peri bacaları bu ilde buluşur.",
    ),
    ProvinceSeed(
        39, "Kırklareli", "marmara", 203, "Karadeniz",
        "Istranca Dağları, Karadeniz kıyısı, longoz ormanları ve Trakya'nın kuzeyindeki verimli ovalar.",
        "Ayçiçeği, buğday, bağcılık, hayvancılık; gıda sanayisi ve sınır ticareti.",
        "İğneada Longoz Ormanları, Dupnisa Mağarası, Kıyıköy ve Vize.",
        "Ayçiçeği, peynir, bağ bozumu ve Trakya müziği.",
        "Istranca'nın serin ormanları ve Karadeniz kıyısındaki longozlar; ayçiçeği tarlalarıyla ünlü Trakya ili.",
        "Dupnisa'nın sarkıtları ve İğneada'nın su basmış ormanları doğaseverlerin rotasıdır.",
    ),
    ProvinceSeed(
        40, "Kırşehir", "ic_anadolu", 985, None,
        "Kızılırmak'ın geniş yayı, step platoları, volkanik tepeler ve Hirfanlı Baraj Gölü çevresi.",
        "Tahıl, nohut, şeker pancarı; hayvancılık, termal turizm ve küçük sanayi.",
        "Cacabey Medresesi, Ahi Evran Türbesi, Mucur yeraltı şehri ve Hirfanlı Barajı.",
        "Ahi teşkilatı geleneği, Abdal müziği ve yöresel mutfak.",
        "Ahi teşkilatının manevi merkezi; Cacabey Medresesi ve yeraltı şehriyle bilinen İç Anadolu ili.",
        "Selçuklu medresesi ve yer altındaki tüneller bu ilin tarihî katmanlarını gösterir.",
    ),
    ProvinceSeed(
        41, "Kocaeli", "marmara", 15, "Marmara ve Karadeniz",
        "İzmit Körfezi çevresinde dar bir kıyı şeridi, kuzeyde ormanlık yükseltiler ve yoğun sanayi alanları.",
        "Petrokimya, otomotiv, demir-çelik, lojistik ve liman; sebze ve meyve üretimi.",
        "Hereke halıları, Seka Kampı, Maşukiye, Başiskele ve Kartepe.",
        "Hereke dokuması, sanayi kültürü, pişmaniye ve deniz kıyısı yaşamı.",
        "İzmit Körfezi'nin doğusunda yoğun sanayi, liman ve ulaşım ağlarıyla öne çıkan küçük ama güçlü Marmara ili.",
        "Körfez manzarası, Hereke halıları ve Kartepe'nin karlı zirvesi bu ilin farklı yüzleridir.",
    ),
    ProvinceSeed(
        42, "Konya", "ic_anadolu", 1016, None,
        "Türkiye'nin yüzölçümü en büyük ili; geniş Konya Ovası, Tuz Gölü'nün bir bölümü, Karapınar obrukları.",
        "Buğday, şeker pancarı, ayçiçeği, tahıl; makine, tarım araçları, gıda ve sanayi.",
        "Mevlana Müzesi, Çatalhöyük, Sille, Karapınar Obrukları ve Karatay Medresesi.",
        "Mevlevi kültürü, etli ekmek, börek ve sema geleneği.",
        "Geniş buğday ovalarının ortasında; Mevlana'nın türbesi ve neolitik Çatalhöyük ile tanınan büyük İç Anadolu ili.",
        "Sema gösterileri, tarihî Sille sokakları ve Karapınar'ın obrukları bu ilin keşif rotalarıdır.",
    ),
    ProvinceSeed(
        43, "Kütahya", "ege", 930, None,
        "İç Batı Anadolu'da dağlar, verimli ovalar, kaplıcalar ve seramik kil yatakları; Gediz'in yukarı havzası.",
        "Seramik ve porselen, madencilik, tahıl, hayvancılık; termal turizm.",
        "Çini Müzesi, Aizanoi Zeus Tapınağı, Kütahya Kalesi, Murat Dağı ve Ilıca kaplıcaları.",
        "Çini sanatı, el işlemeciliği, tarhana ve yöresel türküler.",
        "Çini ve porselen üretiminin merkezi; antik Zeus Tapınağı ve kaplıcalarıyla bilinen Ege'nin iç kesimindeki il.",
        "Beyaz zemin üzerine renkli çiniler ve Aizanoi'nin taş sütunları bu ilin estetiğini anlatır.",
    ),
    ProvinceSeed(
        44, "Malatya", "dogu_anadolu", 954, None,
        "Fırat'ın batısında verimli Malatya Ovası, uzun ovalar ve dağlar; kayısı bahçeleri geniş yer kaplar.",
        "Kayısı ve kayısı kurusu, tekstil, gıda; tahıl, hayvancılık ve enerji.",
        "Arslantepe Höyüğü, Battalgazi, Levent Vadisi ve Fırat kıyısı; kayısı bahçeleri.",
        "Kayısı kültürü, kayısı tatlıları, pehlivan güreşleri ve tasavvuf müziği.",
        "Kayısı bahçeleriyle dünyaca tanınan; Fırat'a bakan verimli ova ve arkeolojik höyüğe sahip il.",
        "Kayısı hasadı ve Anadolu'nun en eski yerleşimlerinden birindeki kazı alanı, bu ilin iki simgesi.",
    ),
    ProvinceSeed(
        45, "Manisa", "ege", 71, None,
        "Gediz Ovası, Spil Dağı, kuzeydeki volkanik Kula tepeleri ve Ege kıyısına yakın verimli topraklar.",
        "Üzüm, zeytin, çekirdeksiz kuru üzüm, pamuk; gıda, tekstil ve elektrikli ev aletleri.",
        "Sardes, Spil Dağı Milli Parkı, Kula Peri Bacaları, Salihli kaplıcaları ve Aigai.",
        "Kuru üzüm, bağ bozumu, mesir macunu ve sünnet şenlikleri.",
        "Gediz Ovası'nın üzüm bağları; antik Lidya başkenti Sardes ve Spil Dağı ile tanınan Ege ili.",
        "Bağ bozumu, mesir macunu geleneği ve ağlayan kaya efsanesi bu ilde birleşir.",
    ),
    ProvinceSeed(
        46, "Kahramanmaraş", "akdeniz", 568, None,
        "Güneyde Akdeniz iklimi, kuzeyde Doğu Anadolu'ya geçiş; Ceyhan Nehri, derin vadiler ve yüksek dağlar.",
        "Tekstil ve iplik, gıda; kırmızı biber, ceviz, zeytin, tahıl ve hayvancılık.",
        "Eshab-ı Kehf, Başkonuş Yaylası, Germenica Antik Kenti ve Döngel Mağaraları.",
        "Kırmızı biber, dondurma, tarhana ve salep; tekstil kültürü.",
        "Biberi ve dondurmasıyla ünlü; Ceyhan'ın geçtiği verimli vadide tekstilin güçlü olduğu Akdeniz ili.",
        "Mağara efsaneleri ve serin yaylalar, kırmızı biberin kurutulduğu sokaklarla yan yana.",
    ),
    ProvinceSeed(
        47, "Mardin", "guneydogu_anadolu", 940, None,
        "Dicle'ye bakan taş platolar, Tur Abdin yükseltileri ve Mezopotamya ovasına inen yamaçlar.",
        "Tahıl, mercimek, zeytin, bağcılık; sınır ticareti, el sanatları ve turizm.",
        "Mardin Eski Şehir, Deyrulzafaran Manastırı, Midyat, Dara Antik Kenti ve Zinciriye Medresesi.",
        "Taş mimari, telkâri, sabun, leblebi ve çok dilli kültür.",
        "Mezopotamya ovasına bakan taş evleri; manastırları ve gümüş telkâri işçiliğiyle ünlü sınır ili.",
        "Taş sokaklarda yankılanan ezan ve çan sesleri, bu ilin hoşgörü mirasını anlatır.",
    ),
    ProvinceSeed(
        48, "Muğla", "ege", 660, "Ege ve Akdeniz",
        "Ege ile Akdeniz'in kesişen kıyıları, çam ormanları, uzun yarımadalar ve dağlar; Bodrum, Marmaris, Fethiye.",
        "Turizm, balıkçılık, arıcılık; narenciye, badem, zeytinyağı ve seracılık.",
        "Bodrum Kalesi, Ölüdeniz, Dalyan, Marmaris, Fethiye ve Knidos.",
        "Mavi yolculuk, çam balı, deniz ürünleri ve seramik.",
        "Ege ile Akdeniz'in buluştuğu koylar; mavi yolculuk, çam balı ve antik limanlarla ünlü tatil ili.",
        "Ölüdeniz'in mavi lagünü, Dalyan'ın kaya mezarları ve Bodrum'un kalesi bu ilde bir arada.",
    ),
    ProvinceSeed(
        49, "Muş", "dogu_anadolu", 1334, None,
        "Muş Ovası, Murat Nehri, yüksek dağlar ve krater gölleri; Doğu Anadolu'nun ortasında geniş bir havza.",
        "Hayvancılık, tahıl, şeker pancarı, patates; arıcılık ve süt ürünleri.",
        "Malazgirt, Muş Kalesi, Murat Vadisi, Billoris ve yaylalar.",
        "Lale soğanı, otlu peynir, kilim ve yayla kültürü.",
        "Murat Nehri'nin suladığı geniş ovanın merkezi; Malazgirt'in tarihi ve besiciliğiyle tanınan doğu ili.",
        "Dağların arasındaki ovada lale soğanları ve kilim tezgâhları, kültürün somut izleridir.",
    ),
    ProvinceSeed(
        50, "Nevşehir", "ic_anadolu", 1200, None,
        "Kapadokya'nın peribacaları, volkanik tüf platoları, Kızılırmak ve Derinkuyu'nun yeraltı şehirleri.",
        "Turizm, bağcılık, şarap, patates, tahıl; el sanatları ve seramik.",
        "Göreme Açık Hava Müzesi, Uçhisar Kalesi, Derinkuyu, Avanos ve Devrent Vadisi.",
        "Peribacaları, güvercinlikler, şarap ve çömlekçilik.",
        "Peribacaları ve yeraltı şehirleriyle dünyaca ünlü Kapadokya'nın merkezi; bağcılık ve çömlekçilik yapılır.",
        "Balonların üzerinde süzüldüğü vadilerde; kaya kiliseleri, yeraltı şehirleri ve çömlek atölyeleri var.",
    ),
    ProvinceSeed(
        51, "Niğde", "ic_anadolu", 1229, None,
        "Aladağlar'ın kuzey eteklerinde yüksek platolar, volkanik topraklar ve meyve bahçeleri.",
        "Elma, patates, tahıl; madencilik, gıda ve hayvancılık.",
        "Aladağlar, Gümüşler Manastırı, Tyana, Niğde Kalesi ve Eynelli.",
        "Elma, patates, halı ve yayla kültürü.",
        "Aladağlar'ın kuzeyindeki yüksek platoda elma ve patates; kaya manastırıyla bilinen İç Anadolu ili.",
        "Kaya içine oyulmuş manastır ve Aladağlar'ın zirveleri, doğa ve tarihi aynı rotada sunar.",
    ),
    ProvinceSeed(
        52, "Ordu", "karadeniz", 5, "Karadeniz",
        "Karadeniz'e dik inen yemyeşil dağlar, fındık bahçeleri, yaylalar ve dar kıyı ovaları.",
        "Fındık, balıkçılık, arıcılık; fındık işleme, gıda ve turizm.",
        "Boztepe, Ulugöl, Çambaşı Yaylası, Yason Burnu ve Kurul Kalesi.",
        "Fındık, hamsi, yayla şenlikleri ve horon.",
        "Fındık bahçeleri ve balıyla ünlü; Boztepe'den körfezi izleyen yeşil Karadeniz ili.",
        "Yayla sisinde çay demleyip fındık bahçelerinde yürüyebileceğiniz bir Karadeniz rotasıdır.",
    ),
    ProvinceSeed(
        53, "Rize", "karadeniz", 10, "Karadeniz",
        "Kaçkar Dağları'nın kuzey yamaçları, Fırtına Vadisi, çay bahçeleri ve sık yağışlı iklim.",
        "Çay, fındık, balıkçılık; çay işleme, gıda ve turizm.",
        "Ayder Yaylası, Pokut, Fırtına Vadisi, Zilkale ve Çamlıhemşin.",
        "Çay kültürü, mıhlama, horon, ahşap evler ve yayla yaşamı.",
        "Her mevsim yağış alan; çay bahçeleri, sisli yaylalar ve Fırtına Vadisi'yle ünlü Karadeniz ili.",
        "Ayder'in kaplıcaları ve Pokut'un bulutlara yakın evleri bu ilin simgesel yayla manzarasıdır.",
    ),
    ProvinceSeed(
        54, "Sakarya", "marmara", 31, "Karadeniz",
        "Sakarya Nehri'nin denize ulaştığı verimli ova, Sapanca Gölü, ormanlar ve kuzeyde Karadeniz kıyısı.",
        "Otomotiv, tekstil, gıda ve kimya sanayisi; fındık, sebze ve meyve üretimi.",
        "Sapanca Gölü, Taraklı evleri, Maşukiye, Acarlar Longozu ve Kartepe.",
        "Taraklı'nın ahşap mimarisi, fındık, ıslama köfte ve doğa turizmi.",
        "Sapanca Gölü kıyısında; akan nehir, longoz ormanı ve sanayiyle tanınan Marmara ili.",
        "Taraklı'nın Osmanlı evleri ve Acarlar Longozu, bu ilin sakin doğa köşeleridir.",
    ),
    ProvinceSeed(
        55, "Samsun", "karadeniz", 4, "Karadeniz",
        "Kızılırmak ve Yeşilırmak'ın oluşturduğu iki büyük delta, Bafra ve Çarşamba ovaları; uzun Karadeniz kıyısı.",
        "Tütün, fındık, çeltik, sebze; liman, gıda, tekstil ve sanayi.",
        "Amisos Tepesi, Bandırma Vapuru, Kızılırmak Deltası, Bafra ve Ladik Gölü.",
        "Hamsi, tütün, bakır işlemeciliği ve Kurtuluş Savaşı mirası.",
        "Kızılırmak Deltası'nın kuşları ve Bandırma Vapuru; tütün, fındık ve limanıyla bilinen Karadeniz kenti.",
        "Delta kuş cenneti ve millî mücadelenin başladığı liman, bu ilde tarih ve doğayı buluşturur.",
    ),
    ProvinceSeed(
        56, "Siirt", "guneydogu_anadolu", 895, None,
        "Botan Vadisi, güneydoğuya uzanan dağ sıraları ve Dicle'nin kolları; sıcak ve kurak yazlar.",
        "Antepfıstığı, tahıl, hayvancılık; tekstil ve sınır ticareti.",
        "Tillo, Botan Vadisi, Veysel Karani Türbesi ve Siirt Kalesi.",
        "Menengiç kahvesi, bıttım sabunu, fıstık ve el dokumacılığı.",
        "Botan Vadisi'nin dik yamaçlarında kurulmuş; fıstık, menengiç kahvesi ve türbeleriyle tanınan il.",
        "Tillo'nun taş evleri ve vadiden yükselen serin rüzgâr, bu ilin hafızasını taşır.",
    ),
    ProvinceSeed(
        57, "Sinop", "karadeniz", 30, "Karadeniz",
        "Türkiye'nin en kuzeyine uzanan İnceburun, dik kıyılar, Hamsilos Koyu ve ormanlık dağlar.",
        "Balıkçılık, fındık, tahıl; tersane, turizm ve küçük ölçekli sanayi.",
        "Sinop Kalesi, Hamsilos Koyu, Erfelek Şelaleleri, İnceburun ve Balatlar.",
        "Hamsi, balıkçılık kültürü, kale surları ve yöresel türküler.",
        "Karadeniz'in en kuzey ucundaki burunda, dik kayalıklar ve hamsi kültürüyle tanınan liman kenti.",
        "Hamsilos'un koyu ve Erfelek'in şelaleleri, en kuzeydeki bu yarımadanın doğa hazineleridir.",
    ),
    ProvinceSeed(
        58, "Sivas", "ic_anadolu", 1285, None,
        "Yüksek İç Anadolu platoları, Kızılırmak'ın doğduğu topraklar, dağlar ve geniş bozkırlar.",
        "Tahıl, şeker pancarı, hayvancılık; demir-çelik, çimento, tekstil ve enerji.",
        "Divriği Ulu Camii ve Şifahanesi, Gök Medrese, Kangal Balıklı Kaplıcası ve Zara.",
        "Kangal çoban köpeği, Sivas köftesi, aşık edebiyatı ve halı.",
        "Yüksek platolarda buğday ve hayvancılık; Divriği'nin taş işçiliği ve Kangal'ın kaplıcasıyla ünlü il.",
        "Unesco listesindeki taş kapılar ve bozkırdaki termal kaplıca, bu ilin zıt güzellikleridir.",
    ),
    ProvinceSeed(
        59, "Tekirdağ", "marmara", 10, "Marmara Denizi",
        "Marmara Denizi kıyısı, Ergene Ovası, bağlar ve ayçiçeği tarlaları; Trakya'nın güneydoğusunda.",
        "Ayçiçeği, buğday, bağcılık; şarap, gıda, tekstil, kimya ve liman sanayisi.",
        "Rakı Müzesi, Tekirdağ Arkeoloji Müzesi, Kumbağ, Uçmakdere ve Marmara Ereğlisi.",
        "Köfte, rakı ve deniz ürünleri; bağ bozumu ve Trakya mutfağı.",
        "Marmara kıyısındaki bağlar, ayçiçeği tarlaları ve limanıyla öne çıkan Trakya ili.",
        "Kıyıdaki bağlarda üzüm toplamak ve yamaç paraşütüyle Uçmakdere'yi izlemek bu ilin rotalarıdır.",
    ),
    ProvinceSeed(
        60, "Tokat", "karadeniz", 623, None,
        "Yeşilırmak'ın geçtiği Kazova, dağlar ve geçitler; Karadeniz ile İç Anadolu arasında geçiş iklimi.",
        "Domates, üzüm, şeker pancarı, tahıl; tekstil, gıda ve bakır işlemeciliği.",
        "Ballıca Mağarası, Niksar Kalesi, Zile Kalesi, Tokat Kalesi ve Kaz Gölü.",
        "Bakır işlemeciliği, zile pekmezi, narince üzümü ve yöresel mutfak.",
        "Yeşilırmak vadisinde domates ve üzüm; mağarası, kaleleri ve bakır işçiliğiyle tanınan geçiş bölgesi ili.",
        "Ballıca'nın sarkıtları ve Niksar'ın tarihî surları, bu ilin en bilinen iki durağıdır.",
    ),
    ProvinceSeed(
        61, "Trabzon", "karadeniz", 20, "Karadeniz",
        "Karadeniz'e dik inen dağlar, Değirmendere Vadisi, yaylalar ve dar kıyı şeridi; Uzungöl ve Sümela çevresi.",
        "Fındık, çay, balıkçılık; liman, gıda, tekstil ve turizm.",
        "Sümela Manastırı, Uzungöl, Ayasofya Müzesi, Boztepe ve Güzelyayla.",
        "Hamsi, kuymak, horon, kemençe ve yayla kültürü.",
        "Sümela Manastırı'nın kayalıkları, Uzungöl'ün sisli manzarası ve hamsi kültürüyle ünlü liman kenti.",
        "Kayalıklara oyulmuş manastır ve göl kenarındaki ahşap evler bu ilin simgeleridir.",
    ),
    ProvinceSeed(
        62, "Tunceli", "dogu_anadolu", 914, None,
        "Munzur ve Pülümür dağları, derin vadiler, buzul gölleri ve Munzur Nehri'nin berrak suları.",
        "Hayvancılık, arıcılık, tahıl, ceviz; hidroelektrik ve doğa turizmi.",
        "Munzur Vadisi Milli Parkı, Munzur Gözeleri, Pertek Kalesi ve Pülümür.",
        "Munzur kültürü, otlu peynir, ceviz ve doğa yürüyüşü.",
        "Munzur Vadisi'nin buz gibi kaynakları ve yüksek dağ çayırlarıyla tanınan, nüfusu seyrek doğu ili.",
        "Kaynak sularının yüzeye çıktığı gözeler ve vadideki yürüyüş yolları bu ilin doğa mirasıdır.",
    ),
    ProvinceSeed(
        63, "Şanlıurfa", "guneydogu_anadolu", 518, None,
        "Harran Ovası, Fırat Nehri, bazalt platolar ve sıcak iklim; Türkiye'nin en eski yerleşim alanlarından biri.",
        "Pamuk, buğday, antepfıstığı, mercimek; tarım, tekstil, turizm ve hayvancılık.",
        "Göbeklitepe, Balıklıgöl, Harran evleri, Halfeti ve Şuayp Şehri.",
        "Çiğ köfte, isot, mırra kahvesi ve geleneksel sıra geceleri.",
        "Fırat'ın doğusundaki bereketli ovada; Göbeklitepe'nin tarih öncesi tapınakları ve isotuyla tanınan il.",
        "Harran'ın kubbe evleri ve suya yansıyan Balıklıgöl, bu ilin en tanınmış görüntüleridir.",
    ),
    ProvinceSeed(
        64, "Uşak", "ege", 906, None,
        "İç Batı Anadolu'da dağlar, platolar ve Ulubey Kanyonu; Ege'nin iç kesimine geçiş.",
        "Tekstil, deri, halı, gıda; tahıl, şeker pancarı ve hayvancılık.",
        "Ulubey Kanyonu, Blaundus Antik Kenti, Uşak Arkeoloji Müzesi ve Clandras Köprüsü.",
        "Deri işlemeciliği, dokumacılık ve yöresel el sanatları.",
        "Deri ve tekstil üretimiyle tanınan; Ulubey Kanyonu ve Blaundus antik kentine ev sahipliği yapan Ege ili.",
        "Kanyonun cam terası ve antik kentin kayaya oyulmuş evleri bu ilin keşif noktalarıdır.",
    ),
    ProvinceSeed(
        65, "Van", "dogu_anadolu", 1727, None,
        "Türkiye'nin en büyük gölü Van Gölü, çevresindeki volkanik dağlar, yaylalar ve geniş platolar.",
        "Hayvancılık, otlu peynir, arıcılık; göl balıkçılığı, sınır ticareti ve turizm.",
        "Akdamar Kilisesi, Van Kalesi, Muradiye Şelalesi, Gevaş ve Hoşap Kalesi.",
        "Otlu peynir, Van kahvaltısı, kilim ve göl kültürü.",
        "Türkiye'nin en büyük gölünün kıyısında; otlu peynir ve Van kahvaltısıyla ünlü yüksek rakımlı il.",
        "Gölün ortasındaki adadaki kilise ve kale surları, bu ilin eşsiz manzarasını tamamlar.",
    ),
    ProvinceSeed(
        66, "Yozgat", "ic_anadolu", 1298, None,
        "İç Anadolu'nun kuzeyinde yüksek platolar, Kızılırmak vadisi, step ve çam ormanları.",
        "Tahıl, nohut, şeker pancarı, mercimek; hayvancılık ve gıda sanayisi.",
        "Yozgat Çamlığı Milli Parkı, Kerkenes Antik Kenti, Kazankaya Kanyonu ve Sarıkaya Roma Hamamı.",
        "Nohut, yöresel türküler, el dokumacılığı ve bozkır mutfağı.",
        "Bozkırın ortasında bir çam ormanı adası; nohutu ve Hitit öncesi Kerkenes kentiyle tanınan İç Anadolu ili.",
        "Şehir merkezindeki koru ve eski kaya yerleşimi, bozkırda sürpriz bir doğa molası sunar.",
    ),
    ProvinceSeed(
        67, "Zonguldak", "karadeniz", 50, "Karadeniz",
        "Dik Karadeniz kıyıları, taşkömürü havzası, ormanlık dağlar ve derin vadiler.",
        "Taşkömürü madenciliği, demir-çelik, liman, ormancılık; balıkçılık ve turizm.",
        "Gökgöl Mağarası, Ilıksu, Çatalağzı, Filyos ve tarihî maden ocakları.",
        "Madenci kültürü, hamsi, puğaça ve Karadeniz müziği.",
        "Taşkömürü madenciliğinin merkezi; dik kıyıları, mağarası ve madenci kültürüyle tanınan Karadeniz ili.",
        "Yeraltı galerilerini ve Gökgöl'ün sarkıtlarını aynı gezide görebileceğiniz bir sanayi mirası kenti.",
    ),
    ProvinceSeed(
        68, "Aksaray", "ic_anadolu", 980, None,
        "Ihlara Vadisi, Melendiz Çayı, Hasandağı volkanik kütlesi, Tuz Gölü kıyısı ve geniş platolar.",
        "Tahıl, şeker pancarı, hayvancılık; gıda, makine ve otomotiv yan sanayisi.",
        "Ihlara Vadisi, Sultanhanı Kervansarayı, Hasandağı, Ağzıkarahan ve Mamasın Barajı.",
        "Sultanhanı'nın halı dokumacılığı, yöresel mutfak ve Selçuklu mirası.",
        "Ihlara Vadisi'nin kaya kiliseleri ve Sultanhanı Kervansarayı; Hasandağı'nın gölgesindeki İç Anadolu ili.",
        "Derin vadi boyunca uzanan kaya yerleşimleri ve kervan yolu, burada tarihî bir rota oluşturur.",
    ),
    ProvinceSeed(
        69, "Bayburt", "karadeniz", 1550, None,
        "Çoruh Nehri çevresinde yüksek platolar, dağlar ve derin geçitler; Doğu Karadeniz'in iç kesimi.",
        "Hayvancılık, arıcılık, tahıl; ehram dokumacılığı ve sınır ticareti potansiyeli.",
        "Bayburt Kalesi, Baksı Müzesi, Varzahan Kiliseleri ve Çoruh Vadisi.",
        "Ehram dokumacılığı, kuşburnu, bal ve yayla kültürü.",
        "Çoruh Vadisi'ndeki yüksek platoda; ehram dokumacılığı ve balıyla tanınan, sakin bir Karadeniz ili.",
        "Dağdaki bir müze ve tarihî kale, bu küçük ilin kültürel rotasını oluşturur.",
    ),
    ProvinceSeed(
        70, "Karaman", "ic_anadolu", 1039, None,
        "Toroslar'ın kuzey eteklerinde geniş ova, step platoları ve Karadağ'ın volkanik yapısı.",
        "Buğday, elma, kiraz, hayvancılık; tarım makineleri, gıda ve taş işleme.",
        "Karadağ, Binbir Kilise, Taşkale tahıl ambarları, Manazan Mağaraları ve Karaman Müzesi.",
        "Elma, taş ambarlar, Karamanoğlu kültürü ve yöresel türküler.",
        "Toroslar'ın kuzeyinde elma bahçeleri; kayaya oyulmuş ambarlar ve Binbir Kilise ile tanınan İç Anadolu ili.",
        "Taşkale'nin uçurumdaki tahıl ambarları ve Manazan'ın mağaraları jeolojiyle tarihi birleştirir.",
    ),
    ProvinceSeed(
        71, "Kırıkkale", "ic_anadolu", 695, None,
        "Kızılırmak'ın geçtiği derin vadiler, geniş platolar ve Ankara'ya komşu sanayi aksı.",
        "Demir-çelik, makine, savunma, kimya; tahıl, şeker pancarı ve hayvancılık.",
        "Çeşnigir Köprüsü, Hasandede, Kırıkkale Silah Müzesi ve Kapuluk Vadisi.",
        "Makine sanayisi, yöresel mutfak ve Çeşnigir'in tarihî köprüsü.",
        "Kızılırmak üzerindeki tarihî köprü ve demir-çelik sanayisiyle öne çıkan küçük İç Anadolu ili.",
        "Nehir vadisindeki taş köprü, sanayi kentinin tarihî arka planını oluşturur.",
    ),
    ProvinceSeed(
        72, "Batman", "guneydogu_anadolu", 550, None,
        "Dicle Nehri kıyısı, Hasankeyf çevresindeki kanyonlar ve verimli Batman Ovası.",
        "Petrol rafinerisi, tekstil, gıda; buğday, pamuk ve hayvancılık.",
        "Hasankeyf, Batman Kalesi, Dicle Vadisi ve Malabadi Köprüsü.",
        "Hasankeyf kültürü, petrol emekçisi kimliği, yöresel mutfak ve el sanatları.",
        "Dicle kıyısındaki mağara yerleşimleri ve petrol rafinerisiyle bilinen Güneydoğu ili.",
        "Kanyonun kayalıklarına oyulmuş tarihî yerleşim, bu ilin en güçlü kültür mirasıdır.",
    ),
    ProvinceSeed(
        73, "Şırnak", "guneydogu_anadolu", 1470, None,
        "Cudi ve Gabar dağları, Dicle'nin kolları, derin vadiler ve yüksek platolar; sınır hattında.",
        "Petrol, hayvancılık, tahıl, arıcılık; sınır ticareti ve el sanatları.",
        "Cudi Dağı, Cizre Ulu Camii, Gabar Dağı ve tarihî taş köprüler.",
        "Cizre'nin medrese kültürü, kilim, bal ve yayla mutfağı.",
        "Cudi Dağı'nın eteklerinde, sınırın hemen yanındaki dağlık il; petrolde ve arıcılıkta öne çıkar.",
        "Tarihî Ulu Cami'nin taşları ve dağların yüksek yaylaları bu ilin kültürel coğrafyasını anlatır.",
    ),
    ProvinceSeed(
        74, "Bartın", "karadeniz", 12, "Karadeniz",
        "Bartın Çayı'nın denize ulaştığı vadi, Amasra kıyıları ve ormanlık dağlar.",
        "Ormancılık, madencilik, balıkçılık; Amasra turizmi ve el sanatları.",
        "Amasra Kalesi, İnkumu Plajı, Ulus ve Çeştepe.",
        "Amasra'nın deniz kültürü, ahşap oymacılığı, balık ve yayla yemekleri.",
        "Taş sokakları denize inen Amasra ilçesi, ormanları ve ahşap evleriyle bilinen küçük Karadeniz ili.",
        "Amasra'nın kalesi, çarşısı ve İnkumu'nun kumsalı aynı kısa rotada keşfedilebilir.",
    ),
    ProvinceSeed(
        75, "Ardahan", "dogu_anadolu", 1829, None,
        "Çıldır Gölü, yüksek volkanik platolar, Kura Nehri ve sert karasal iklim; Gürcistan sınırında.",
        "Hayvancılık, süt ürünleri, bal, tahıl; sınır ticareti ve doğa turizmi.",
        "Çıldır Gölü, Ardahan Kalesi, Posof, Kura Nehri ve Yalnızçam Dağları.",
        "Kış balıkçılığı, kaşar peyniri, bal, tulum ve yayla şenlikleri.",
        "Donmuş gölünde kış balıkçılığı yapılan; kaşar peyniri ve yüksek yaylalarıyla tanınan sınır ili.",
        "Buz tutan gölün üzerinde balıkçılar ve karlı platolar, bu ilin en güçlü kış manzarasıdır.",
    ),
    ProvinceSeed(
        76, "Iğdır", "dogu_anadolu", 858, "None",
        "Aras Nehri'nin suladığı verimli ova, Ağrı Dağı'nın kuzey etekleri ve yarı kurak iklim.",
        "Kayısı, pamuk, tahıl, hayvancılık; sınır ticareti ve gıda işleme.",
        "Aras Vadisi, Iğdır Ovası, Ağrı Dağı manzarası ve Korhan Yaylası.",
        "Kayısı, pestil, otlu peynir ve çok kültürlü sınır yaşamı.",
        "Türkiye'nin en yüksek dağının kuzey eteğindeki verimli ova; kayısı ve pamuk üretimiyle öne çıkan sınır ili.",
        "Karstik dağ manzarasına karşılık, ilkbaharda kayısı ağaçlarının açtığı sıcak bir vadi.",
    ),
    ProvinceSeed(
        77, "Yalova", "marmara", 10, "Marmara Denizi",
        "Marmara Denizi'nin güney kıyısı, Armutlu Yarımadası'nın kuzeyi, ormanlar ve termal kaynaklar.",
        "Süs bitkileri ve seracılık, turizm; meyve, zeytin ve balıkçılık.",
        "Yürüyen Köşk, Termal kaplıcaları, Karaca Arboretumu, Dipsiz Göl ve Çınarcık.",
        "Çiçek yetiştiriciliği, termal kültür ve deniz kıyısı yaşamı.",
        "Marmara kıyısında çiçek seraları ve termal sular; küçük ama yemyeşil bir geçiş ili.",
        "Ağaçlı bahçeler içindeki tarihî köşk ve şifalı kaplıcalar bu ilin sakin rotalarıdır.",
    ),
    ProvinceSeed(
        78, "Karabük", "karadeniz", 285, None,
        "Filyos Vadisi, Yenice ormanları, Safranbolu'nun tarihî dokusu ve demir-çelik tesisleri.",
        "Demir-çelik, ormancılık, turizm; tahıl, meyve ve arıcılık.",
        "Safranbolu Eski Çarşı ve evleri, Yenice Ormanları, Hadrianapolis ve Eskipazar.",
        "Safranbolu'nun tarihî çarşıları, safran, ahşap mimari ve yöresel ev yemekleri.",
        "UNESCO mirası Osmanlı evleriyle ünlü Safranbolu; demir-çelik sanayisiyle öne çıkan Karadeniz ili.",
        "Tarihî çarşıda el yapımı bakır ve lokum, ormanlık arazide doğa yürüyüşleriyle buluşur.",
    ),
    ProvinceSeed(
        79, "Kilis", "guneydogu_anadolu", 640, None,
        "Suriye sınırında dalgalı platolar, zeytinlikler ve fıstık bahçeleri; Akdeniz ile Güneydoğu arasında geçiş.",
        "Zeytinyağı, antepfıstığı, tahıl; sınır ticareti, gıda ve tekstil.",
        "Ravanda Kalesi, Kilis Arkeoloji Müzesi, Neşet Efendi Konağı ve konak dokusu.",
        "Zeytinyağı, fıstık, peynirli irmik tatlısı ve el sanatları.",
        "Zeytinlikler ve fıstık bahçeleriyle çevrili sınır kenti; zeytinyağı ve tarihî konaklarıyla bilinir.",
        "Yemyeşil zeytin ağaçları arasındaki kale kalıntısı, bu ilin kısa ve etkileyici rotasıdır.",
    ),
    ProvinceSeed(
        80, "Osmaniye", "akdeniz", 125, None,
        "Ceyhan Nehri'nin doğusu, Nur Dağları'nın batı yamaçları, Çukurova'nın kuzeydoğusu ve Akdeniz'e yakın ovalar.",
        "Yer fıstığı, pamuk, mısır, tahıl; tekstil, gıda ve demir-çelik.",
        "Karatepe-Aslantaş Milli Parkı ve açık hava müzesi, Zorkun Yaylası, Toprakkale ve Kastabala.",
        "Yer fıstığı, kebaplar, yayla kültürü ve Karatepe'nin Geç Hitit kabartmaları.",
        "Ceyhan'ın doğusundaki ova; yer fıstığı ve Geç Hitit kabartmalarıyla ünlü, Akdeniz'e komşu il.",
        "Açık hava müzesindeki taş aslanlar ve serin yayla, bu ilin tarih ve doğa duraklarıdır.",
    ),
    ProvinceSeed(
        81, "Düzce", "karadeniz", 140, "Karadeniz",
        "Düzce Ovası, Akçakoca kıyıları, Kaynaşlı ve Yığılca ormanları; batı Karadeniz'in geçiş bölgesi.",
        "Fındık, ormancılık, hayvancılık; otomotiv yan sanayi, tekstil ve gıda.",
        "Akçakoca Kalesi, Güzeldere Şelalesi, Konuralp Antik Kenti ve Samandere.",
        "Fındık, Konuralp pilavı, el işlemeciliği ve yayla kültürü.",
        "Karadeniz kıyısında fındık bahçeleri, şelaleler ve antik Konuralp; sanayisiyle de büyüyen genç il.",
        "Akçakoca'nın kıyısı ve Güzeldere'nin şelalesi, bu ilin doğa ile denizi buluşturan yüzüdür.",
    ),
)

BADGES: tuple[dict, ...] = (
    {"code": "first_correct", "title": "İlk Adım", "description": "İlk doğru cevabını vererek haritaya adım attın.", "icon": "🌱", "color": "#4d9b62", "sort_order": 1},
    {"code": "correct_10", "title": "Harita Kaşifi", "description": "10 soruyu doğru cevapladın.", "icon": "🧭", "color": "#2a9d8f", "sort_order": 2},
    {"code": "correct_25", "title": "Şehir Dedektifi", "description": "25 soruyu doğru cevapladın.", "icon": "🔎", "color": "#4f7dd9", "sort_order": 3},
    {"code": "correct_50", "title": "Coğrafya Yıldızı", "description": "50 soruyu doğru cevapladın.", "icon": "⭐", "color": "#c59a32", "sort_order": 4},
    {"code": "streak_3", "title": "Seri Başladı", "description": "Üst üste 3 doğru cevap verdin.", "icon": "🔥", "color": "#e98a47", "sort_order": 5},
    {"code": "streak_5", "title": "Pusula Ateşi", "description": "Üst üste 5 doğru cevap verdin.", "icon": "🚀", "color": "#c46868", "sort_order": 6},
    {"code": "region_complete", "title": "Bölge Fatihi", "description": "Bir coğrafi bölgedeki tüm illeri doğru buldun.", "icon": "🗺️", "color": "#8267bd", "sort_order": 7},
    {"code": "difficulty_3", "title": "Pusula Ustası", "description": "3. zorluk düzeyine ulaştın.", "icon": "🏔️", "color": "#926349", "sort_order": 8},
    {"code": "no_hint_5", "title": "Kendi Pusulam", "description": "5 doğru cevabı ipucu kullanmadan tamamladın.", "icon": "✨", "color": "#4f7dd9", "sort_order": 9},
    {"code": "explorer_all_regions", "title": "Türkiye Turu", "description": "Yedi coğrafi bölgenin her birinde en az bir ili keşfettin.", "icon": "🧳", "color": "#c59a32", "sort_order": 10},
)


REGION_CLIMATE: dict[str, str] = {
    "marmara": "Marmara geçiş iklimi görülür; kışlar serin ve yağışlı, yazlar ılık ve sıcaktır. Bitki örtüsünde makiler ve ormanlar yer alır.",
    "ege": "Akdeniz iklimi egemendir; yazlar sıcak ve kurak, kışlar ılık ve yağışlıdır. Kıyıda maki, iç kesimde orman ve step görülür.",
    "akdeniz": "Akdeniz iklimi görülür; yazlar sıcak ve kurak, kışlar ılık ve yağışlıdır. Kıyıda maki, yükseklerde orman yaygındır.",
    "ic_anadolu": "Karasal iklim görülür; yazlar sıcak ve kurak, kışlar soğuk ve kar yağışlıdır. Bozkır, ilin belirgin bitki örtüsüdür.",
    "karadeniz": "Her mevsim yağışlı Karadeniz iklimi görülür; yazlar serin, kışlar ılıktır. Yoğun ormanlar ve yayla çayırları yaygındır.",
    "dogu_anadolu": "Sert karasal iklim görülür; kışlar uzun, soğuk ve karlı, yazlar serin geçer. Yüksek platolarda çayır ve step görülür.",
    "guneydogu_anadolu": "Sıcak ve kurak yazlarla belirgin karasal iklim görülür; kışlar nispeten ılıktır. Bozkır ve kurakçıl bitki örtüsü yaygındır.",
}


def _direction_between(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    """Basit 8 yönlü pusula yönü (yaklaşık eğitim amaçlı)."""
    dy = lat2 - lat1
    dx = math.cos(math.radians((lat1 + lat2) / 2.0)) * (lon2 - lon1)
    angle = (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0
    names = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"]
    return names[int((angle + 22.5) // 45.0) % 8]


def _component_words(value: str) -> list[str]:
    return [part.strip(" .;:,") for part in re.split(r"[,;]", value) if part.strip(" .;:,")]


def _build_knowledge(seed: ProvinceSeed) -> list[GeographyKnowledge]:
    lat, lon = COORDINATES[seed.name]
    neighbours = NEIGHBOURS[seed.name]
    coast_text = (
        f"Denize kıyısı vardır: {seed.sea}." if seed.sea else "Denize kıyısı yoktur."
    )
    neighbour_directions = []
    for name in neighbours[:4]:
        nlat, nlon = COORDINATES[name]
        neighbour_directions.append(f"{name} ({_direction_between(lat, lon, nlat, nlon)})")
    climate = REGION_CLIMATE[seed.region]
    if seed.elevation_m >= 1500:
        climate += " Yüksek rakım nedeniyle kışlar daha sert, yazlar daha serin geçer."

    map_content = (
        f"{seed.name}, {REGION_LABELS[seed.region]} Bölgesi'nde yer alır. "
        f"İl merkezi yaklaşık {seed.elevation_m} metre yükseltidedir. "
        f"{seed.landforms} {coast_text} Coğrafi konumu yaklaşık {lat:.2f}° kuzey, "
        f"{lon:.2f}° doğudur. {climate} "
        "Harita okurken bölge rengi, il sınırları, yükselti basamakları ve komşu illerin "
        "konumu birlikte değerlendirilmelidir."
    )
    neighbour_content = (
        f"{seed.name}, {REGION_LABELS[seed.region]} Bölgesi'nin bir parçasıdır. "
        f"Komşu illeri: {', '.join(neighbours)}. "
        f"Yaklaşık yön konumları: {', '.join(neighbour_directions)}. "
        f"{coast_text} İlin deniz kıyısındaki konumu ve komşulukları, harita üzerinde "
        "yön çalışırken güvenilir referanslardır."
    )
    economy_content = (
        f"{seed.name}: {seed.landforms} {seed.economy} "
        f"Turizm ve kültürel değerler: {seed.tourism} "
        f"Yerel kültür: {seed.culture}"
    )
    base_keywords = [
        seed.name,
        REGION_LABELS[seed.region],
        "Türkiye",
        *neighbours,
        *(seed.sea.split(" ve ") if seed.sea else []),
    ]
    entries = [
        ("harita_kavramlari", "Konum, yükselti ve harita okuma", map_content),
        ("yon_bolge_komsular", "Bölge, yön ve komşuluklar", neighbour_content),
        ("turizm_ve_ekonomi", "Ekonomi, turizm ve kültür", economy_content),
    ]
    chunks: list[GeographyKnowledge] = []
    for category, title, content in entries:
        keyword_list = extract_keywords(" ".join([title, content]), extra=base_keywords)
        chunks.append(
            GeographyKnowledge(
                category=category,
                title=f"{seed.name} • {title}",
                content=content,
                keywords=keyword_list,
                source="Harita Pusulası doğrulanmış coğrafya veri seti",
                embedding=embed_text(content),
            )
        )
    return chunks


def _upsert_badges(db: Session) -> None:
    for badge_data in BADGES:
        badge = db.scalar(select(Badge).where(Badge.code == badge_data["code"]))
        if badge is None:
            badge = Badge(**badge_data)
            db.add(badge)
            continue
        for key, value in badge_data.items():
            setattr(badge, key, value)


def _sync_pgvector(db: Session) -> None:
    from .database import PGVECTOR_READY

    if not PGVECTOR_READY:
        return
    try:
        db.execute(
            text(
                "UPDATE geography_knowledge "
                "SET embedding_vec = (embedding::text)::vector "
                "WHERE embedding IS NOT NULL AND (embedding_vec IS NULL OR embedding_vec::text = '[]')"
            )
        )
    except Exception:
        # Eklenti izinleri kısıtlıysa hibrit arama zaten devreye girer.
        db.rollback()


def seed_database(db: Session) -> None:
    """81 il, komşuluk grafiği, RAG bilgi kartları ve rozetleri idempotent biçimde yükler."""
    from .database import engine

    if engine.dialect.name == "postgresql":
        try:
            db.execute(text("SELECT pg_advisory_xact_lock(98431276)"))
        except Exception:
            pass

    existing = {province.name: province for province in db.scalars(select(Province)).all()}
    for item in PROVINCES:
        lat, lon = COORDINATES[item.name]
        province = existing.get(item.name)
        if province is None:
            province = Province(plate_code=item.plate_code, name=item.name, slug="")
            db.add(province)
        province.plate_code = item.plate_code
        province.name = item.name
        province.slug = normalize_text(item.name).replace(" ", "-")
        province.region = item.region
        province.latitude = lat
        province.longitude = lon
        province.elevation_m = item.elevation_m
        province.is_coastal = bool(item.sea)
        province.sea = None if item.sea in (None, "None") else item.sea
        province.summary = (
            f"{item.name}, {REGION_LABELS[item.region]} Bölgesi'nde yer alır. "
            f"{item.landforms}"
        )
        province.geography = item.landforms
        province.climate = REGION_CLIMATE[item.region]
        province.economy = item.economy
        province.tourism = item.tourism
        province.culture = item.culture
        province.riddle_economy = item.clue_economy
        province.riddle_tourism = item.clue_tourism
        province.keywords = extract_keywords(
            " ".join(
                [
                    item.name,
                    REGION_LABELS[item.region],
                    item.landforms,
                    item.economy,
                    item.tourism,
                    item.culture,
                    *NEIGHBOURS[item.name],
                ]
            )
        )

    _upsert_badges(db)
    db.flush()

    by_name = {province.name: province for province in db.scalars(select(Province)).all()}
    db.execute(delete(province_neighbours))
    seen: set[tuple[int, int]] = set()
    for name, names in NEIGHBOURS.items():
        for neighbour_name in names:
            a = by_name[name].id
            b = by_name[neighbour_name].id
            pair = tuple(sorted((a, b)))
            if pair in seen:
                continue
            seen.add(pair)
            db.execute(
                province_neighbours.insert().values(province_id=a, neighbour_id=b)
            )
            db.execute(
                province_neighbours.insert().values(province_id=b, neighbour_id=a)
            )

    # Bilgi kartları: aynı il + kategori için tek kayıt tutulur.
    existing_chunks = {
        (chunk.province_id, chunk.category): chunk
        for chunk in db.scalars(select(GeographyKnowledge)).all()
    }
    for item in PROVINCES:
        province = by_name[item.name]
        for chunk in _build_knowledge(item):
            chunk.province_id = province.id
            existing_chunk = existing_chunks.get((province.id, chunk.category))
            if existing_chunk is None:
                db.add(chunk)
            else:
                existing_chunk.title = chunk.title
                existing_chunk.content = chunk.content
                existing_chunk.keywords = chunk.keywords
                existing_chunk.source = chunk.source
                existing_chunk.embedding = chunk.embedding

    db.commit()
    _sync_pgvector(db)
    db.commit()


def data_version() -> str:
    return "2026.10-r1"


def knowledge_count(db: Session) -> int:
    return int(db.scalar(select(text("count(*)")).select_from(GeographyKnowledge)) or 0)
