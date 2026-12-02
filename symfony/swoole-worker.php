<?php
declare(strict_types=1);

use App\Kernel;
use Benchmark\SwooleHttp;
use Swoole\Http\Request;
use Swoole\Http\Response;
use Symfony\Component\HttpFoundation\Request as SymfonyRequest;

require __DIR__ . '/vendor/autoload.php';

SwooleHttp::serve(static function (): Closure {
    $_SERVER['APP_RUNTIME_MODE'] = 'web=1&worker=1';
    $kernel = new Kernel($_SERVER['APP_ENV'], (bool)$_SERVER['APP_DEBUG']);

    return static function (Request $request, Response $response) use ($kernel): void {
        $symfonyRequest = new SymfonyRequest(
            $request->get ?? [],
            $request->post ?? [],
            [],
            $request->cookie ?? [],
            $request->files ?? [],
            SwooleHttp::serverParams($request),
            $request->rawContent() ?: null,
        );
        $symfonyResponse = $kernel->handle($symfonyRequest);
        try {
            SwooleHttp::emit($response, $symfonyResponse->getStatusCode(), $symfonyResponse->headers->all(), $symfonyResponse->getContent());
        } finally {
            $kernel->terminate($symfonyRequest, $symfonyResponse);
        }
    };
});
