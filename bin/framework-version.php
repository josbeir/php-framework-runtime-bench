<?php
declare(strict_types=1);

use Composer\InstalledVersions;

require '/app/vendor/autoload.php';

$package = $argv[1];
$version = InstalledVersions::getPrettyVersion($package)
    ?? throw new RuntimeException("No installed version for $package");

if ($package === 'cakephp/cakephp') {
    $revisionFile = '/app/vendor/cakephp/cakephp/.benchmark-revision';
    $revision = is_file($revisionFile)
        ? trim(file_get_contents($revisionFile))
        : InstalledVersions::getReference($package);
    if ($revision !== null && $revision !== '') {
        $version .= ' · ' . substr($revision, 0, 10);
    }
}

echo ltrim($version, 'v'), PHP_EOL;
