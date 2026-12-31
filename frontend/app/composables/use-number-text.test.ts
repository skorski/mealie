import { mount } from "@vue/test-utils";
import { describe, expect, test } from "vitest";
import { defineComponent } from "vue";
import { createVuetify } from "vuetify";
import { useNumberText } from "./use-number-text";

function withLocale(locale: string) {
  let api!: ReturnType<typeof useNumberText>;
  mount(defineComponent({
    setup() {
      api = useNumberText();
      return () => null;
    },
  }), { global: { plugins: [createVuetify({ locale: { locale } })] } });
  return api;
}

describe("useNumberText", () => {
  test.each([
    ["1.5", "en-US", 1.5],
    ["1,5", "de-DE", 1.5],
    ["1 1/2", "en-US", 1.5],
    ["", "en-US", null],
    ["abc", "en-US", null],
  ])("reads %j in %s", (text, locale, expected) => {
    expect(withLocale(locale).read(text)).toBe(expected);
  });

  test.each([
    [1.5, "en-US", "1.5"],
    [1.5, "de-DE", "1,5"],
    [null, "en-US", ""],
    [undefined, "en-US", ""],
  ])("shows %j in %s", (value, locale, expected) => {
    expect(withLocale(locale).show(value)).toBe(expected);
  });
});
