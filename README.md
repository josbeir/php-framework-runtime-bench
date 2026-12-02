# Chirper benchmark

Run ten configurations against the same seeded Chirper API. CakePHP 6.x, Laravel PHP, and Symfony each run on FrankenPHP workers, Swoole workers, and PHP-FPM. Laravel Rust provides a native runtime reference. The workload follows the upstream Laravel and Symfony benchmark. [Upstream benchmark](https://github.com/ihxnnxs/laravel-symfony-benchmarking)

| Application | FrankenPHP 1.14.0 | Swoole 6.3.0 | PHP-FPM behind Caddy | ORM |
| --- | --- | --- | --- | --- |
| CakePHP 6.x at `c538021` | App worker adapter | App worker adapter | CakePHP front controller | CakePHP ORM |
| Laravel 13.45.0 | Octane 2.26.0 | Octane 2.26.0 | Laravel front controller | Eloquent |
| Symfony 8.2.0 | Symfony Runtime | App worker adapter | Symfony Runtime | Doctrine ORM 3.8 |

All nine PHP configurations use PHP 8.5.13. FrankenPHP and Swoole use the ZTS build and retain the booted application between requests. PHP-FPM uses the official NTS build and runs each framework's conventional front controller per request. Caddy reaches the static PHP-FPM pool over a Unix socket and shares its container limit. A framework uses the same application code, Composer lockfile, and production cache warm-up on all three servers. Each server uses four request workers, a 500-request recycle setting, and gzip level 5. Swoole uses one reactor, with coroutines and task workers disabled. Laravel Rust 0.1.0 uses a Rust 1.99.1 release build and its native HTTP server behind Caddy, with a 20-connection pool.

Each configuration has its own MariaDB 11.8 instance and identical starting data. The app and its database each get 1 vCPU and 4 GiB. k6 gets 2 vCPUs and 8 GiB.

## Run

Use a Linux Docker Engine with Docker Compose, Bash, `flock`, and Python 3. Use an otherwise idle host for full performance runs. The result-name table lists each service and its default loopback port.

```bash
bin/bench
```

This runs the 100 req/s preview across all ten configurations and writes the HTML report to `docs/index.html`. Use `bin/bench run` for the full steady and ramp benchmark with the same automatic report.

`bin/bench smoke` checks all ten configurations by default. It checks all four feed pages and 200 detail responses, gzip, missing IDs, and visibility of a MariaDB update. A short k6 run then checks responses at 20 req/s. Smoke and preview each use a separate Compose project and database volumes.

Preview and full runs warm each configuration for 30 seconds at 50 req/s before each measured profile. Preview measures a single 30-second run at 100 req/s. The full run rotates configuration order across three repetitions. The steady profile holds 50 req/s for five minutes. The ramp increases from 1 to 2,000 req/s over 20 minutes. The full ten-configuration comparison takes about 13 hours plus image builds. To compare CakePHP across the three servers, use `bin/bench run cakephp cakephp-swoole cakephp-fpm`. Set `BENCH_COMPOSE` to the standalone Compose executable path if you use one.

Use `bin/bench steady` for one run of the five-minute steady profile. Set `BENCH_STEADY_SECONDS=120` for a two-minute standalone steady check. Set `BENCH_CAKEPHP_REF` to benchmark committed CakePHP source from the sibling `../cakephp` checkout. `BENCH_CAKEPHP_REPO` can point to another local checkout. The build uses the selected commit's `src/` with the benchmark's locked dependencies and records the verified commit in `environment.txt`.

Set `BENCH_PHP_JIT=tracing` to enable tracing JIT with a 64 MiB buffer for every PHP app in a run. Each batch records the configured mode.

## Work and caching

- Every stack serves 50 chirps per feed page in descending ID order. All 200 chirps and their 10 authors are seeded once from the same SQL fixture. The traffic mix is 50% first feed page, 20% next page, 10% previous page, and 20% detail reads.
- Every app hydrates chirp and author entities with its native ORM. CakePHP uses 6.x concrete entity properties for direct reads. The feed counts rows, fetches the page, and batch-loads its authors. A detail read fetches the chirp and loads its author. Laravel Rust uses its native ORM paginator. Smoke verification normalizes URL origins and timestamp precision.
- PHP OPcache is enabled with timestamp checks off. The PHP builds use optimized Composer autoloading. Laravel and Symfony warm their production caches and CakePHP warms its database schema metadata. Debug and profiling are off, and JIT is off by default. MariaDB's SQL query cache is off, and each request reads MariaDB through the ORM.
- Set `BENCH_APCU=1` to enable APCu in every PHP runtime. CakePHP uses it for schema metadata and Symfony for Doctrine ORM metadata. Eloquent's existing in-process metadata caches remain in use. Each read still goes through the ORM to MariaDB. Restart the application containers after schema changes. Use `BENCH_CAKEPHP_SCHEMA_CACHE=file` with `BENCH_APCU=1` for the file-backed CakePHP control.

## Results

Each run writes raw compressed k6 samples, Docker resource samples, a JSON score, and the environment information under `results/`. The HTML report shows the framework, PHP, FrankenPHP, and Swoole versions captured from the benchmark containers. `summary.md` lists throughput, successful-response latency percentiles, HTTP and response-check failures, dropped iterations, and sampled peak app memory per run. Ramp scores also record the highest-throughput complete 10-second window without failures or drops, with the earliest window used when throughput ties.

| Result name | Service | Port | Meaning |
| --- | --- | --- | --- |
| `cakephp-frankenphp` | `cakephp` | 28381 | CakePHP ORM on FrankenPHP workers |
| `cakephp-swoole` | `cakephp-swoole` | 28386 | CakePHP ORM on Swoole workers |
| `cakephp-fpm` | `cakephp-fpm` | 28389 | CakePHP ORM on PHP-FPM |
| `laravel-frankenphp` | `laravel` | 28382 | Eloquent on Octane with FrankenPHP workers |
| `laravel-swoole` | `laravel-swoole` | 28387 | Eloquent on Octane with Swoole workers |
| `laravel-fpm` | `laravel-fpm` | 28390 | Eloquent on PHP-FPM |
| `symfony-frankenphp` | `symfony` | 28385 | Doctrine ORM on FrankenPHP workers |
| `symfony-swoole` | `symfony-swoole` | 28388 | Doctrine ORM on Swoole workers |
| `symfony-fpm` | `symfony-fpm` | 28391 | Doctrine ORM on PHP-FPM |
| `laravel-rust` | `rust` | 28383 | Native Laravel Rust behind Caddy with ORM models and eager loading |

The table shows the default names with JIT disabled. Tracing JIT appends `-trace` to each PHP name. Profile and repetition appear separately in the summary and paths, for example `cakephp-swoole-trace/ramp/1/score.json`. A smoke result uses a path like `cakephp-frankenphp/smoke/score.json`.

## HTML report

[Open the results page](docs/index.html) for charts, sortable results, methodology, and the hardware recorded for the latest performance run across the full matrix.

The generated page is self-contained. To publish it later, select the repository's `/docs` folder as the GitHub Pages publishing source. [GitHub Pages publishing sources](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
