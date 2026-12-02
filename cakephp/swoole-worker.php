<?php
declare(strict_types=1);

use App\HttpWorker;
use Benchmark\SwooleHttp;
use Cake\Http\ResponseEmitter;
use Cake\Http\ServerRequestFactory;
use Psr\Http\Message\ResponseInterface;
use Swoole\Http\Request;
use Swoole\Http\Response;

require __DIR__ . '/vendor/autoload.php';

SwooleHttp::serve(static function (): Closure {
    $handle = HttpWorker::boot(__DIR__ . '/config');

    return static function (Request $request, Response $response) use ($handle): void {
        $cakeRequest = ServerRequestFactory::fromGlobals(
            SwooleHttp::serverParams($request),
            $request->get ?? [],
            $request->post ?? [],
            $request->cookie ?? [],
            $request->files ?? [],
        );
        $handle($cakeRequest, new class ($response) extends ResponseEmitter {
            public function __construct(private Response $response)
            {
            }

            public function emit(ResponseInterface $response, ?bool $bodyIsRange = null): void
            {
                SwooleHttp::emit($this->response, $response->getStatusCode(), $response->getHeaders(), (string)$response->getBody());
            }
        });
    };
});
