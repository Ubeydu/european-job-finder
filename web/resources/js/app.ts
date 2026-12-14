import { createInertiaApp } from '@inertiajs/vue3';
import { updateTheme } from '@/composables/useAppearance';
import { initializeFlashToast } from '@/lib/flashToast';

const appName = import.meta.env.VITE_APP_NAME || 'European Job Finder';

createInertiaApp({
    title: (title) => title || appName,
    progress: {
        color: '#4B5563',
    },
});

// Force light mode on every page load — imaginejobs v1 does not support
// dark mode (design-principles.md / user lock-in 2026-05-13). The shadcn
// `--card`/`--background`/etc. tokens flip under `.dark`; we never want that.
// Replaces the previous `initializeTheme()` which read system preference.
updateTheme('light');

// This will listen for flash toast data from the server...
initializeFlashToast();
