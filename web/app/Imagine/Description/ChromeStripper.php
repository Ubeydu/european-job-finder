<?php

declare(strict_types=1);

namespace App\Imagine\Description;

/**
 * Strips iCIMS applicant-tracking-system template chrome from scraped JD
 * description HTML (#89).
 *
 * Some iCIMS-hosted listings (PepsiCo, at corpus scale) have Getro-ingested
 * the iCIMS page template *above* the real job description: a duplicated
 * <h1> title, a "Job Locations" line, a "Requisition Post Information"
 * timestamp, and a <dl> of requisition fields (Req ID / # of Openings /
 * Job Function / Relocation). None of it is editorial content. Flattened to
 * text it reads as a run-on header — "... Job Function Sales Relocation No
 * Overview ..." — and it actively corrupts downstream signals: most visibly
 * the Phase 9 relocation extractor reads the template's "Relocation: No"
 * line and mislabels an otherwise-silent JD as `not_provided`, surfacing a
 * false "✗ No relocation mentioned" badge to the candidate. See
 * findings.md §21.3 (the chrome) and §19 (the relocation signal).
 *
 * The real description always begins at the first <h2> ("Overview") — verified
 * across all 16 affected corpus records (the duplicated <h1> title and the
 * requisition <dl> sit entirely before it). So the rule is: when the iCIMS
 * header marker is present, drop everything before that first heading.
 *
 * Slicing (rather than a DOM round-trip) keeps the real JD body byte-for-byte
 * — entities, attributes, and encoding survive untouched. The chrome's outer
 * wrapper leaves one unclosed <div>, which both downstream consumers absorb
 * harmlessly: HtmlSanitizer re-parses via DOMDocument for display, and the
 * import's renderHtmlText() drops all tags for description_text. This is the
 * pipeline-layer fix the issue calls for; the orthogonal UI-layer XSS pass
 * (HtmlSanitizer) still runs afterward.
 *
 * Applied at import time (ImportImagineData::buildListingRow /
 * buildTombstoneRow) so the raw on-disk scrape keeps its historical fidelity
 * while description_html / description_text land clean in the DB.
 *
 * Unit-tested via tests/Unit/Description/ChromeStripperTest.php.
 */
final class ChromeStripper
{
    /**
     * Structural marker that identifies an iCIMS-templated description. The id
     * is emitted by iCIMS's own header partial and never appears in editorial
     * JD copy.
     */
    private const ICIMS_MARKER = 'iCIMS_Header';

    /**
     * Remove leading ATS template chrome from `$html`, returning the cleaned
     * HTML. Input without the iCIMS marker — and iCIMS input with no detectable
     * <h2> boundary — is returned unchanged. The strip fires only when BOTH
     * the marker AND the heading boundary are present, so it can never eat a
     * real JD body.
     */
    public function strip(string $html): string
    {
        if (! str_contains($html, self::ICIMS_MARKER)) {
            return $html;
        }

        // The real JD body starts at the first <h2> ("Overview"); the chrome
        // (duplicated <h1> title + requisition <dl>) sits entirely before it.
        if (preg_match('/<h2\b/i', $html, $matches, PREG_OFFSET_CAPTURE) !== 1) {
            // iCIMS marker but no heading boundary — bail rather than guess,
            // so a structural variant is never silently truncated to nothing.
            return $html;
        }

        return substr($html, $matches[0][1]);
    }
}
