<?php
declare(strict_types=1);

namespace Benchmark;

final class Chirper
{
    public const PAGE_SIZE = 50;
    private const PATH = '/api/v1/chirps';

    public static function record(object $chirp): array
    {
        $author = $chirp->author;
        $authorId = (int)$author->id;

        return [
            'id' => (int)$chirp->id,
            'text' => $chirp->text,
            'author_id' => $authorId,
            'created_at' => $chirp->created_at->format('Y-m-d\TH:i:s.u\Z'),
            'updated_at' => $chirp->updated_at->format('Y-m-d\TH:i:s.u\Z'),
            'author' => [
                'id' => $authorId,
                'username' => $author->username,
                'created_at' => $author->created_at->format('Y-m-d\TH:i:s.u\Z'),
                'updated_at' => $author->updated_at->format('Y-m-d\TH:i:s.u\Z'),
            ],
        ];
    }

    public static function pageNumber(mixed $value): int
    {
        return filter_var($value, FILTER_VALIDATE_INT, [
            'options' => ['min_range' => 1, 'max_range' => intdiv(PHP_INT_MAX, self::PAGE_SIZE)],
        ]) ?: 1;
    }

    public static function feed(iterable $chirps, int $page, int $last, int $total): array
    {
        $data = [];
        foreach ($chirps as $chirp) {
            $data[] = self::record($chirp);
        }

        $previous = $page > 1 ? self::pageUrl($page - 1) : null;
        $next = $page < $last ? self::pageUrl($page + 1) : null;
        $links = [['url' => $previous, 'label' => '&laquo; Previous', 'active' => false]];
        for ($number = 1; $number <= $last; $number++) {
            $links[] = ['url' => self::pageUrl($number), 'label' => (string)$number, 'active' => $number === $page];
        }
        $links[] = ['url' => $next, 'label' => 'Next &raquo;', 'active' => false];

        $offset = ($page - 1) * self::PAGE_SIZE;

        return [
            'current_page' => $page,
            'data' => $data,
            'first_page_url' => self::pageUrl(1),
            'from' => $data ? $offset + 1 : null,
            'last_page' => $last,
            'last_page_url' => self::pageUrl($last),
            'links' => $links,
            'next_page_url' => $next,
            'path' => self::PATH,
            'per_page' => self::PAGE_SIZE,
            'prev_page_url' => $previous,
            'to' => $data ? $offset + count($data) : null,
            'total' => $total,
        ];
    }

    private static function pageUrl(int $page): string
    {
        return self::PATH . '?page=' . $page;
    }
}
