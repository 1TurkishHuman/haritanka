import { REGION_META, REGION_ORDER, TURKEY_PROVINCES } from '../data/turkeyProvincesSvg';

interface ProvincePickerProps {
  onSelect: (plateCode: number) => void;
  disabled?: boolean;
  activeName?: string | null;
}

export function ProvincePicker({ onSelect, disabled = false, activeName }: ProvincePickerProps) {
  return (
    <details className="province-picker">
      <summary>
        <span aria-hidden="true">⌨️</span>
        {activeName ? `${activeName} için listeden seç` : 'Listeden il seç'}
      </summary>
      <label className="field province-picker__field">
        <span className="field__label">Türkiye’nin 81 ili</span>
        <select
          className="input"
          defaultValue=""
          disabled={disabled}
          onChange={(event) => {
            const value = Number(event.target.value);
            if (value) onSelect(value);
            event.target.value = '';
          }}
        >
          <option value="">Bir il seç…</option>
          {REGION_ORDER.map((region) => (
            <optgroup key={region} label={REGION_META[region].name}>
              {TURKEY_PROVINCES.filter((province) => province.region === region)
                .sort((left, right) => left.name.localeCompare(right.name, 'tr'))
                .map((province) => (
                  <option key={province.plateCode} value={province.plateCode}>
                    {province.plateCode} · {province.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </label>
      <p className="province-picker__note">
        Bu liste, klavye veya dokunmatik erişim için bir alternatiftir. Puan aynı şekilde
        hesaplanır.
      </p>
    </details>
  );
}
