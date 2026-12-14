# Phase 0 — outlier inspection

_Inspecting top-5 longest descriptions: [76170442, 76170440, 76170441, 63275413, 74025719]_

Goal: classify each as **HTML pollution** (SVG/image/style bloat) vs. **real long content** vs. **mixed**, then decide a cleanup rule.

## id=76170442 — 'Merchant Sales Manager - Retail Media (m|w|d)'

**Organization:** Axel Springer SE

| Metric | Value |
|---|---:|
| Raw HTML chars | 308,736 |
| Rendered text chars | 267,782 |
| Delta (markup) | 40,954 (13.3% of HTML) |

### Verdict

**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.

### Leakage / artifact signals

| Pattern | Count | Notes |
|---|---:|---|
| `<title>` tags | 0 | should be 0 in a real description |
| Empty `<div id="..."></div>` | 1 | DOM scaffolding leak |
| `<code>` blocks | 0 | sum=0, biggest=0 |
| Escaped JSON keys `\"key\":` | 0 | Redux-state leak signature |
| Unescaped JSON keys `"key":` | 4988 | leaked JSON literal |
| CSS custom props `--name:` | 0 | theme/branding bleed |
| JS markers (`window.`, `function(`, `var/let/const`) | 1 | embedded JavaScript |

### Embedded media / styling

| Element | Count | Sum chars | Biggest |
|---|---:|---:|---:|
| `<svg>` blocks | 0 | 0 | 0 |
| `<img src="data:...">` embeds | 0 | 0 | 0 |
| `<style>` blocks | 0 | 0 | — |
| `<script>` blocks | 0 | 0 | — |
| Inline `style="..."` attrs (≥50 chars) | 0 | — | — |
| Base64-ish runs (≥200 chars) | 0 | 0 | 0 |

### Rendered text — first 500 chars

```
\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings":{"cookies":[],"isConsentRequired":true,"key":"custom_0c0685c7","translations":{"de":{"description":[{"children":[{"text":"Matomo ist ein Programm zur Web-Analyse. Wir erzeugen damit Berichte über die Anzahl der Besuche und die besuchten Seiten und 
```

### Rendered text — last 500 chars

```
hen Medienunternehmen Axel Springer SE. Hinweis für Bewerber:innen mit Behinderung: Als Bewerber:in mit Behinderung kannst du dich während des Bewerbungsprozesses von unserer Schwerbehindertenvertretung (SBV) beraten lassen. Informiere uns hierzu gerne. Für die Inklusion von Menschen mit Behinderungen ist unser Büro stufenlos erreichbar. Gemeinsam schauen wir, was noch benötigt wird, wenn du bei uns startest! Über uns Events Benefits Studierende & Absolvent:innen Ausbildung Datenschutz Impressum
```

### Raw HTML — first 800 chars

```html
<div selected type='\"text/javascript\"'>\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings":{"cookies":[],"isConsentRequired":true,"key":"custom_0c0685c7","translations":{"de":{"description":[{"children":[{"text":"Matomo ist ein Programm zur Web-Analyse. Wir erzeugen damit Berichte über die Anzahl der Besuche und die besuchten Seiten und Job-Angebote. Matomo setzt dazu Cookies um wiederkehrende Besucher:innen zu erkennen (_pk_id mit einer Lebensdauer von 3 Monate), die ursprüngliche Quelle des Besuches zu speichern (_pk_ref – mit einer Lebensdauer von 6 Monaten) und kurzlebige Cookies, um Dat
```

## id=76170440 — '(Senior) Software Engineer - Kotlin, Java, AWS (m|w|d)'

**Organization:** Axel Springer SE

| Metric | Value |
|---|---:|
| Raw HTML chars | 309,356 |
| Rendered text chars | 267,333 |
| Delta (markup) | 42,023 (13.6% of HTML) |

### Verdict

**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.

### Leakage / artifact signals

