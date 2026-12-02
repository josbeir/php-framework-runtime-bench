<?php
declare(strict_types=1);

namespace App;

use Cake\Error\Middleware\ErrorHandlerMiddleware;
use Cake\Http\BaseApplication;
use Cake\Http\MiddlewareQueue;
use Cake\Routing\Middleware\RoutingMiddleware;
use Cake\Routing\Route\DashedRoute;
use Cake\Routing\RouteBuilder;
use Cake\Routing\Router;

final class Application extends BaseApplication
{
    public function middleware(MiddlewareQueue $middlewareQueue): MiddlewareQueue
    {
        return $middlewareQueue
            ->add(new ErrorHandlerMiddleware([], $this))
            ->add(new class ($this) extends RoutingMiddleware {
                protected function loadRoutes(): void
                {
                    if (Router::routes() === []) {
                        parent::loadRoutes();
                    }
                }
            });
    }

    public function routes(RouteBuilder $routes): void
    {
        $routes->setRouteClass(DashedRoute::class);
        $routes->get('/api/v1/chirps', ['controller' => 'Chirps', 'action' => 'index']);
        $routes->get('/api/v1/chirps/{id}', ['controller' => 'Chirps', 'action' => 'show'])
            ->setPatterns(['id' => '[0-9]+'])
            ->setPass(['id']);
    }

    public function releaseRequest(): void
    {
        if (method_exists(BaseApplication::class, 'resetRequestContainer')) {
            $this->resetRequestContainer();
            return;
        }
        $this->container = null;
        $this->controllerFactory = null;
    }
}
