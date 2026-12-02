<?php
declare(strict_types=1);

use App\Http\ChirpsController;
use Illuminate\Support\Facades\Route;

Route::get('/chirps', [ChirpsController::class, 'index']);
Route::get('/chirps/{id}', [ChirpsController::class, 'show'])->whereNumber('id');