| Pattern | Count | Notes |
|---|---:|---|
| `<title>` tags | 0 | should be 0 in a real description |
| Empty `<div id="..."></div>` | 1 | DOM scaffolding leak |
| `<code>` blocks | 0 | sum=0, biggest=0 |
| Escaped JSON keys `\"key\":` | 0 | Redux-state leak signature |
| Unescaped JSON keys `"key":` | 4988 | leaked JSON literal |
| CSS custom props `--name:` | 0 | theme/branding bleed |
| JS markers (`window.`, `function(`, `var/let/const`) | 1 | embedded JavaScript |

### Embedded media / styling

| Element | Count | Sum chars | Biggest |
|---|---:|---:|---:|
| `<svg>` blocks | 0 | 0 | 0 |
| `<img src="data:...">` embeds | 0 | 0 | 0 |
| `<style>` blocks | 0 | 0 | — |
| `<script>` blocks | 0 | 0 | — |
| Inline `style="..."` attrs (≥50 chars) | 0 | — | — |
| Base64-ish runs (≥200 chars) | 0 | 0 | 0 |

### Rendered text — first 500 chars

```
\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings":{"cookies":[],"isConsentRequired":true,"key":"custom_0c0685c7","translations":{"de":{"description":[{"children":[{"text":"Matomo ist ein Programm zur Web-Analyse. Wir erzeugen damit Berichte über die Anzahl der Besuche und die besuchten Seiten und 
```

### Rendered text — last 500 chars

```
y Axel Springer SE. Information for applicants with severe disabilities: As an applicant with a severe disability, you can get advice from our Representative Body for Severely Disabled People (SBV) during the application process. Please inform us regarding this topic. For the inclusion of people with disabilities, our office is accessible without steps. When you start with us, we will see what else is needed! Über uns Events Benefits Studierende & Absolvent:innen Ausbildung Datenschutz Impressum
```

### Raw HTML — first 800 chars

```html
<div selected type='\"text/javascript\"'>\n_linkedin_partner_id = \"1619050\";\nwindow._linkedin_data_partner_ids = window._linkedin_data_partner_ids || [];\nwindow._linkedin_data_partner_ids.push(_linkedin_partner_id);\n"},"type":"custom","updatedAt":"2024-04-18T10:21:02"},{"cookieSettings":{"cookies":[],"isConsentRequired":true,"key":"custom_0c0685c7","translations":{"de":{"description":[{"children":[{"text":"Matomo ist ein Programm zur Web-Analyse. Wir erzeugen damit Berichte über die Anzahl der Besuche und die besuchten Seiten und Job-Angebote. Matomo setzt dazu Cookies um wiederkehrende Besucher:innen zu erkennen (_pk_id mit einer Lebensdauer von 3 Monate), die ursprüngliche Quelle des Besuches zu speichern (_pk_ref – mit einer Lebensdauer von 6 Monaten) und kurzlebige Cookies, um Dat
```

## id=76170441 — 'Senior Backend Engineer [Node.js]'

**Organization:** Axel Springer SE

| Metric | Value |
|---|---:|
| Raw HTML chars | 199,884 |
| Rendered text chars | 164,766 |
| Delta (markup) | 35,118 (17.6% of HTML) |

### Verdict

**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.

### Leakage / artifact signals

| Pattern | Count | Notes |
|---|---:|---|
| `<title>` tags | 0 | should be 0 in a real description |
| Empty `<div id="..."></div>` | 1 | DOM scaffolding leak |
| `<code>` blocks | 0 | sum=0, biggest=0 |
| Escaped JSON keys `\"key\":` | 0 | Redux-state leak signature |
| Unescaped JSON keys `"key":` | 2010 | leaked JSON literal |
| CSS custom props `--name:` | 0 | theme/branding bleed |
| JS markers (`window.`, `function(`, `var/let/const`) | 0 | embedded JavaScript |

### Embedded media / styling

| Element | Count | Sum chars | Biggest |
|---|---:|---:|---:|
| `<svg>` blocks | 0 | 0 | 0 |
| `<img src="data:...">` embeds | 0 | 0 | 0 |
| `<style>` blocks | 0 | 0 | — |
| `<script>` blocks | 0 | 0 | — |
| Inline `style="..."` attrs (≥50 chars) | 0 | — | — |
| Base64-ish runs (≥200 chars) | 0 | 0 | 0 |

