import { computed } from "vue";
import { useLocale } from "vuetify";
import { formatNumber, parseNumber } from "~/lib/numbers";

/** Reads and shows numbers in plain text inputs the same way BaseNumberInput does, for compact cells */
export function useNumberText() {
  const { decimalSeparator, numericGroupSeparator } = useLocale();

  const separators = computed(() => ({
    decimal: decimalSeparator.value,
    group: numericGroupSeparator.value,
  }));

  function read(text: string): number | null {
    if (!text?.trim()) {
      return null;
    }
    return parseNumber(text, separators.value);
  }

  function show(value: number | null | undefined): string {
    if (value === null || value === undefined || !Number.isFinite(value)) {
      return "";
    }
    return formatNumber(value, separators.value);
  }

  return { read, show };
}
