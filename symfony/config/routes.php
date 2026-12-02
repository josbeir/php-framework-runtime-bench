<?php
declare(strict_types=1);

use App\ChirpsController;
use Symfony\Component\Routing\Loader\Configurator\RoutingConfigurator;

return static function (RoutingConfigurator $routes): void {
    $routes->add('chirps_feed', '/api/v1/chirps')
        ->controller([ChirpsController::class, 'feed'])->methods(['GET']);
    $routes->add('chirps_detail', '/api/v1/chirps/{id}')
        ->controller([ChirpsController::class, 'detail'])->methods(['GET'])->requirements(['id' => '[0-9]+']);
};