### Rendered text — first 500 chars

```
bonial helps you save time, money and paper! We are a digital advertising partner for offline businesses - we support retailers in their marketing activities and help them find a new audience. Would you like to join and be a part of digitalisation of retail? Bonial is part of Axel Springer SE and is disrupting the retail landscape as the leading \"Drive to Store\" partner in Germany and France. Through our platforms \" kaufDA \" and \" MeinProspekt \" in Germany, and “ Bonial ” in France, we con
```

### Rendered text — last 500 chars

```
gn with the Axel Springer Essentials . If you think you could fit the bill, we'd love to hear from you! You can check out our bonial_people Instagram or read more about bonial culture and tech on Medium . *as per our current Works Agreements or All done! Your application has been successfully submitted! Other jobs You've already applied for this job We appreciate your interest in this position. Unfortunately, you have already applied for this job. Imprint Privacy Note www.bonial.com Careers Home
```

### Raw HTML — first 800 chars

```html
<div selected> <strong><span>bonial helps you save time, money and paper!</span></strong><p></p> <p><span>We are a digital advertising partner for offline businesses - we support retailers in their marketing activities and help them find a new audience.</span><strong><span> Would you like to join and be a part of digitalisation of retail?</span></strong></p> <p></p> <p><span>Bonial is part of Axel Springer SE and is disrupting the retail landscape as the leading \"Drive to Store\" partner in Germany and France. Through our platforms \"</span><a rel='\"noopener\"' target='\"_blank\"' href="#"><span>kaufDA</span></a><span>\" and \"</span><a rel='\"noopener\"' target='\"_blank\"' href="#"><span>MeinProspekt</span></a><span>\" in Germany, and “</span><a rel='\"noopener\"' target='\"_blank\"' h
```

## id=63275413 — 'Duales Studium 2026: Informatik oder Elektro- und Informationstechnik (w/m/div) (Technische Hochschule Rosenheim)'

**Organization:** Infineon Technologies

| Metric | Value |
|---|---:|
| Raw HTML chars | 153,851 |
| Rendered text chars | 143,178 |
| Delta (markup) | 10,673 (6.9% of HTML) |

### Verdict

**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.

### Leakage / artifact signals

| Pattern | Count | Notes |
|---|---:|---|
| `<title>` tags | 0 | should be 0 in a real description |
| Empty `<div id="..."></div>` | 5 | DOM scaffolding leak |
| `<code>` blocks | 3 | sum=135,687, biggest=125,081 |
| Escaped JSON keys `\"key\":` | 0 | Redux-state leak signature |
| Unescaped JSON keys `"key":` | 3989 | leaked JSON literal |
| CSS custom props `--name:` | 0 | theme/branding bleed |
| JS markers (`window.`, `function(`, `var/let/const`) | 0 | embedded JavaScript |

### Embedded media / styling

| Element | Count | Sum chars | Biggest |
|---|---:|---:|---:|
| `<svg>` blocks | 0 | 0 | 0 |
| `<img src="data:...">` embeds | 0 | 0 | 0 |
| `<style>` blocks | 0 | 0 | — |
| `<script>` blocks | 0 | 0 | — |
| Inline `style="..."` attrs (≥50 chars) | 0 | — | — |
| Base64-ish runs (≥200 chars) | 0 | 0 | 0 |

### Rendered text — first 500 chars

```
{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "primary-color-80": "#0A8276", "primary-color-70": "#3B9B91", "primary-color-60": "#6CB4AD", "primary-color-50": "#6CB4AD", "primary-color-40": "#B8DEDA", "primary-color-30": "#B8DEDA", "primary-color-20": "#DFF4F3", "primary-color-10": "#DFF4F3", "borde
```

### Rendered text — last 500 chars

