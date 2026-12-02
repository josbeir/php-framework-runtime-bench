<?php
declare(strict_types=1);

use App\HttpWorker;
use Cake\Http\ServerRequestFactory;

if (empty($_SERVER['FRANKENPHP_WORKER'])) {
    http_response_code(404);
    return;
}

require dirname(__DIR__) . '/vendor/autoload.php';

ignore_user_abort(true);
$handle = HttpWorker::boot(dirname(__DIR__) . '/config');
$serve = static function () use ($handle): void {
    $handle(ServerRequestFactory::fromGlobals());
};

$maxRequests = (int)(getenv('MAX_REQUESTS') ?: '500');
for ($served = 0; $served < $maxRequests && frankenphp_handle_request($serve); $served++) {
}
