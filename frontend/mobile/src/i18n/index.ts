import { getLocales } from "expo-localization";
import i18n from "i18next";
import { I18nManager } from "react-native";
import { initReactI18next } from "react-i18next";

import { dictionaries, isRtl } from "@re/shared";

const device = getLocales()[0]?.languageCode ?? "en";
const initial = device.startsWith("ar") ? "ar" : "en";

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: dictionaries.en },
    ar: { translation: dictionaries.ar },
  },
  lng: initial,
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

export function applyDirection(locale: string): void {
  const rtl = isRtl(locale);
  if (I18nManager.isRTL !== rtl) {
    I18nManager.allowRTL(rtl);
    I18nManager.forceRTL(rtl);
    // a reload is required for RTL to take full effect on native
  }
}

applyDirection(initial);

export async function setLocale(locale: "en" | "ar"): Promise<void> {
  await i18n.changeLanguage(locale);
  applyDirection(locale);
}

export { i18n };
