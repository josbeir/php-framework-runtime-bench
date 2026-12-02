<?php
declare(strict_types=1);

namespace Benchmark;

use Closure;
use Swoole\Http\Request;
use Swoole\Http\Response;
use Swoole\Http\Server;
use Throwable;

final class SwooleHttp
{
    public const OPTIONS = [
        'enable_coroutine' => false,
        'reactor_num' => 1,
        'max_request_grace' => 0,
        'http_compression' => true,
        'http_compression_level' => 5,
        'compression_min_length' => 1,
    ];

    public static function serve(Closure $boot): void
    {
        $server = new Server('0.0.0.0', 8080, SWOOLE_PROCESS);
        $server->set(self::OPTIONS + [
            'worker_num' => 4,
            'max_request' => 500,
            'log_level' => SWOOLE_LOG_WARNING,
        ]);

        $handle = null;
        $server->on('workerStart', static function () use ($boot, &$handle): void {
            $handle = $boot();
        });
        $server->on('request', static function (Request $request, Response $response) use (&$handle): void {
            try {
                $handle($request, $response);
            } catch (Throwable $exception) {
                error_log((string)$exception);
                if ($response->isWritable()) {
                    self::emit($response, 500, ['Content-Type' => ['application/json']], '{"message":"Internal Server Error"}');
                }
            }
        });
        $server->start();
    }

    public static function serverParams(Request $request): array
    {
        $server = array_change_key_case($request->server, CASE_UPPER);
        $query = $server['QUERY_STRING'] ?? '';
        if ($query !== '' && !str_contains($server['REQUEST_URI'], '?')) {
            $server['REQUEST_URI'] .= '?' . $query;
        }
        foreach ($request->header ?? [] as $name => $value) {
            $key = strtoupper(str_replace('-', '_', $name));
            $server[in_array($key, ['CONTENT_TYPE', 'CONTENT_LENGTH'], true) ? $key : 'HTTP_' . $key] = $value;
        }

        return $server + ['SCRIPT_NAME' => '/index.php'] + $_SERVER;
    }

    public static function emit(Response $response, int $status, array $headers, string $body): void
    {
        $response->status($status);
        $headers = array_change_key_case($headers);
        $headers['vary'][] = 'Accept-Encoding';
        foreach ($headers as $name => $values) {
            $response->header($name, $values);
        }
        $response->end($body);
    }
}
