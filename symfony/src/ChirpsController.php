<?php
declare(strict_types=1);

namespace App;

use App\Entity\Chirp;
use Benchmark\Chirper;
use Doctrine\ORM\EntityRepository;
use Doctrine\ORM\Mapping\ClassMetadata;
use Doctrine\Persistence\ManagerRegistry;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Request;

final class ChirpsController
{
    public function __construct(private ManagerRegistry $doctrine)
    {
    }

    public function feed(Request $request): JsonResponse
    {
        $page = Chirper::pageNumber($request->query->all()['page'] ?? null);
        $chirps = $this->chirps();
        $total = $chirps->count();
        $last = max(1, (int)ceil($total / Chirper::PAGE_SIZE));
        $rows = $total ? $chirps->createQueryBuilder('c')->orderBy('c.id', 'DESC')
            ->setFirstResult(($page - 1) * Chirper::PAGE_SIZE)
            ->setMaxResults(Chirper::PAGE_SIZE)
            ->getQuery()->setFetchMode(Chirp::class, 'author', ClassMetadata::FETCH_EAGER)->getResult() : [];

        return $this->json(Chirper::feed($rows, $page, $last, $total));
    }

    public function detail(string $id): JsonResponse
    {
        $chirp = $this->chirps()->createQueryBuilder('c')->where('c.id = :id')->setParameter('id', $id)->getQuery()
            ->setFetchMode(Chirp::class, 'author', ClassMetadata::FETCH_EAGER)->getOneOrNullResult();

        return $chirp === null ? $this->json(['message' => 'Not found'], 404) : $this->json(Chirper::record($chirp));
    }

    private function chirps(): EntityRepository
    {
        // Symfony resets the initialized Doctrine registry between worker requests.
        return $this->doctrine->getRepository(Chirp::class);
    }

    private function json(array $data, int $status = 200): JsonResponse
    {
        return new JsonResponse(json_encode($data, JSON_THROW_ON_ERROR), $status, json: true);
    }
}
