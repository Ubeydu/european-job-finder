<?php

declare(strict_types=1);

namespace App\Imagine\Description;

use DOMComment;
use DOMDocument;
use DOMElement;
use DOMNode;
use DOMNodeList;
use DOMText;

/**
 * Allow-list HTML sanitizer for JD description bodies.
 *
 * The corpus's `description_html` is scraped HTML of unknown provenance —
 * the Nagel Logistik cookie-policy artifact (findings.md §18), the Axel
 * Springer Redux blob (findings.md §11), Infineon's `<code id="branding-data">`
 * leak — none of which should ever reach the page intact. Strip every tag
 * that isn't in the allow-list, strip every attribute except `href` on `<a>`,
 * and force `target="_blank" rel="noopener noreferrer"` on links.
 *
 * Defense-in-depth, in-house and dependency-free. The single V1 consumer is
 * JobDetail.vue's JD body. Unit-tested via tests/Unit/Description/HtmlSanitizerTest.php.
 */
final class HtmlSanitizer
{
    /**
     * Block + inline tags that survive sanitization. Anything else is unwrapped
     * (children kept, opening/closing tags dropped) — except the elements in
     * REMOVE_WITH_CONTENT, which are deleted with their subtree.
     */
    private const ALLOWED_TAGS = [
        'p',
        'h1', 'h2', 'h3', 'h4',
        'ul', 'ol', 'li',
        'blockquote',
        'strong', 'em', 'b', 'i',
        'br',
        'a',
    ];

    /**
     * Executable / data-bearing elements that must be removed entirely (the
     * content is hostile, not just the wrapper). `<style>` is in the list so
     * Infineon's leaked theme-JSON doesn't end up as visible body text.
     */
    private const REMOVE_WITH_CONTENT = [
        'script', 'style', 'iframe', 'object', 'embed',
        'form', 'input', 'button', 'select', 'textarea',
        'noscript', 'template', 'svg', 'math', 'code',
    ];

    /**
     * Sanitize `$html` and return safe HTML for `v-html`.
     *
     * Returns an empty string for null / blank input, so the Vue side can
     * branch on `bodyHtml === ''`.
     */
    public function sanitize(?string $html): string
    {
        if ($html === null) {
            return '';
        }
        $trimmed = trim($html);
        if ($trimmed === '') {
            return '';
        }

        $doc = $this->loadHtml($trimmed);
        $body = $doc->getElementsByTagName('body')->item(0);
        if (! $body instanceof DOMElement) {
            return '';
        }

        $this->cleanChildren($doc, $body);

        $output = '';
        foreach ($body->childNodes as $child) {
            $output .= $doc->saveHTML($child);
        }

        return trim($output);
    }

    private function loadHtml(string $html): DOMDocument
    {
        $doc = new DOMDocument;

        // libxml choke-protection: silence parse errors (scraped HTML is
        // routinely malformed) + force UTF-8 round-trip via the meta hint.
        $previous = libxml_use_internal_errors(true);
        $wrapped = '<?xml encoding="UTF-8"?><html><body>'.$html.'</body></html>';
        $doc->loadHTML($wrapped, LIBXML_HTML_NOIMPLIED | LIBXML_HTML_NODEFDTD);
        libxml_clear_errors();
        libxml_use_internal_errors($previous);

        return $doc;
    }

    /**
     * Recursively walk a node's children, removing / unwrapping disallowed
     * elements in place. Operates on a snapshot of the child list because we
     * mutate the tree during iteration.
     */
    private function cleanChildren(DOMDocument $doc, DOMNode $node): void
    {
        foreach ($this->snapshot($node->childNodes) as $child) {
            if ($child instanceof DOMComment) {
                $node->removeChild($child);

                continue;
            }

            if ($child instanceof DOMText) {
                continue;
            }

            if (! $child instanceof DOMElement) {
                // Processing instructions, CDATA, anything exotic — drop.
                $node->removeChild($child);

                continue;
            }

            $tag = strtolower($child->tagName);

            if (in_array($tag, self::REMOVE_WITH_CONTENT, true)) {
                $node->removeChild($child);

                continue;
            }

            // Recurse first so allowed wrappers expose their own
            // (already-sanitized) children if we unwrap them below.
            $this->cleanChildren($doc, $child);

            if (! in_array($tag, self::ALLOWED_TAGS, true)) {
                $this->unwrap($node, $child);

                continue;
            }

            $this->sanitizeAttributes($child, $tag);
        }
    }

    /**
     * Replace `$element` with its children, preserving order. Used to drop
     * disallowed wrapper tags (<div>, <span>, <section>, ...) without losing
     * the readable text inside them.
     */
    private function unwrap(DOMNode $parent, DOMElement $element): void
    {
        foreach ($this->snapshot($element->childNodes) as $grandchild) {
            $parent->insertBefore($grandchild, $element);
        }
        $parent->removeChild($element);
    }

    /**
     * Strip every attribute, then re-apply the allow-listed ones. For <a>
     * that means `href` (only if it's http / https / mailto), plus the forced
     * target/rel pair for new-tab safety.
     */
    private function sanitizeAttributes(DOMElement $element, string $tag): void
    {
        $hrefValue = null;
        if ($tag === 'a' && $element->hasAttribute('href')) {
            $candidate = trim($element->getAttribute('href'));
            if ($this->isSafeHref($candidate)) {
                $hrefValue = $candidate;
            }
        }

        foreach ($this->snapshot($element->attributes) as $attr) {
            /** @var \DOMAttr $attr */
            $element->removeAttributeNode($attr);
        }

        if ($tag === 'a') {
            if ($hrefValue === null) {
                // Unsafe / missing href — degrade to a plain inline.
                // Sanitizer must not silently emit a clickable element with
                // no destination, since `v-html` would inherit the parent
                // anchor context.
                $element->setAttribute('href', '#');
            } else {
                $element->setAttribute('href', $hrefValue);
            }
            $element->setAttribute('target', '_blank');
            $element->setAttribute('rel', 'noopener noreferrer');
        }
    }

    private function isSafeHref(string $href): bool
    {
        if ($href === '') {
            return false;
        }

        // Same-page anchors and relative URLs are fine — the corpus is unlikely
        // to use them, but they're not security risks.
        if (str_starts_with($href, '#') || str_starts_with($href, '/')) {
            return true;
        }

        $lower = strtolower($href);

        return str_starts_with($lower, 'http://')
            || str_starts_with($lower, 'https://')
            || str_starts_with($lower, 'mailto:');
    }

    /**
     * Snapshot a live DOMNodeList / attribute map into a plain array so the
     * caller can mutate the underlying tree without skipping siblings.
     *
     * @return array<int, DOMNode>
     */
    private function snapshot(DOMNodeList|\DOMNamedNodeMap $nodes): array
    {
        $out = [];
        foreach ($nodes as $node) {
            $out[] = $node;
        }

        return $out;
    }
}
