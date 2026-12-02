<?php
declare(strict_types=1);

namespace App;

use Cake\Datasource\ConnectionManager;
use Cake\Datasource\FactoryLocator;
use Cake\Http\MiddlewareQueue;
use Cake\Http\ResponseEmitter;
use Cake\Http\Runner;
use Cake\Http\Server;
use Cake\Http\ServerRequest;
use Cake\Routing\Router;
use Closure;

final class HttpWorker
{
    public static function boot(string $configDir): Closure
    {
        $app = new Application($configDir);
        $app->bootstrap();
        $app->routes(Router::createRouteBuilder());
        $routes = Router::getRouteCollection();

        $server = new Server($app);
        $middleware = $app->middleware(new MiddlewareQueue());
        $server->dispatchEvent('Server.buildMiddleware', ['middleware' => $middleware]);
        $connection = ConnectionManager::get('default');
        $tables = FactoryLocator::get('Table');

        $handle = static function (ServerRequest $request, ?ResponseEmitter $emitter) use (
            $app, $middleware, $server, $connection, $tables,
        ): void {
            try {
                $response = (new Runner())->run($middleware, $request, $app);
                $request->getSession()->close();
                $server->emit($response, $emitter);
            } finally {
                try {
                    if ($connection->inTransaction()) {
                        $connection->rollback(true);
                    }
                } finally {
                    $app->releaseRequest();
                    $tables->clear();
                }
            }
        };

        if (method_exists(Router::class, 'withRequestContext')) {
            return static function (ServerRequest $request, ?ResponseEmitter $emitter = null) use ($handle): void {
                Router::withRequestContext(static fn () => $handle($request, $emitter));
            };
        }

        return static function (ServerRequest $request, ?ResponseEmitter $emitter = null) use ($handle, $routes): void {
            try {
                $handle($request, $emitter);
            } finally {
                Router::reload();
                Router::setRouteCollection($routes);
            }
        };
    }
}
