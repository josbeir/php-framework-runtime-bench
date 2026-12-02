<?php
declare(strict_types=1);

use App\Application;
use Cake\Datasource\ConnectionManager;

require __DIR__ . '/vendor/autoload.php';

(new Application(__DIR__ . '/config'))->bootstrap();
$schema = ConnectionManager::get('default')->getSchemaCollection();
foreach (['authors', 'chirps'] as $table) {
    $schema->describe($table);
}
