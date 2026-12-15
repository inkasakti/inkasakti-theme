import { create } from "zustand";
import { languageDir, setLanguage as setTranslationLanguage } from "../translation";
import { loadTranslations } from "../translation/loader";
import { applyBootstrapDirection } from "../theme/bootstrapDirection";

// Returns a promise for the direction's Bootstrap stylesheet and the
// language's translations (main.jsx waits on the first one before mounting,
// so an RTL till never flashes LTR or untranslated English).
const applyLanguage = (language) => {
	const dir = languageDir(language);
	setTranslationLanguage(language);
	document.documentElement.setAttribute("lang", language);
	document.documentElement.setAttribute("dir", dir);
	return Promise.all([applyBootstrapDirection(dir), loadTranslations(language)]);
};

// The POS speaks Indonesian only; there is no language switcher.
const LANGUAGE = "id";
const useLanguageStore = create(() => ({ language: LANGUAGE }));

export const languageReady = applyLanguage(useLanguageStore.getState().language);

// Record-value translations (item names, payment modes...) are only returned
// to a logged-in session — re-fetch once one exists (called after login /
// session check, see authStore).
export const refreshTranslations = () => loadTranslations(useLanguageStore.getState().language);

export default useLanguageStore;
