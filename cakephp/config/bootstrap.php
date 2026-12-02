<?php
declare(strict_types=1);

use Cake\Cache\Cache;
use Cake\Cache\Engine\ApcuEngine;
use Cake\Cache\Engine\FileEngine;
use Cake\Core\Configure;
use Cake\Database\Connection;
use Cake\Database\Driver\Mysql;
use Cake\Datasource\ConnectionManager;
use Cake\Error\ErrorTrap;
use Cake\Log\Engine\ConsoleLog;
use Cake\Log\Log;
use Cake\Routing\Router;

define('ROOT', dirname(__DIR__));
define('APP_DIR', 'src');
define('APP', ROOT . '/src/');
define('CONFIG', ROOT . '/config/');
define('WWW_ROOT', ROOT . '/public/');
define('TMP', ROOT . '/tmp/');
define('CACHE', TMP . 'cache/');

date_default_timezone_set('UTC');
ini_set('intl.default_locale', 'en_US');
Router::reload();

Configure::write([
    'debug' => false,
    'App' => ['namespace' => 'App', 'encoding' => 'UTF-8', 'defaultLocale' => 'en_US'],
]);

(new ErrorTrap())->register();
Log::setConfig('stderr', ['className' => ConsoleLog::class, 'stream' => 'php://stderr', 'levels' => [
    'emergency', 'alert', 'critical', 'error', 'warning',
]]);

$schemaBackend = getenv('BENCH_CAKEPHP_SCHEMA_CACHE') ?: (getenv('BENCH_APCU') === '1' ? 'apcu' : 'file');
if ($schemaBackend === 'apcu' && (!function_exists('apcu_enabled') || !apcu_enabled())) {
    throw new RuntimeException('The APCu schema cache requires APCu to be enabled.');
}
$schemaCache = match ($schemaBackend) {
    'file' => ['className' => FileEngine::class, 'path' => CACHE],
    'apcu' => ['className' => ApcuEngine::class],
    default => throw new InvalidArgumentException('Expected file or apcu for BENCH_CAKEPHP_SCHEMA_CACHE.'),
};
Cache::setConfig('schema', $schemaCache + [
    'duration' => '+1 year',
    'prefix' => 'chirper_schema_',
]);

ConnectionManager::setConfig('default', [
    'className' => Connection::class,
    'driver' => Mysql::class,
    'host' => getenv('DB_HOST'),
    'port' => (int)(getenv('DB_PORT') ?: '3306'),
    'database' => getenv('DB_DATABASE'),
    'username' => getenv('DB_USERNAME'),
    'password' => getenv('DB_PASSWORD'),
    'encoding' => 'utf8mb4',
    'timezone' => '+00:00',
    'cacheMetadata' => 'schema',
    'persistent' => false,
]);
