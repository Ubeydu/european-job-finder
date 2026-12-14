<?php

use App\Imagine\Description\ChromeStripper;

beforeEach(function () {
    $this->stripper = new ChromeStripper;
});

/**
 * Real-shape iCIMS fixture, mirroring the structure verified across all 16
 * affected corpus records (e.g. listing 77968379): an outer wrapper <div>
 * holding the iCIMS_Header (duplicated <h1> title), the Job Locations line,
 * the Requisition timestamp, and the requisition <dl> — then the real JD
 * starting at <h2>Overview</h2>.
 */
function icimsFixture(string $body = '<p>From the products on shelves, PepsiCo frontline teams make it happen.</p>'): string
{
    return '<div><div><div><div id="iCIMS_Header" tabindex="-1"><h1>Delivery Associate Larnaca</h1></div></div>'
        .'<div><span>Job Locations</span><span>CY-Limassol</span></div>'
        .'<div><span>Requisition Post Information* : Posted Date</span><span>13 hours ago</span></div>'
        .'<div><dl>'
        .'<div><dt>Req ID</dt><dd>2026-452594</dd></div>'
        .'<div><dt># of Openings</dt><dd>1</dd></div>'
        .'<div><dt>Job Function</dt><dd>Sales</dd></div>'
        .'<div><dt>Relocation</dt><dd>No</dd></div>'
        .'</dl></div></div></div>'
        .'<h2>Overview</h2>'
        .'<div>'.$body.'</div></div>';
}

test('iCIMS chrome is stripped: header metadata gone, real body kept', function () {
    $out = $this->stripper->strip(icimsFixture());

    // Chrome removed
    expect($out)->not->toContain('iCIMS_Header');
    expect($out)->not->toContain('Req ID');
    expect($out)->not->toContain('# of Openings');
    expect($out)->not->toContain('Job Function');
    expect($out)->not->toContain('Relocation');
    expect($out)->not->toContain('Delivery Associate Larnaca'); // the duplicated <h1> title
    expect($out)->not->toContain('<h1');

    // Real body kept, starting at the Overview heading
    expect($out)->toStartWith('<h2>Overview</h2>');
    expect($out)->toContain('From the products on shelves');
});

test('the leaked "Relocation" line is gone from the flattened text (Phase 9 input)', function () {
    // strip_tags mirrors what renderHtmlText() feeds the relocation extractor.
    $rendered = strip_tags($this->stripper->strip(icimsFixture()));

    expect($rendered)->not->toContain('Relocation');
    expect($rendered)->not->toContain('Req ID');
    expect($rendered)->toContain('Overview');
    expect($rendered)->toContain('From the products on shelves');
});

test('non-iCIMS HTML is returned byte-for-byte unchanged', function () {
    $input = '<h2>Your role</h2><p>You will <strong>build</strong> and ship.</p><ul><li>One</li></ul>';

    expect($this->stripper->strip($input))->toBe($input);
});

test('iCIMS marker but no <h2> boundary is left untouched (defensive)', function () {
    // A structural variant with the marker but no heading: never truncate to
    // nothing — return unchanged so no real content can be lost.
    $input = '<div id="iCIMS_Header"><h1>Title</h1></div><p>Body with no h2 heading.</p>';

    expect($this->stripper->strip($input))->toBe($input);
});

test('strip is idempotent (already-clean output is unchanged)', function () {
    $once = $this->stripper->strip(icimsFixture());
    $twice = $this->stripper->strip($once);

    expect($twice)->toBe($once);
});

test('UTF-8 JD body survives the slice byte-for-byte (Greek + German)', function () {
    $body = '<p>Καλώς ήρθατε στην PepsiCo — Softwareentwickler — 🚀</p>';
    $out = $this->stripper->strip(icimsFixture($body));

    expect($out)->toContain('Καλώς ήρθατε στην PepsiCo');
    expect($out)->toContain('Softwareentwickler');
    expect($out)->toContain('🚀');
});

test('the kept body matches the original tail byte-for-byte (no DOM mangling)', function () {
    $full = icimsFixture();
    $out = $this->stripper->strip($full);

    // Slicing must preserve the real JD exactly: the output is a literal
    // suffix of the input (everything from the first <h2> onward).
    expect($full)->toEndWith($out);
});
