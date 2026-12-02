FROM composer:2.9@sha256:b09bccd91a78fe8a9ab4b33d707b862e8fe54fec17782e32683ad2a69c46867d AS composer

FROM composer AS cakephp_source

FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0 AS caddy

FROM dunglas/frankenphp:1.14.0-php8.5@sha256:b8e0919047838ea32771ef573d74df9a9128de1e908a999366e26c11bc6e7ba4 AS runtime
ARG BENCH_APCU=0
RUN install-php-extensions intl mbstring pcntl pdo_mysql \
    && if [ "$BENCH_APCU" = 1 ]; then install-php-extensions apcu-5.1.28; fi \
    && apt-get update && apt-get install -y --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/* \
    && cp "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini"
COPY --from=composer /usr/bin/composer /usr/bin/composer
COPY docker/benchmark.ini /usr/local/etc/php/conf.d/zz-benchmark.ini
WORKDIR /app
ENTRYPOINT []
HEALTHCHECK NONE

FROM runtime AS frankenphp
COPY shared /shared
COPY docker/Caddyfile /etc/frankenphp/Caddyfile

FROM frankenphp AS cakephp
COPY cakephp/ /app/
RUN --mount=type=bind,from=cakephp_source,target=/cakephp-source \
    mkdir -p tmp/cache \
    && composer install --no-dev --prefer-dist --no-autoloader --no-interaction --no-progress \
    && if [ -f /cakephp-source/REVISION ]; then \
        rm -rf vendor/cakephp/cakephp/src \
        && cp -a /cakephp-source/src vendor/cakephp/cakephp/src \
        && cp /cakephp-source/REVISION vendor/cakephp/cakephp/.benchmark-revision; \
    fi \
    && composer dump-autoload --no-dev --optimize --no-interaction \
    && composer check-platform-reqs --no-dev
CMD ["sh", "-ec", "php warm-schema.php && exec frankenphp run --config /etc/frankenphp/Caddyfile"]

FROM frankenphp AS laravel
COPY laravel/ /app/
RUN mkdir -p bootstrap/cache resources/views storage/framework/cache/data storage/framework/sessions storage/framework/views storage/logs \
    && composer install --no-dev --prefer-dist --optimize-autoloader --no-interaction --no-progress \
    && composer check-platform-reqs --no-dev
CMD ["sh", "-ec", "php artisan optimize && exec php artisan octane:frankenphp --host=0.0.0.0 --port=8080 --workers=4 --max-requests=500 --caddyfile=/etc/frankenphp/Caddyfile"]

FROM frankenphp AS symfony
COPY symfony/ /app/
RUN composer install --no-dev --prefer-dist --optimize-autoloader --no-interaction --no-progress \
    && composer check-platform-reqs --no-dev
CMD ["sh", "-ec", "php bin/console cache:warmup --no-interaction && exec frankenphp run --config /etc/frankenphp/Caddyfile"]

FROM runtime AS swoole
RUN install-php-extensions swoole-6.3.0
COPY shared /shared
COPY --chmod=755 docker/with-worker-ini /usr/local/bin/with-worker-ini
ENTRYPOINT ["with-worker-ini"]

FROM swoole AS cakephp-swoole
COPY --from=cakephp /app/ /app/
CMD ["sh", "-ec", "php warm-schema.php && exec php swoole-worker.php"]

FROM swoole AS laravel-swoole
COPY --from=laravel /app/ /app/
CMD ["sh", "-ec", "php artisan optimize && exec php artisan octane:swoole --host=0.0.0.0 --port=8080 --workers=4 --task-workers=0 --max-requests=500"]

FROM swoole AS symfony-swoole
COPY --from=symfony /app/ /app/
CMD ["sh", "-ec", "php bin/console cache:warmup --no-interaction && exec php swoole-worker.php"]

FROM php:8.5.13-fpm-trixie@sha256:d553ecd923f2c205b416b0823015d9dc1553ac6f45cc9eda534eccb5fa7fd1d9 AS fpm
ARG BENCH_APCU=0
COPY --from=runtime /usr/local/bin/install-php-extensions /usr/local/bin/
RUN install-php-extensions intl mbstring pcntl pdo_mysql \
    && if [ "$BENCH_APCU" = 1 ]; then install-php-extensions apcu-5.1.28; fi \
    && cp "$PHP_INI_DIR/php.ini-production" "$PHP_INI_DIR/php.ini" \
    && mkdir -p /run/benchmark
COPY --from=caddy /usr/bin/caddy /usr/local/bin/
COPY docker/benchmark.ini /usr/local/etc/php/conf.d/zz-benchmark.ini
COPY docker/benchmark-fpm.conf /usr/local/etc/php-fpm.d/zzz-benchmark.conf
COPY docker/Caddyfile.fpm /etc/caddy/Caddyfile
COPY --chmod=755 docker/with-worker-ini docker/start-fpm /usr/local/bin/
COPY shared /shared
WORKDIR /app
ENTRYPOINT ["with-worker-ini", "start-fpm"]

FROM fpm AS cakephp-fpm
COPY --from=cakephp /app/ /app/
RUN chown -R www-data:www-data tmp
CMD ["php", "warm-schema.php"]

FROM fpm AS laravel-fpm
COPY --from=laravel /app/ /app/
RUN chown -R www-data:www-data bootstrap/cache storage
CMD ["php", "artisan", "optimize"]

FROM fpm AS symfony-fpm
COPY --from=symfony /app/ /app/
RUN mkdir -p var && chown www-data:www-data var
CMD ["php", "bin/console", "cache:warmup", "--no-interaction"]
