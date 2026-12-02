<?php
declare(strict_types=1);

use App\ChirpsController;
use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

return static function (ContainerConfigurator $config): void {
    $framework = ['http_method_override' => false];
    $metadataPool = 'cache.system';
    if (getenv('BENCH_APCU') === '1') {
        $metadataPool = 'cache.chirper.orm_metadata';
        $framework['cache']['pools'][$metadataPool] = ['adapter' => 'cache.adapter.apcu'];
    }
    $config->extension('framework', $framework);
    $config->extension('doctrine', [
        'dbal' => [
            'url' => '%env(DATABASE_URL)%',
            'server_version' => '11.8.10-MariaDB',
            'charset' => 'utf8mb4',
        ],
        'orm' => [
            'mappings' => ['Chirper' => [
                'is_bundle' => false,
                'type' => 'attribute',
                'dir' => '%kernel.project_dir%/src/Entity',
                'prefix' => 'App\\Entity',
            ]],
            'metadata_cache_driver' => ['type' => 'pool', 'pool' => $metadataPool],
            'query_cache_driver' => ['type' => 'pool', 'pool' => 'cache.system'],
        ],
    ]);

    $config->services()->set(ChirpsController::class)->autowire()->tag('controller.service_arguments');
};
