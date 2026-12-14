<?php

use App\Imagine\Description\HtmlSanitizer;

beforeEach(function () {
    $this->sanitizer = new HtmlSanitizer;
});

test('null + empty input return empty string', function () {
    expect($this->sanitizer->sanitize(null))->toBe('');
    expect($this->sanitizer->sanitize(''))->toBe('');
    expect($this->sanitizer->sanitize('   '))->toBe('');
});

test('allow-listed tags survive (headers, paragraphs, lists, inline)', function () {
    $input = '<h2>Your role</h2><p>You will <strong>build</strong> and <em>ship</em>.</p><ul><li>One</li><li>Two</li></ul>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toContain('<h2>Your role</h2>');
    expect($out)->toContain('<strong>build</strong>');
    expect($out)->toContain('<em>ship</em>');
    expect($out)->toContain('<ul><li>One</li><li>Two</li></ul>');
});

test('disallowed wrapper tags are unwrapped, children survive', function () {
    $input = '<div class="hero"><span style="color:red">Hello <strong>world</strong></span></div>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('<div');
    expect($out)->not->toContain('<span');
    expect($out)->toContain('Hello <strong>world</strong>');
});

test('<script> is removed with its content', function () {
    $input = '<p>Hello</p><script>alert("xss")</script><p>World</p>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('script');
    expect($out)->not->toContain('alert');
    expect($out)->toContain('<p>Hello</p>');
    expect($out)->toContain('<p>World</p>');
});

test('<style> is removed with its content (Infineon branding-data leak shape)', function () {
    $input = '<style>.theme{--c:#0a8276}</style><p>Real description</p>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('--c:');
    expect($out)->not->toContain('theme');
    expect($out)->toContain('<p>Real description</p>');
});

test('<iframe>, <object>, <embed>, <form> are removed', function () {
    $input = '<iframe src="https://evil"></iframe><form action="/x"><input name="y"></form><p>Body</p>';

    $out = $this->sanitizer->sanitize($input);

    foreach (['iframe', 'form', 'input', 'object', 'embed'] as $tag) {
        expect($out)->not->toContain('<'.$tag);
    }
    expect($out)->toContain('<p>Body</p>');
});

test('all attributes are stripped from allow-listed tags', function () {
    $input = '<p class="hero" id="x" onclick="bad()" style="color:red">Body</p>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toBe('<p>Body</p>');
});

test('<a> keeps a safe href + gains target=_blank rel=noopener noreferrer', function () {
    $input = '<a href="https://example.com/apply" class="btn" onclick="track()">Apply</a>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toContain('href="https://example.com/apply"');
    expect($out)->toContain('target="_blank"');
    expect($out)->toContain('rel="noopener noreferrer"');
    expect($out)->not->toContain('onclick');
    expect($out)->not->toContain('class=');
});

test('<a href="javascript:..."> is neutralized (href degrades to #)', function () {
    $input = '<a href="javascript:alert(1)">Click</a>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('javascript:');
    expect($out)->toContain('href="#"');
    expect($out)->toContain('Click');
});

test('<a href="data:..."> is neutralized', function () {
    $input = '<a href="data:text/html,<script>alert(1)</script>">Click</a>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('data:text');
    expect($out)->toContain('href="#"');
});

test('mailto: is preserved', function () {
    $input = '<a href="mailto:hr@example.com">Email</a>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toContain('href="mailto:hr@example.com"');
});

test('HTML comments are stripped', function () {
    $input = '<!-- secret --><p>Visible</p><!-- more -->';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('secret');
    expect($out)->not->toContain('<!--');
    expect($out)->toContain('<p>Visible</p>');
});

test('UTF-8 is preserved (German + Greek + emoji)', function () {
    $input = '<p>Softwareentwickler — μηχανικός — 🚀</p>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toContain('Softwareentwickler');
    expect($out)->toContain('μηχανικός');
    expect($out)->toContain('🚀');
});

test('malformed HTML does not blow up; degrades to best effort', function () {
    $input = '<p>Unclosed <strong>bold <em>italic</p><h2>Header without close';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->toContain('Unclosed');
    expect($out)->toContain('Header without close');
});

test('nested disallowed inside allowed is unwrapped recursively', function () {
    $input = '<p>Hello <span><b>nested</b> <span class="x">deep</span></span> world</p>';

    $out = $this->sanitizer->sanitize($input);

    expect($out)->not->toContain('<span');
    expect($out)->toContain('<b>nested</b>');
    expect($out)->toContain('deep');
    expect($out)->toContain('Hello');
    expect($out)->toContain('world');
});
