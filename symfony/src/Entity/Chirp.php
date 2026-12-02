<?php
declare(strict_types=1);

namespace App\Entity;

use DateTimeImmutable;
use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
#[ORM\Table(name: 'chirps')]
class Chirp
{
    #[ORM\Id]
    #[ORM\Column(type: 'bigint')]
    public int $id;

    #[ORM\Column]
    public string $text;

    #[ORM\ManyToOne]
    #[ORM\JoinColumn(name: 'author_id', nullable: false)]
    public Author $author;

    #[ORM\Column]
    public DateTimeImmutable $created_at;

    #[ORM\Column]
    public DateTimeImmutable $updated_at;
}