```
s We use cookies and similar technologies (also from third parties) to collect your device and browser information for a better understanding on how you use our online offerings. This enables us to optimize and personalize your experience with Infineon and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

### Raw HTML — first 800 chars

```html
<div id="userInteractionEnabled"></div> <div id="locale"></div> <code id="branding-data">{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "primary-color-80": "#0A8276", "primary-color-70": "#3B9B91", "primary-color-60": "#6CB4AD", "primary-color-50": "#6CB4AD", "primary-color-40": "#B8DEDA", "primary-color-30": "#B8DEDA", "primary-color-20": "#DFF4F3", "primary-color-10": "#DFF4F3", "border-radius-xl": "1px", "border-radius-l": "1px", "border-radius-m": "1px", "border-radius-s": "1px", "border-radius-xs": "1px", "pcsx-hero-image-height": "288px", "accent-color": "var(--primary-color)", "accent-co
```

## id=74025719 — 'Director Program Management for High Voltage Power Semiconductors (f/m/div)'

**Organization:** Infineon Technologies

| Metric | Value |
|---|---:|
| Raw HTML chars | 152,434 |
| Rendered text chars | 142,484 |
| Delta (markup) | 9,950 (6.5% of HTML) |

### Verdict

**LIKELY SCRAPING ARTIFACT** — page chrome / leaked state present, not real job-description content.

### Leakage / artifact signals

| Pattern | Count | Notes |
|---|---:|---|
| `<title>` tags | 1 | should be 0 in a real description |
| Empty `<div id="..."></div>` | 5 | DOM scaffolding leak |
| `<code>` blocks | 3 | sum=135,799, biggest=125,220 |
| Escaped JSON keys `\"key\":` | 0 | Redux-state leak signature |
| Unescaped JSON keys `"key":` | 3998 | leaked JSON literal |
| CSS custom props `--name:` | 0 | theme/branding bleed |
| JS markers (`window.`, `function(`, `var/let/const`) | 1 | embedded JavaScript |

### Embedded media / styling

| Element | Count | Sum chars | Biggest |
|---|---:|---:|---:|
| `<svg>` blocks | 0 | 0 | 0 |
| `<img src="data:...">` embeds | 0 | 0 | 0 |
| `<style>` blocks | 0 | 0 | — |
| `<script>` blocks | 0 | 0 | — |
| Inline `style="..."` attrs (≥50 chars) | 0 | — | — |
| Base64-ish runs (≥200 chars) | 0 | 0 | 0 |

### Rendered text — first 500 chars

```
/* Change Footer year date dynamically */ Director Program Management for High Voltage Power Semiconductors (f/m/div) | Infineon {"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "primary-color-80": "#0A8276", "primary-color-70": "#3B9B91", "primary-color-60": "#6CB4AD", "primary-color-50": "#6CB4AD", "
```

### Rendered text — last 500 chars

```
s We use cookies and similar technologies (also from third parties) to collect your device and browser information for a better understanding on how you use our online offerings. This enables us to optimize and personalize your experience with Infineon and to provide you with additional services and information based on your individual profile. Details are available in our privacy policy where you can also change your preferences on cookies at any time. Privacy policy and CPRA notice and Imprint
```

### Raw HTML — first 800 chars

```html
/* Change Footer year date dynamically */ <title>Director Program Management for High Voltage Power Semiconductors (f/m/div) | Infineon</title> <div id="userInteractionEnabled"></div> <div id="locale"></div> <code id="branding-data">{"themeOptions": {"customTheme": {"varTheme": {"pcsx-theme-linear-gradient-start": "#0a8276", "pcsx-theme-linear-gradient-end": "var(--primary-color-80)", "primary-color": "#0a8276", "primary-color-100": "#06534B", "primary-color-90": "#08665C", "primary-color-80": "#0A8276", "primary-color-70": "#3B9B91", "primary-color-60": "#6CB4AD", "primary-color-50": "#6CB4AD", "primary-color-40": "#B8DEDA", "primary-color-30": "#B8DEDA", "primary-color-20": "#DFF4F3", "primary-color-10": "#DFF4F3", "border-radius-xl": "1px", "border-radius-l": "1px", "border-radius-m": "
```

