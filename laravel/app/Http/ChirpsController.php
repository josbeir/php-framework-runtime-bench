<?php
declare(strict_types=1);

namespace App\Http;

use App\Models\Chirp;
use Benchmark\Chirper;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;

final class ChirpsController
{
    public function index(Request $request): JsonResponse
    {
        $page = Chirper::pageNumber($request->query('page'));
        $feed = Chirp::with('author')->orderByDesc('id')->paginate(Chirper::PAGE_SIZE, page: $page);

        return $this->json(Chirper::feed($feed->items(), $page, $feed->lastPage(), $feed->total()));
    }

    public function show(string $id): JsonResponse
    {
        $chirp = Chirp::with('author')->find($id);

        return $chirp === null
            ? $this->json(['message' => 'Not found'], 404)
            : $this->json(Chirper::record($chirp));
    }

    private function json(array $data, int $status = 200): JsonResponse
    {
        return response()->json($data, $status, ['Vary' => 'Accept-Encoding']);
    }
}
