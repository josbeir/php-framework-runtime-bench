<?php
declare(strict_types=1);

namespace App\Controller;

use Benchmark\Chirper;
use Cake\Controller\Controller;
use Cake\Http\Response;

final class ChirpsController extends Controller
{
    public function index(): Response
    {
        $page = Chirper::pageNumber($this->getRequest()->getQuery('page'));
        $chirps = $this->fetchTable('Chirps');
        $total = $chirps->find()->count();
        $last = max(1, (int)ceil($total / Chirper::PAGE_SIZE));
        $rows = $total ? $chirps->find()
            ->contain(['Authors'])
            ->orderByDesc('Chirps.id')
            ->limit(Chirper::PAGE_SIZE)
            ->offset(($page - 1) * Chirper::PAGE_SIZE)
            ->all() : [];

        return $this->json(Chirper::feed($rows, $page, $last, $total));
    }

    public function show(string $id): Response
    {
        $chirp = $this->fetchTable('Chirps')->find()->contain(['Authors'])->where(['Chirps.id' => $id])->first();

        return $chirp === null
            ? $this->json(['message' => 'Not found'], 404)
            : $this->json(Chirper::record($chirp));
    }

    private function json(array $body, int $status = 200): Response
    {
        return $this->getResponse()->withStatus($status)->withType('json')
            ->withStringBody(json_encode($body, JSON_THROW_ON_ERROR));
    }
}
