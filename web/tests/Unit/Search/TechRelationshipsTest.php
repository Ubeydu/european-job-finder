<?php

use App\Imagine\Search\TechRelationships;

/**
 * Pure-unit tests for the curated tech-relationship map (#113). No DB.
 * Asserts the directed/one-hop semantics and the curation decisions
 * (precise sisters only; bare noisy terms excluded; JS/TS absent).
 */
it('expands a parent language to its ecosystem sisters', function () {
    expect(TechRelationships::expand(['Java']))
        ->toContain('Spring Boot')
        ->toContain('Hibernate')
        ->toContain('Quarkus')
        ->toContain('jOOQ');
});

it('expands the exact term (Spring Boot) that the issue example carries', function () {
    // listing 74688061 carries Spring Boot (nice_to_have); excluding Java must
    // pull it in as a sister so the job can be hidden.
    expect(TechRelationships::expand(['Java']))->toContain('Spring Boot');
});

it('returns an empty list for a term with no mapping', function () {
    expect(TechRelationships::expand(['SQL']))->toBe([]);
    expect(TechRelationships::expand([]))->toBe([]);
});

it('is directed: excluding a CHILD does not expand to siblings or parent', function () {
    // Spring Boot is a child of Java, not a parent — excluding it pulls nothing.
    expect(TechRelationships::expand(['Spring Boot']))->toBe([]);
    expect(TechRelationships::expand(['Laravel']))->toBe([]);
});

it('does not return any term the candidate already excluded directly', function () {
    // C# ⇄ .NET is reciprocal; excluding both must not echo them back as sisters.
    $sisters = TechRelationships::expand(['C#', '.NET']);
    expect($sisters)
        ->not->toContain('C#')
        ->not->toContain('.NET')
        ->toContain('ASP.NET Web API')
        ->toContain('Entity Framework Core');
});

it('dedupes sisters across multiple excluded parents', function () {
    // C# and .NET share ASP.NET Web API + Entity Framework Core.
    $sisters = TechRelationships::expand(['C#', '.NET']);
    expect(array_count_values($sisters)['ASP.NET Web API'] ?? 0)->toBe(1);
});

it('keeps the JVM languages independent: Java sisters exclude Kotlin-only libs', function () {
    // Per #113 Option A: Spring Boot/Hibernate → Java; Koin/Ktor → Kotlin.
    expect(TechRelationships::expand(['Java']))
        ->not->toContain('Koin')
        ->not->toContain('Ktor')
        ->not->toContain('Jetpack Compose');
    expect(TechRelationships::expand(['Kotlin']))
        ->toContain('Koin')
        ->toContain('Ktor')
        ->not->toContain('Spring Boot');
});

it('excludes the bare noisy terms from every sister list (#119 routing)', function () {
    $allSisters = collect(TechRelationships::map())->flatten()->all();
    expect($allSisters)
        ->not->toContain('Spring')   // the season / company — use 'Spring Boot'
        ->not->toContain('iOS')      // the platform word — use 'iOS SDK'
        ->not->toContain('React')    // the verb — JS/TS deferred to #120 anyway
        ->not->toContain('Compose')  // ambiguous — use 'Jetpack Compose'
        ->not->toContain('Composer'); // build tool, cross-cutting
});

it('omits the JavaScript/TypeScript ecosystem (deferred to #120)', function () {
    $map = TechRelationships::map();
    expect($map)
        ->not->toHaveKey('JavaScript')
        ->not->toHaveKey('TypeScript')
        ->not->toHaveKey('Node');
});

it('maps every ecosystem we committed to ship in #113', function () {
    expect(TechRelationships::map())
        ->toHaveKeys(['Java', 'PHP', 'Python', 'Ruby', 'C#', '.NET', 'Kotlin', 'Swift']);
});

it('maps the Java-named reactive libs to Java (post-review, corpus-validated)', function () {
    expect(TechRelationships::expand(['Java']))
        ->toContain('Reactor')
        ->toContain('RxJava')
        ->toContain('RxJava2');
});

it('includes Entity Framework alongside EF Core on both C# and .NET', function () {
    expect(TechRelationships::expand(['C#']))
        ->toContain('Entity Framework')
        ->toContain('Entity Framework Core');
    expect(TechRelationships::expand(['.NET']))->toContain('Entity Framework');
});

it('drops the redundant Auto Layout and prefers Combine for Swift', function () {
    expect(TechRelationships::expand(['Swift']))
        ->toContain('Combine')
        ->toContain('UIKit')
        ->not->toContain('Auto Layout');
});
