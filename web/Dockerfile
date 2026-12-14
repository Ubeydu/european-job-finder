# syntax = docker/dockerfile:experimental

ARG PHP_VERSION=8.2
ARG NODE_VERSION=18
FROM ubuntu:22.04 AS base
LABEL fly_launch_runtime="laravel"

# PHP_VERSION needs to be repeated here
# See https://docs.docker.com/engine/reference/builder/#understand-how-arg-and-from-interact
ARG PHP_VERSION
ENV DEBIAN_FRONTEND=noninteractive \
    COMPOSER_ALLOW_SUPERUSER=1 \
    COMPOSER_HOME=/composer \
    COMPOSER_MAX_PARALLEL_HTTP=24 \
    PHP_PM_MAX_CHILDREN=10 \
    PHP_PM_START_SERVERS=3 \
    PHP_MIN_SPARE_SERVERS=2 \
    PHP_MAX_SPARE_SERVERS=4 \
    PHP_DATE_TIMEZONE=UTC \
    PHP_DISPLAY_ERRORS=Off \
    PHP_ERROR_REPORTING=22527 \
    PHP_MEMORY_LIMIT=256M \
    PHP_MAX_EXECUTION_TIME=300 \
    PHP_POST_MAX_SIZE=100M \
    PHP_UPLOAD_MAX_FILE_SIZE=100M \
    PHP_ALLOW_URL_FOPEN=Off

# Prepare base container: 
# 1. Install PHP, Composer
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
COPY .fly/php/ondrej_ubuntu_php.gpg /etc/apt/trusted.gpg.d/ondrej_ubuntu_php.gpg
ADD .fly/php/packages/${PHP_VERSION}.txt /tmp/php-packages.txt

RUN apt-get update \
    && apt-get install -y --no-install-recommends gnupg2 ca-certificates git-core curl zip unzip \
                                                  rsync vim-tiny htop sqlite3 nginx supervisor cron \
    && ln -sf /usr/bin/vim.tiny /etc/alternatives/vim \
    && ln -sf /etc/alternatives/vim /usr/bin/vim \
    && echo "deb http://ppa.launchpad.net/ondrej/php/ubuntu jammy main" > /etc/apt/sources.list.d/ondrej-ubuntu-php-focal.list \
    && apt-get update \
    && apt-get -y --no-install-recommends install $(cat /tmp/php-packages.txt) \
    && ln -sf /usr/sbin/php-fpm${PHP_VERSION} /usr/sbin/php-fpm \
    && mkdir -p /var/www/html/public && echo "index" > /var/www/html/public/index.php \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/* /usr/share/doc/*

# 2. Copy config files to proper locations
COPY .fly/nginx/ /etc/nginx/
COPY .fly/fpm/ /etc/php/${PHP_VERSION}/fpm/
COPY .fly/supervisor/ /etc/supervisor/
COPY .fly/entrypoint.sh /entrypoint
COPY .fly/start-nginx.sh /usr/local/bin/start-nginx
RUN chmod 754 /usr/local/bin/start-nginx
    
# 3. Install PHP dependencies in a layer keyed ONLY on composer.json + composer.lock.
#    Copying just these two before the rest of the app means Docker reuses this
#    cached layer on every deploy where dependencies are unchanged (e.g. a pure
#    data refresh) — so composer does NOT re-download from GitHub, and the
#    codeload anonymous-rate-limit flake cannot occur on those deploys.
#    --no-scripts/--no-autoloader: post-autoload-dump runs `artisan package:discover`,
#    which needs the full app (copied in step 4); the autoloader is finalized there.
#    The 3x retry rides through a transient GitHub/codeload blip on the rarer
#    deploy that actually downloads (dependencies changed, or cold cache).
WORKDIR /var/www/html
COPY composer.json composer.lock ./
RUN for i in 1 2 3; do \
        echo "composer install (attempt $i/3)..."; \
        composer install --no-dev --no-scripts --no-autoloader --no-progress --prefer-dist && break; \
        if [ "$i" = 3 ]; then echo "composer install failed after 3 attempts" >&2; exit 1; fi; \
        echo "retrying in 5s..."; sleep 5; \
    done

# 4. Copy the full application (code + the baked SQLite DB) and finalize.
#    vendor/ is excluded by .dockerignore, so this never clobbers step 3's install —
#    it just layers the app on top. dump-autoload runs post-autoload-dump
#    (artisan package:discover) now that the full app is present.
COPY . /var/www/html
RUN composer dump-autoload --optimize --no-dev \
    && mkdir -p storage/logs \
    && chown -R www-data:www-data /var/www/html \
    && chmod +x /entrypoint




# NOTE: front-end assets (public/build) are compiled on the host with
# `npm run build` and baked in by the `COPY . /var/www/html` above. We do NOT
# build them in a Node stage here: the Laravel Wayfinder Vite plugin shells out
# to `php artisan wayfinder:generate` during the build, and a Node-only stage
# has no PHP. Building on the host (where PHP + Node coexist) sidesteps that.

# 5. Setup Entrypoint
EXPOSE 8080

ENTRYPOINT ["/entrypoint"]
