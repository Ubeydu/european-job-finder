<?php

use App\Http\Controllers\JobController;
use App\Http\Controllers\ResultsController;
use Illuminate\Support\Facades\Route;

Route::get('/', ResultsController::class)->name('home');
Route::get('/jobs/{id}', [JobController::class, 'show'])
    ->whereNumber('id')
    ->name('jobs.show');
