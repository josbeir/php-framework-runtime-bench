<?php
declare(strict_types=1);

namespace App\Entity;

use DateTimeImmutable;
use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
#[ORM\Table(name: 'authors')]
class Author
{
    #[ORM\Id]
    #[ORM\Column(type: 'bigint')]
    public int $id;

    #[ORM\Column]
    public string $username;

    #[ORM\Column]
    public DateTimeImmutable $created_at;

    #[ORM\Column]
    public DateTimeImmutable $updated_at;
}
